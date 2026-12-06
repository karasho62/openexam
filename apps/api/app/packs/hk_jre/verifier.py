"""Deterministic AST arithmetic evaluator, HK JRE paper verifier, and essay prose metrics."""

from __future__ import annotations

import ast
import math
import operator
import re
from collections.abc import Callable
from typing import Any

from pydantic import ValidationError

from app.packs.base import VerificationCheck, VerificationReport
from app.packs.hk_jre.schemas import (
    JREAnswerKeyPayload,
    JREPaperPayload,
    StructuredTable,
)
from app.packs.hk_jre.taxonomy import CANTONESE_COLLOQUIALISMS, COMMON_SIMPLIFIED_CHARS

_BINARY_OPS: dict[type[ast.operator], Callable[[float, float], float]] = {
    ast.Add: operator.add,
    ast.Sub: operator.sub,
    ast.Mult: operator.mul,
    ast.Div: operator.truediv,
}

_UNARY_OPS: dict[type[ast.unaryop], Callable[[float], float]] = {
    ast.UAdd: operator.pos,
    ast.USub: operator.neg,
}

_ALLOWED_FUNCS: frozenset[str] = frozenset({"min", "max", "abs", "round"})
_MAX_EXPR_LEN = 512
_MAX_AST_NODES = 128
_MAX_AST_DEPTH = 32
_MAX_ROUND_NDIGITS = 12

_NUMERIC_CELL_RE = re.compile(
    r"^\s*"
    r"(?P<neg_paren>\()?"
    r"(?P<sign>[+\-−])?"
    r"\s*"
    r"(?:(?:HK|US|CN|SG|AU|NZ)?\$|CNY|RMB|HKD|USD|£|€)?"
    r"\s*"
    r"(?P<sign_after>[+\-−])?"
    r"(?P<number>(?:\d{1,3}(?:,\d{3})+|\d+)(?:\.\d+)?)"
    r"\s*"
    r"(?P<suffix>%|k|m|b|bn|million|billion|萬|億)?"
    r"(?P<close_paren>\))?"
    r"\s*$",
    re.IGNORECASE,
)

_SCALE_MULTIPLIERS: dict[str, float] = {
    "k": 1_000.0,
    "m": 1_000_000.0,
    "million": 1_000_000.0,
    "b": 1_000_000_000.0,
    "bn": 1_000_000_000.0,
    "billion": 1_000_000_000.0,
    "萬": 10_000.0,
    "億": 100_000_000.0,
}

_DISCLAIMER_KEYWORDS = ("虛構", "虛擬", "模擬", "練習", "非官方")
_CJK_CHAR_RE = re.compile(r"[\u4e00-\u9fff]")
_EN_WORD_RE = re.compile(r"[A-Za-z0-9]+(?:['’-][A-Za-z0-9]+)*")
_EN_ABBREV_RE = re.compile(
    r"\b(?:Mr|Mrs|Ms|Dr|Prof|St|Ltd|Inc|Gov|Dept|Cap|No|vs|e\.g|i\.e|etc)\.",
    re.IGNORECASE,
)


def _check_finite(val: float) -> float:
    if not math.isfinite(val):
        raise ValueError("Arithmetic result is not finite")
    return val


def _eval_ast_node(node: ast.AST, depth: int = 0) -> float:
    if depth > _MAX_AST_DEPTH:
        raise ValueError(f"Arithmetic expression exceeds max recursion depth ({_MAX_AST_DEPTH})")

    if isinstance(node, ast.Expression):
        return _eval_ast_node(node.body, depth + 1)

    if isinstance(node, ast.Constant):
        # Reject bool (subclass of int in Python), strings, bytes, None, complex
        if isinstance(node.value, bool) or not isinstance(node.value, (int, float)):
            raise ValueError(f"Unsupported literal type: {type(node.value).__name__}")
        try:
            val = float(node.value)
        except OverflowError as exc:
            raise ValueError("Numeric literal overflow") from exc
        return _check_finite(val)

    if isinstance(node, ast.UnaryOp):
        op_fn = _UNARY_OPS.get(type(node.op))
        if op_fn is None:
            raise ValueError(f"Unsupported unary operator: {type(node.op).__name__}")
        return _check_finite(op_fn(_eval_ast_node(node.operand, depth + 1)))

    if isinstance(node, ast.BinOp):
        op_fn = _BINARY_OPS.get(type(node.op))
        if op_fn is None:
            raise ValueError(f"Unsupported binary operator: {type(node.op).__name__}")
        lhs = _eval_ast_node(node.left, depth + 1)
        rhs = _eval_ast_node(node.right, depth + 1)
        if isinstance(node.op, ast.Div) and rhs == 0.0:
            raise ValueError("Division by zero in arithmetic expression")
        try:
            result = op_fn(lhs, rhs)
        except (OverflowError, ZeroDivisionError) as exc:
            raise ValueError(f"Arithmetic error: {exc}") from exc
        return _check_finite(result)

    if isinstance(node, ast.Call):
        if not isinstance(node.func, ast.Name) or node.func.id not in _ALLOWED_FUNCS:
            raise ValueError("Only whitelisted functions (min, max, abs, round) are permitted")
        if node.keywords:
            raise ValueError("Keyword arguments are not permitted in arithmetic expressions")
        args = [_eval_ast_node(arg, depth + 1) for arg in node.args]
        func_name = node.func.id
        if func_name == "abs":
            if len(args) != 1:
                raise ValueError("abs() expects exactly 1 argument")
            return _check_finite(abs(args[0]))
        if func_name == "round":
            if len(args) == 1:
                try:
                    return _check_finite(float(round(args[0])))
                except OverflowError as exc:
                    raise ValueError(f"round() overflow: {exc}") from exc
            if len(args) == 2:
                ndigits = args[1]
                if not ndigits.is_integer() or abs(ndigits) > _MAX_ROUND_NDIGITS:
                    raise ValueError(
                        f"round() second argument must be an integer within ±{_MAX_ROUND_NDIGITS}"
                    )
                try:
                    return _check_finite(float(round(args[0], int(ndigits))))
                except OverflowError as exc:
                    raise ValueError(f"round() overflow: {exc}") from exc
            raise ValueError("round() expects 1 or 2 arguments")
        if func_name in {"min", "max"}:
            if not args:
                raise ValueError(f"{func_name}() requires at least 1 argument")
            return _check_finite(float(min(args) if func_name == "min" else max(args)))

    raise ValueError(f"Forbidden AST construct: {type(node).__name__}")


def _check_paren_nesting(expr: str) -> None:
    depth = 0
    for ch in expr:
        if ch == "(":
            depth += 1
            if depth > _MAX_AST_DEPTH:
                raise ValueError(
                    f"Arithmetic expression exceeds max nesting depth ({_MAX_AST_DEPTH})"
                )
        elif ch == ")":
            depth = max(0, depth - 1)


def safe_eval_arithmetic(expr: str) -> float:
    """Safely evaluate a pure arithmetic expression using Python's AST (never eval())."""
    if not isinstance(expr, str) or not expr.strip():
        raise ValueError("Arithmetic expression must be a non-empty string")
    cleaned = expr.strip()
    if len(cleaned) > _MAX_EXPR_LEN:
        raise ValueError(f"Arithmetic expression exceeds maximum length ({_MAX_EXPR_LEN} chars)")
    _check_paren_nesting(cleaned)
    try:
        tree = ast.parse(cleaned, mode="eval")
    except (SyntaxError, RecursionError, MemoryError) as exc:
        raise ValueError(f"Invalid arithmetic syntax: {exc}") from exc

    node_count = sum(1 for _ in ast.walk(tree))
    if node_count > _MAX_AST_NODES:
        raise ValueError(f"Arithmetic expression exceeds maximum AST node count ({_MAX_AST_NODES})")

    try:
        return _eval_ast_node(tree, depth=0)
    except (OverflowError, RecursionError, ZeroDivisionError) as exc:
        raise ValueError(f"Arithmetic evaluation failed: {exc}") from exc


def parse_numeric_cell(value: str | int | float) -> float | None:
    """Parse a structured table cell (numbers, commas, currency, k/m/b suffixes, %) to float."""
    if isinstance(value, bool):
        return None
    if isinstance(value, (int, float)):
        val = float(value)
        return val if math.isfinite(val) else None
    if not isinstance(value, str):
        return None

    stripped = value.strip()
    if not stripped:
        return None

    match = _NUMERIC_CELL_RE.match(stripped)
    if not match:
        return None

    neg_paren = bool(match.group("neg_paren"))
    close_paren = bool(match.group("close_paren"))
    if neg_paren != close_paren:
        return None

    sign_before = match.group("sign")
    sign_after = match.group("sign_after")
    if sign_before and sign_after:
        return None

    sign = sign_before or sign_after
    number_str = match.group("number").replace(",", "")
    try:
        numeric = float(number_str)
    except ValueError:
        return None

    suffix = (match.group("suffix") or "").strip()
    if suffix and suffix != "%":
        multiplier = _SCALE_MULTIPLIERS.get(suffix.lower()) or _SCALE_MULTIPLIERS.get(suffix)
        if multiplier is None:
            return None
        numeric *= multiplier

    if neg_paren or sign in {"-", "−"}:
        numeric = -numeric

    return numeric if math.isfinite(numeric) else None


def _verify_table(
    table: StructuredTable,
    prefix: str,
    checks: list[VerificationCheck],
    errors: list[str],
) -> None:
    """Verify table shape, column totals, and row-level ratio checks."""
    table_key = f"{prefix}.table.{table.table_id}"
    num_cols = len(table.columns)
    num_rows = len(table.rows)

    if num_cols == 0 or num_rows == 0:
        msg = f"Table '{table.table_id}' must have at least 1 column and 1 row."
        checks.append(VerificationCheck(check_id=f"{table_key}.shape", category="table", passed=False, message=msg))
        errors.append(msg)
        return

    bad_rows = [idx for idx, row in enumerate(table.rows) if len(row) != num_cols]
    if bad_rows:
        msg = f"Table '{table.table_id}' has inconsistent column counts at rows {bad_rows} (expected {num_cols})."
        checks.append(VerificationCheck(check_id=f"{table_key}.shape", category="table", passed=False, message=msg))
        errors.append(msg)
        return

    checks.append(
        VerificationCheck(
            check_id=f"{table_key}.shape",
            category="table",
            passed=True,
            message=f"Table '{table.table_id}' shape valid ({num_rows} rows x {num_cols} cols).",
        )
    )

    # Column sum checks
    if table.total_row_index is not None and table.sum_check_columns:
        total_idx = table.total_row_index
        if not (0 <= total_idx < num_rows):
            msg = f"Table '{table.table_id}' total_row_index {total_idx} out of range (0..{num_rows - 1})."
            checks.append(VerificationCheck(check_id=f"{table_key}.sum_index", category="table", passed=False, message=msg))
            errors.append(msg)
        else:
            for col_idx in table.sum_check_columns:
                check_id = f"{table_key}.sum.col_{col_idx}"
                if not (0 <= col_idx < num_cols):
                    msg = f"Table '{table.table_id}' sum_check column index {col_idx} out of range."
                    checks.append(VerificationCheck(check_id=check_id, category="table", passed=False, message=msg))
                    errors.append(msg)
                    continue

                reported = parse_numeric_cell(table.rows[total_idx][col_idx])
                if reported is None:
                    msg = (
                        f"Table '{table.table_id}' total cell at row {total_idx}, col {col_idx} "
                        f"({table.rows[total_idx][col_idx]!r}) is not numeric."
                    )
                    checks.append(VerificationCheck(check_id=check_id, category="table", passed=False, message=msg))
                    errors.append(msg)
                    continue

                computed_sum = 0.0
                parse_failed = False
                for r_idx, row in enumerate(table.rows):
                    if r_idx == total_idx:
                        continue
                    cell_val = parse_numeric_cell(row[col_idx])
                    if cell_val is None:
                        msg = (
                            f"Table '{table.table_id}' sum column {col_idx} ('{table.columns[col_idx]}') "
                            f"has non-numeric cell at row {r_idx}: {row[col_idx]!r}."
                        )
                        checks.append(VerificationCheck(check_id=check_id, category="table", passed=False, message=msg))
                        errors.append(msg)
                        parse_failed = True
                        break
                    computed_sum += cell_val

                if parse_failed:
                    continue

                tolerance = max(1e-6, 0.005 * max(abs(computed_sum), abs(reported)))
                diff = abs(computed_sum - reported)
                passed = diff <= tolerance
                col_name = table.columns[col_idx]
                msg = (
                    f"Table '{table.table_id}' sum check col {col_idx} ('{col_name}'): "
                    f"computed={computed_sum:.4g}, reported={reported:.4g} (diff={diff:.4g}, tol={tolerance:.4g})."
                )
                checks.append(
                    VerificationCheck(
                        check_id=check_id,
                        category="table",
                        passed=passed,
                        message=msg,
                        details={
                            "column": col_name,
                            "computed_sum": computed_sum,
                            "reported_total": reported,
                            "tolerance": tolerance,
                        },
                    )
                )
                if not passed:
                    errors.append(msg)

    # Row-level ratio checks
    for r_rule_idx, rule in enumerate(table.ratio_checks):
        check_id = f"{table_key}.ratio.{r_rule_idx}"
        try:
            num_col = int(rule["numerator_col"])
            den_col = int(rule["denominator_col"])
            target_col = int(rule["target_col"])
            scale = float(rule.get("scale", 100.0))
            raw_tol = float(rule.get("tolerance", 0.25))
            if not math.isfinite(scale) or not math.isfinite(raw_tol):
                raise ValueError("ratio_checks scale and tolerance must be finite")
            tol = max(0.0, min(1.0, raw_tol))
        except (KeyError, TypeError, ValueError) as exc:
            msg = f"Table '{table.table_id}' ratio_checks[{r_rule_idx}] malformed: {exc}"
            checks.append(VerificationCheck(check_id=check_id, category="table", passed=False, message=msg))
            errors.append(msg)
            continue

        if not (0 <= num_col < num_cols and 0 <= den_col < num_cols and 0 <= target_col < num_cols):
            msg = f"Table '{table.table_id}' ratio_checks[{r_rule_idx}] column index out of range."
            checks.append(VerificationCheck(check_id=check_id, category="table", passed=False, message=msg))
            errors.append(msg)
            continue

        row_mismatches: list[str] = []
        for r_idx, row in enumerate(table.rows):
            num_val = parse_numeric_cell(row[num_col])
            den_val = parse_numeric_cell(row[den_col])
            target_val = parse_numeric_cell(row[target_col])
            if num_val is None or den_val is None or target_val is None or den_val == 0:
                row_mismatches.append(
                    f"row {r_idx}: non-numeric or zero denominator (num={row[num_col]!r}, den={row[den_col]!r}, target={row[target_col]!r})"
                )
                continue
            expected = (num_val / den_val) * scale
            diff = abs(expected - target_val)
            if diff > tol:
                row_mismatches.append(
                    f"row {r_idx}: expected {expected:.2f}, got {target_val:.2f} (diff={diff:.2f} > tol={tol})"
                )

        if row_mismatches:
            msg = f"Table '{table.table_id}' ratio check #{r_rule_idx} failed: " + "; ".join(row_mismatches)
            checks.append(
                VerificationCheck(
                    check_id=check_id,
                    category="table",
                    passed=False,
                    message=msg,
                    details={"mismatches": row_mismatches},
                )
            )
            errors.append(msg)
        else:
            checks.append(
                VerificationCheck(
                    check_id=check_id,
                    category="table",
                    passed=True,
                    message=(
                        f"Table '{table.table_id}' ratio check #{r_rule_idx} passed across all {num_rows} rows "
                        f"(col {num_col}/col {den_col} * {scale:g} == col {target_col} within ±{tol})."
                    ),
                )
            )


def _is_scaffold_populated(scaffold: Any) -> bool:
    if scaffold is None:
        return False
    return bool(
        scaffold.five_layer_outline
        and scaffold.pros_cons_dimensions
        and scaffold.recommendation_toolkit
        and scaffold.public_consensus_note.strip()
        and scaffold.useful_connectors
    )


def verify_jre_paper(paper_json: dict[str, Any], difficulty_mode: str) -> VerificationReport:
    """Deterministically verify schema, tables, AST math assertions, traps, and JRE compliance."""
    checks: list[VerificationCheck] = []
    errors: list[str] = []
    warnings: list[str] = []

    try:
        paper = JREPaperPayload.model_validate(paper_json)
    except ValidationError as exc:
        err_msgs = [f"{'.'.join(str(p) for p in err['loc'])}: {err['msg']}" for err in exc.errors()]
        msg = "Paper JSON failed JREPaperPayload schema validation: " + "; ".join(err_msgs)
        return VerificationReport(
            passed=False,
            checks=[
                VerificationCheck(
                    check_id="schema.validation",
                    category="structure",
                    passed=False,
                    message=msg,
                )
            ],
            errors=[msg],
            warnings=[],
        )

    checks.append(
        VerificationCheck(
            check_id="schema.validation",
            category="structure",
            passed=True,
            message="JREPaperPayload Pydantic schema validation passed.",
        )
    )

    effective_mode = difficulty_mode or paper.difficulty_mode
    if paper.difficulty_mode != effective_mode:
        warnings.append(
            f"Paper payload difficulty_mode ({paper.difficulty_mode}) differs from requested mode ({effective_mode})."
        )

    cn = paper.chinese_question
    en = paper.english_question

    # 1. Verify all StructuredTables in CN and EN
    if cn.real_facts_table is not None:
        _verify_table(cn.real_facts_table, "cn.real", checks, errors)
    for tbl in cn.fictional_tables:
        _verify_table(tbl, "cn.fictional", checks, errors)

    for df in en.data_files:
        for tbl in df.tables:
            _verify_table(tbl, f"en.{df.file_label.replace(' ', '_')}", checks, errors)

    # 2. Evaluate all MathAssertions via Safe AST Evaluator
    for q_prefix, assertions in (("cn", cn.math_assertions), ("en", en.math_assertions)):
        for assertion in assertions:
            check_id = f"{q_prefix}.math.{assertion.assertion_id}"
            try:
                actual = safe_eval_arithmetic(assertion.expression)
            except ValueError as exc:
                msg = (
                    f"Unsafe or invalid math assertion '{assertion.assertion_id}' "
                    f"({assertion.expression!r}): {exc}"
                )
                checks.append(
                    VerificationCheck(
                        check_id=check_id,
                        category="math",
                        passed=False,
                        message=msg,
                    )
                )
                errors.append(msg)
                continue

            diff = abs(actual - assertion.expected)
            passed = diff <= assertion.tolerance
            msg = (
                f"Math assertion '{assertion.assertion_id}' ({assertion.description}): "
                f"expr='{assertion.expression}' -> actual={actual:.4f}, expected={assertion.expected:.4f} "
                f"(diff={diff:.4f}, tol={assertion.tolerance})."
            )
            checks.append(
                VerificationCheck(
                    check_id=check_id,
                    category="math",
                    passed=passed,
                    message=msg,
                    details={
                        "expression": assertion.expression,
                        "actual": actual,
                        "expected": assertion.expected,
                        "tolerance": assertion.tolerance,
                    },
                )
            )
            if not passed:
                errors.append(msg)

    # 3. Chinese Compliance & Language Checks
    cn_text_parts: list[str] = [
        cn.title,
        cn.real_policy_background,
        cn.fictional_disclaimer,
        cn.scope_notes,
        cn.role,
        cn.proposal_summary,
        *cn.sub_tasks,
    ]
    cn_tables: list[StructuredTable] = []
    if cn.real_facts_table is not None:
        cn_tables.append(cn.real_facts_table)
    cn_tables.extend(cn.fictional_tables)
    for tbl in cn_tables:
        cn_text_parts.extend([tbl.title, tbl.unit_note, *tbl.columns])
        for row in tbl.rows:
            cn_text_parts.extend(str(cell) for cell in row)
    for trap in cn.planted_traps:
        cn_text_parts.extend(
            [trap.title, trap.embedded_location, trap.common_mistake, trap.expected_insight]
        )
    cn_combined_text = "\n".join(cn_text_parts)
    cjk_count = len(_CJK_CHAR_RE.findall(cn_combined_text))
    found_simplified = sorted({ch for ch in COMMON_SIMPLIFIED_CHARS if ch in cn_combined_text})
    if cjk_count < 20 or found_simplified:
        msg = (
            f"CN question must use Traditional Chinese (CJK chars={cjk_count}, "
            f"detected simplified chars={found_simplified})."
        )
        checks.append(
            VerificationCheck(
                check_id="cn.language.traditional",
                category="language",
                passed=False,
                message=msg,
                details={"cjk_count": cjk_count, "simplified_chars": found_simplified},
            )
        )
        errors.append(msg)
    else:
        checks.append(
            VerificationCheck(
                check_id="cn.language.traditional",
                category="language",
                passed=True,
                message=f"CN question uses Traditional Chinese ({cjk_count} CJK chars, 0 simplified chars).",
            )
        )

    # CN fictional disclaimer check
    if cn.fictional_tables:
        disclaimer = cn.fictional_disclaimer.strip()
        has_keyword = any(kw in disclaimer for kw in _DISCLAIMER_KEYWORDS)
        all_marked_fictional = all(tbl.is_fictional for tbl in cn.fictional_tables)
        if not disclaimer or not has_keyword or not all_marked_fictional:
            msg = (
                "CN question has fictional_tables but is missing an explicit fictional disclaimer "
                "or has a fictional table with is_fictional=False."
            )
            checks.append(
                VerificationCheck(
                    check_id="cn.compliance.fictional_disclaimer",
                    category="compliance",
                    passed=False,
                    message=msg,
                )
            )
            errors.append(msg)
        else:
            checks.append(
                VerificationCheck(
                    check_id="cn.compliance.fictional_disclaimer",
                    category="compliance",
                    passed=True,
                    message="CN question explicitly declares fictional practice data.",
                )
            )

    # CN sub_tasks >= 3 and non-empty scope_notes
    non_empty_subtasks = [s for s in cn.sub_tasks if s.strip()]
    if len(non_empty_subtasks) < 3:
        msg = f"CN question requires >= 3 sub-tasks (a)/(b)/(c); found {len(non_empty_subtasks)}."
        checks.append(
            VerificationCheck(
                check_id="cn.structure.sub_tasks",
                category="structure",
                passed=False,
                message=msg,
            )
        )
        errors.append(msg)
    else:
        checks.append(
            VerificationCheck(
                check_id="cn.structure.sub_tasks",
                category="structure",
                passed=True,
                message=f"CN question defines {len(non_empty_subtasks)} sub-tasks.",
            )
        )

    if not cn.scope_notes.strip():
        msg = "CN question requires non-empty scope_notes (口徑提示)."
        checks.append(
            VerificationCheck(
                check_id="cn.structure.scope_notes",
                category="structure",
                passed=False,
                message=msg,
            )
        )
        errors.append(msg)
    else:
        checks.append(
            VerificationCheck(
                check_id="cn.structure.scope_notes",
                category="structure",
                passed=True,
                message="CN question includes explicit scope_notes (口徑提示).",
            )
        )

    # 4. EN Data Files & Fictional Marker Checks
    min_files = 3 if effective_mode == "realistic" else 1
    if len(en.data_files) < min_files:
        msg = (
            f"EN question in '{effective_mode}' mode requires >= {min_files} data files; "
            f"found {len(en.data_files)}."
        )
        checks.append(
            VerificationCheck(
                check_id="en.structure.data_files",
                category="structure",
                passed=False,
                message=msg,
            )
        )
        errors.append(msg)
    else:
        checks.append(
            VerificationCheck(
                check_id="en.structure.data_files",
                category="structure",
                passed=True,
                message=f"EN question supplies {len(en.data_files)} structured data files.",
            )
        )

    inconsistent_fictional_tables = [
        f"{df.file_label}/{tbl.table_id}"
        for df in en.data_files
        if df.is_fictional
        for tbl in df.tables
        if not tbl.is_fictional
    ]
    has_en_tables = any(df.tables for df in en.data_files)
    missing_en_fictional_file = (
        effective_mode == "realistic"
        and has_en_tables
        and not any(df.is_fictional for df in en.data_files)
    )
    if inconsistent_fictional_tables or missing_en_fictional_file:
        msg_parts: list[str] = []
        if inconsistent_fictional_tables:
            msg_parts.append(
                "EN fictional data files contain tables marked is_fictional=False: "
                + ", ".join(inconsistent_fictional_tables)
            )
        if missing_en_fictional_file:
            msg_parts.append(
                "EN question in realistic mode with scenario tables must mark at least one "
                "Data File with is_fictional=True."
            )
        msg = " ".join(msg_parts)
        checks.append(
            VerificationCheck(
                check_id="en.compliance.fictional_markers",
                category="compliance",
                passed=False,
                message=msg,
            )
        )
        errors.append(msg)
    else:
        checks.append(
            VerificationCheck(
                check_id="en.compliance.fictional_markers",
                category="compliance",
                passed=True,
                message="All EN data files and nested tables carry consistent is_fictional markers.",
            )
        )

    # 5. Mode-Specific Rigor Checks
    if effective_mode == "realistic":
        for q_prefix, question in (("cn", cn), ("en", en)):
            distinct_types = {t.trap_type for t in question.planted_traps}
            if len(question.planted_traps) < 2 or len(distinct_types) < 2:
                msg = (
                    f"{q_prefix.upper()} question in realistic mode requires >= 2 planted traps "
                    f"with >= 2 distinct trap_types (found {len(question.planted_traps)} traps, "
                    f"{len(distinct_types)} distinct types)."
                )
                checks.append(
                    VerificationCheck(
                        check_id=f"{q_prefix}.rigor.traps",
                        category="compliance",
                        passed=False,
                        message=msg,
                    )
                )
                errors.append(msg)
            else:
                checks.append(
                    VerificationCheck(
                        check_id=f"{q_prefix}.rigor.traps",
                        category="compliance",
                        passed=True,
                        message=(
                            f"{q_prefix.upper()} question embeds {len(question.planted_traps)} planted traps "
                            f"across {len(distinct_types)} distinct trap types."
                        ),
                    )
                )

            if len(question.math_assertions) < 2:
                msg = (
                    f"{q_prefix.upper()} question in realistic mode requires >= 2 verified math_assertions "
                    f"(found {len(question.math_assertions)})."
                )
                checks.append(
                    VerificationCheck(
                        check_id=f"{q_prefix}.rigor.math_count",
                        category="math",
                        passed=False,
                        message=msg,
                    )
                )
                errors.append(msg)
            else:
                checks.append(
                    VerificationCheck(
                        check_id=f"{q_prefix}.rigor.math_count",
                        category="math",
                        passed=True,
                        message=f"{q_prefix.upper()} question has {len(question.math_assertions)} math assertions.",
                    )
                )

    elif effective_mode == "foundation":
        for q_prefix, question in (("cn", cn), ("en", en)):
            if not _is_scaffold_populated(question.framework_scaffold):
                msg = f"{q_prefix.upper()} question in foundation mode requires a populated framework_scaffold."
                checks.append(
                    VerificationCheck(
                        check_id=f"{q_prefix}.rigor.scaffold",
                        category="structure",
                        passed=False,
                        message=msg,
                    )
                )
                errors.append(msg)
            else:
                checks.append(
                    VerificationCheck(
                        check_id=f"{q_prefix}.rigor.scaffold",
                        category="structure",
                        passed=True,
                        message=f"{q_prefix.upper()} question includes a populated framework_scaffold.",
                    )
                )

    all_passed = len(errors) == 0 and all(chk.passed for chk in checks)
    return VerificationReport(
        passed=all_passed,
        checks=checks,
        errors=errors,
        warnings=warnings,
    )


def verify_jre_answer_key(
    paper_json: dict[str, Any],
    answer_key_json: dict[str, Any],
) -> VerificationReport:
    """Deterministically verify JREAnswerKeyPayload schema and trap-by-trap resolution coverage."""
    checks: list[VerificationCheck] = []
    errors: list[str] = []
    warnings: list[str] = []

    try:
        ak = JREAnswerKeyPayload.model_validate(answer_key_json)
    except ValidationError as exc:
        err_msgs = [f"{'.'.join(str(p) for p in err['loc'])}: {err['msg']}" for err in exc.errors()]
        msg = "Answer key JSON failed JREAnswerKeyPayload schema validation: " + "; ".join(err_msgs)
        return VerificationReport(
            passed=False,
            checks=[
                VerificationCheck(
                    check_id="ak.schema.validation",
                    category="structure",
                    passed=False,
                    message=msg,
                )
            ],
            errors=[msg],
            warnings=[],
        )

    checks.append(
        VerificationCheck(
            check_id="ak.schema.validation",
            category="structure",
            passed=True,
            message="JREAnswerKeyPayload Pydantic schema validation passed.",
        )
    )

    for q_prefix, q_field, key_obj in (
        ("cn", "chinese_question", ak.chinese_key),
        ("en", "english_question", ak.english_key),
    ):
        q_data = paper_json.get(q_field) if isinstance(paper_json, dict) else {}
        planted_traps = (q_data or {}).get("planted_traps") or []
        expected_ids = [
            str(t.get("trap_id")).strip()
            for t in planted_traps
            if isinstance(t, dict) and str(t.get("trap_id") or "").strip()
        ]

        resolved_map: dict[str, str] = {}
        for item in key_obj.trap_resolutions:
            tid = str(item.get("trap_id") or "").strip()
            res = str(item.get("resolution") or "").strip()
            if tid and res:
                resolved_map[tid] = res

        missing = [tid for tid in expected_ids if tid not in resolved_map]
        check_id = f"ak.{q_prefix}.trap_resolutions"
        if missing:
            msg = (
                f"{q_prefix.upper()} answer key is missing non-empty trap_resolutions for "
                f"planted trap_id(s): {', '.join(missing)}."
            )
            checks.append(
                VerificationCheck(
                    check_id=check_id,
                    category="compliance",
                    passed=False,
                    message=msg,
                    details={"missing_trap_ids": missing, "expected_trap_ids": expected_ids},
                )
            )
            errors.append(msg)
        else:
            checks.append(
                VerificationCheck(
                    check_id=check_id,
                    category="compliance",
                    passed=True,
                    message=(
                        f"{q_prefix.upper()} answer key resolves all {len(expected_ids)} "
                        "planted trap(s)."
                    ),
                )
            )

    all_passed = len(errors) == 0 and all(chk.passed for chk in checks)
    return VerificationReport(
        passed=all_passed,
        checks=checks,
        errors=errors,
        warnings=warnings,
    )


def _split_english_sentences(text: str) -> list[str]:
    """Split English prose into sentences while ignoring decimal points and common abbreviations."""
    cleaned = _EN_ABBREV_RE.sub(lambda m: m.group(0).replace(".", ""), text)
    # Protect decimal numbers such as 4.5 or 27.1
    cleaned = re.sub(r"(?<=\d)\.(?=\d)", "<DOT>", cleaned)
    parts = re.split(r"[.!?]+(?:\s+|$)|\n+", cleaned)
    sentences = [p.replace("<DOT>", ".").strip() for p in parts if _EN_WORD_RE.search(p)]
    return sentences


def compute_jre_essay_metrics(
    question_key: str, essay_text: str
) -> dict[str, int | float | list[str]]:
    """Compute deterministic structural and prose metrics for CN or EN JRE candidate essays.

    Every value strictly adheres to `int | float | list[str]` for JREGradingReport compatibility.
    """
    text = essay_text or ""
    paragraphs = [p.strip() for p in re.split(r"\n+", text.strip()) if p.strip()]
    paragraph_count = len(paragraphs)
    total_characters = len(re.sub(r"\s+", "", text))

    if question_key == "cn":
        chinese_chars = _CJK_CHAR_RE.findall(text)
        chinese_char_count = len(chinese_chars)
        estimated_grid_pages = round(chinese_char_count / 300.0, 2)

        colloquial_found: list[str] = []
        colloquial_total = 0
        for token in CANTONESE_COLLOQUIALISMS:
            cnt = text.count(token)
            if cnt > 0:
                colloquial_found.append(token)
                colloquial_total += cnt

        simplified_found: list[str] = []
        simplified_total = 0
        for ch in COMMON_SIMPLIFIED_CHARS:
            cnt = text.count(ch)
            if cnt > 0:
                simplified_found.append(ch)
                simplified_total += cnt

        style_notes: list[str] = []
        if colloquial_total > 0:
            style_notes.append(
                f"偵測到 {colloquial_total} 處粵語口語字（{'、'.join(colloquial_found)}），建議全篇改用香港書面政務中文。"
            )
        if simplified_total > 0:
            style_notes.append(
                f"偵測到 {simplified_total} 處簡體字（{'、'.join(simplified_found)}），香港 JRE 中文卷應統一使用繁體中文。"
            )
        if chinese_char_count < 600:
            style_notes.append(
                f"目前中文總字數為 {chinese_char_count} 字（約 {estimated_grid_pages} 頁 300 字原稿紙），建議擴充至 900–1,400 字以充分展開數據剖析與反方論證。"
            )

        return {
            "paragraph_count": paragraph_count,
            "total_characters": total_characters,
            "chinese_char_count": chinese_char_count,
            "word_count": chinese_char_count,
            "estimated_grid_pages": estimated_grid_pages,
            "cantonese_colloquialisms_detected": colloquial_found,
            "cantonese_colloquialism_count": colloquial_total,
            "simplified_chars_detected": simplified_found,
            "simplified_char_warning_count": simplified_total,
            "style_notes": style_notes,
        }

    # English essay metrics
    words = _EN_WORD_RE.findall(text)
    word_count = len(words)
    sentences = _split_english_sentences(text)
    sentence_count = len(sentences)
    avg_words_per_sentence = round(word_count / sentence_count, 2) if sentence_count > 0 else 0.0
    long_sentence_count = sum(1 for s in sentences if len(_EN_WORD_RE.findall(s)) > 22)

    first_person_singular_count = len(re.findall(r"\bI\b", text))
    first_person_pronoun_count = len(re.findall(r"\b(?:I|me|my|mine|we|us|our|ours)\b", text, re.IGNORECASE))
    second_person_matches = [
        m.lower() for m in re.findall(r"\b(?:you|your|yours|yourself|yourselves)\b", text, re.IGNORECASE)
    ]
    second_person_pronoun_count = len(second_person_matches)
    flagged_second_person_terms = sorted(set(second_person_matches))

    style_notes = []
    if avg_words_per_sentence > 22.0:
        style_notes.append(
            f"Average sentence length is {avg_words_per_sentence} words (exceeds the crisp <= 22-word civil-service benchmark); break dense clauses into concise sentences."
        )
    if second_person_pronoun_count > 0:
        style_notes.append(
            f"Detected {second_person_pronoun_count} second-person pronoun(s) ({', '.join(flagged_second_person_terms)}); replace informal 'you/your' with neutral institutional framing (e.g., 'the Bureau')."
        )
    if first_person_singular_count > 0:
        style_notes.append(
            f"First-person 'I' appears {first_person_singular_count} time(s); executive advisory usage such as 'I recommend' is acceptable in JRE policy papers if kept restrained."
        )

    return {
        "paragraph_count": paragraph_count,
        "total_characters": total_characters,
        "word_count": word_count,
        "sentence_count": sentence_count,
        "avg_words_per_sentence": avg_words_per_sentence,
        "long_sentence_count": long_sentence_count,
        "first_person_singular_count": first_person_singular_count,
        "first_person_pronoun_count": first_person_pronoun_count,
        "second_person_pronoun_count": second_person_pronoun_count,
        "flagged_second_person_terms": flagged_second_person_terms,
        "style_notes": style_notes,
    }
