import React from "react";
import type { StructuredTable } from "@/lib/types";

interface StructuredTableViewProps {
  table: StructuredTable;
  className?: string;
}

function isNumericCell(val: string | number): boolean {
  if (typeof val === "number") return true;
  const trimmed = val.trim();
  if (!trimmed) return false;
  return /^[+-]?[$€£¥HK$]*\s*\d[\d,]*(?:\.\d+)?%?(?:\s*(?:億|萬|元|人|宗|個|M|B|K))?$/i.test(
    trimmed
  );
}

function isTotalRow(
  row: (string | number)[],
  rowIdx: number,
  totalRowIndex?: number | null
): boolean {
  if (typeof totalRowIndex === "number" && totalRowIndex === rowIdx) {
    return true;
  }
  const first = String(row[0] ?? "").trim();
  return /^(總計|合計|小計|Total|Grand Total|All|Overall)/i.test(first);
}

export function StructuredTableView({
  table,
  className = "",
}: StructuredTableViewProps) {
  return (
    <div
      className={`overflow-hidden rounded-md border border-[#E6E3DA] bg-white shadow-[0_1px_2px_rgba(15,41,66,0.03)] ${className}`}
    >
      <div className="flex flex-wrap items-center justify-between gap-2 border-b border-[#E6E3DA] bg-[#FAF9F5] px-4 py-2.5">
        <div className="min-w-0">
          <h4 className="font-editorial text-sm font-semibold text-[#0F2942]">
            {table.title}
          </h4>
          {table.unit_note && (
            <p className="mt-0.5 text-xs text-[#525B65]">{table.unit_note}</p>
          )}
        </div>
        <span
          className={`inline-flex shrink-0 items-center rounded-sm border px-2 py-0.5 text-[11px] font-medium tracking-wide ${
            table.is_fictional
              ? "border-[#FDE68A] bg-[#FFFBEB] text-[#B45309]"
              : "border-[#BBF7D0] bg-[#ECFDF5] text-[#166534]"
          }`}
        >
          {table.is_fictional ? "虛構練習數據" : "官方背景數據"}
        </span>
      </div>

      <div className="overflow-x-auto">
        <table className="w-full border-collapse text-left text-xs sm:text-[13px]">
          <thead>
            <tr className="border-b border-[#D5D0C3] bg-[#F6F4EE] text-[#0F2942]">
              {table.columns.map((col, idx) => (
                <th
                  key={`${table.table_id}-col-${idx}`}
                  scope="col"
                  className={`px-3.5 py-2.5 font-semibold whitespace-nowrap ${
                    idx > 0 ? "text-right" : "text-left"
                  }`}
                >
                  {col}
                </th>
              ))}
            </tr>
          </thead>
          <tbody className="divide-y divide-[#EDEAE1]">
            {table.rows.map((row, rIdx) => {
              const total = isTotalRow(row, rIdx, table.total_row_index);
              return (
                <tr
                  key={`${table.table_id}-row-${rIdx}`}
                  data-total-row={total ? "true" : undefined}
                  className={
                    total
                      ? "border-t-2 border-[#0F2942]/30 bg-[#FAF9F5] font-semibold text-[#0F2942]"
                      : "hover:bg-[#FAF9F5]/70 text-[#1C232B]"
                  }
                >
                  {row.map((cell, cIdx) => {
                    const numeric = cIdx > 0 && isNumericCell(cell);
                    return (
                      <td
                        key={`${table.table_id}-cell-${rIdx}-${cIdx}`}
                        className={`px-3.5 py-2 align-top ${
                          numeric || cIdx > 0
                            ? "text-right tabular-nums"
                            : "text-left"
                        } ${total ? "font-semibold" : ""}`}
                      >
                        {typeof cell === "number"
                          ? cell.toLocaleString("en-US")
                          : cell}
                      </td>
                    );
                  })}
                </tr>
              );
            })}
          </tbody>
        </table>
      </div>
    </div>
  );
}
