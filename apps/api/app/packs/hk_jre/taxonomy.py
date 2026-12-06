"""HK JRE policy tension taxonomy, shared archetype classifier, and civil-service frameworks."""

from __future__ import annotations

from typing import Any

from app.packs.base import TensionArchetype

HK_JRE_TAXONOMY: list[TensionArchetype] = [
    TensionArchetype(
        id="welfare_distribution",
        name_zh="民生與福利分配",
        name_en="Welfare & Public Resource Distribution",
        tension="社會公平與精準扶弱 vs 公共財政可持續性與資源運用效率",
        values="Equity, Targeting Precision, Fiscal Prudence, Social Safety Net",
        common_pitfall="將總受惠人次與不重複受惠人數混為一談，或忽略長遠經常開支與人手供應瓶頸。",
    ),
    TensionArchetype(
        id="economy_industry",
        name_zh="經濟與產業政策",
        name_en="Economy, Trade & Industrial Policy",
        tension="短期營運效率與市場調節 vs 長遠產業升級與區域競爭力",
        values="Competitiveness, Market Efficiency, Fiscal Discipline, SME Viability",
        common_pitfall="誤把三年總撥款等同於逐年現金流達標，或依賴大型企業為主的非代表性調查。",
    ),
    TensionArchetype(
        id="regulation_freedom",
        name_zh="規管與自由的張力",
        name_en="Public Regulation vs. Commercial & Individual Freedom",
        tension="法定公共保障與外部性治理 vs 商業運作彈性與市民選擇自由",
        values="Proportionality, Statutory Authority, Compliance Cost, Public Interest",
        common_pitfall="越權建議由行政部門直接撤銷牌照或懲處無法控制源頭的從屬持份者，忽略法定權限與相稱原則。",
    ),
    TensionArchetype(
        id="resources_environment",
        name_zh="公共資源與環境",
        name_en="Public Resources, Land & Environmental Sustainability",
        tension="城市基建發展與短期便利 vs 減碳承諾、生態保育與代際公平",
        values="Sustainability, Polluter-Pays, Land-Use Trade-offs, Transition Feasibility",
        common_pitfall="只談減排願景而忽略配套基建、過渡期成本轉嫁基層或特殊行業豁免條件。",
    ),
    TensionArchetype(
        id="social_consensus",
        name_zh="社會共識與價值衝突",
        name_en="Social Consensus, Governance & Competing Values",
        tension="個人私隱與多元價值 vs 公共秩序、問責機制與社區和諧",
        values="Legitimacy, Procedural Fairness, Privacy Safeguards, Public Trust",
        common_pitfall="將單一界別的強硬立場當作全港民意共識，或未能就反對者核心關切設計緩衝機制。",
    ),
    TensionArchetype(
        id="tech_new_economy",
        name_zh="科技與新經濟監管",
        name_en="Technology Adoption & New-Economy Governance",
        tension="科技創新與生產力躍升 vs 傳統從業員生計、演算法風險與私隱保障",
        values="Innovation Readiness, Algorithmic Accountability, Data Governance, Just Transition",
        common_pitfall="盲目依賴單一技術工具（如高誤判率偵測軟件）而忽略數據私隱、法律責任與人為覆核。",
    ),
]

VALID_ARCHETYPE_IDS: frozenset[str] = frozenset(item.id for item in HK_JRE_TAXONOMY)

# Single source of truth for deterministic HK JRE article classification & fallback clustering
ARCHETYPE_CLASSIFICATION_RULES: tuple[
    tuple[str, str, str, list[str], tuple[str, ...]], ...
] = (
    (
        "welfare_distribution",
        "民生與福利資源配置焦點",
        "Welfare, Healthcare & Housing Policy Focus",
        ["勞工及福利局", "醫務衞生局", "房屋局", "基層及長者市民", "社會服務機構"],
        (
            "醫療",
            "醫院",
            "急症",
            "公屋",
            "房屋",
            "長者",
            "福利",
            "扶貧",
            "綜援",
            "津貼",
            "基層",
            "housing",
            "hospital",
            "health",
            "healthcare",
            "elderly",
            "welfare",
            "pension",
        ),
    ),
    (
        "economy_industry",
        "經濟轉型、公共財政與產業政策焦點",
        "Economic Competitiveness, Budget & Industry Focus",
        ["財政司司長辦公室", "商務及經濟發展局", "本地中小企", "金融及旅遊業界", "納稅人"],
        (
            "經濟",
            "財政",
            "預算",
            "預算案",
            "貿易",
            "金融",
            "旅遊",
            "盛事",
            "人才",
            "機場",
            "港口",
            "物流",
            "貨運",
            "股市",
            "economy",
            "trade",
            "finance",
            "tourism",
            "budget",
            "talent",
            "logistics",
            "freight",
            "port",
            "market",
        ),
    ),
    (
        "regulation_freedom",
        "公共規管、執法與營商彈性焦點",
        "Public Regulation, Safety & Market Freedom Focus",
        ["相關政策局及執法部門", "業界商會", "前線從業員", "消費者及市民", "立法會議員"],
        (
            "規管",
            "法例",
            "條例",
            "罰款",
            "牌照",
            "監管",
            "執法",
            "安全",
            "控煙",
            "禁煙",
            "私隱",
            "交通",
            "regulation",
            "law",
            "bill",
            "license",
            "licensing",
            "tobacco",
            "privacy",
            "safety",
            "transport",
        ),
    ),
    (
        "resources_environment",
        "土地資源、基建發展與環境可持續焦點",
        "Land Supply, Infrastructure & Sustainability Focus",
        ["發展局", "環境及生態局", "環保團體", "建造及物業業界", "受影響社區居民"],
        (
            "環保",
            "減廢",
            "碳",
            "碳中和",
            "能源",
            "氣候",
            "垃圾",
            "回收",
            "填海",
            "土地",
            "北部都會區",
            "基建",
            "冷氣",
            "climate",
            "energy",
            "waste",
            "recycling",
            "land",
            "green",
            "environment",
            "cooling",
        ),
    ),
    (
        "tech_new_economy",
        "創科監管、人工智能與數碼經濟焦點",
        "AI Governance, Digital Economy & Innovation Focus",
        ["創新科技及工業局", "科技企業及初創", "傳統受影響從業員", "私隱專員公署", "數碼服務用戶"],
        (
            "科技",
            "創科",
            "數碼",
            "人工智能",
            "網約車",
            "網約",
            "的士",
            "平台",
            "網絡",
            "數據",
            "ai",
            "ride-hailing",
            "tech",
            "digital",
            "cyber",
            "data",
            "platform",
            "innovation",
        ),
    ),
    (
        "social_consensus",
        "教育、文化保育與社會價值共識焦點",
        "Education, Culture & Social Consensus Focus",
        ["教育局", "文化體育及旅遊局", "學界及家長", "青年及社區組織", "公眾人士"],
        (
            "教育",
            "學校",
            "大學",
            "學生",
            "青年",
            "家庭",
            "文化",
            "體育",
            "社區",
            "保育",
            "價值",
            "education",
            "school",
            "university",
            "youth",
            "culture",
            "heritage",
            "community",
        ),
    ),
)


def classify_hk_jre_archetype(text: str, valid_ids: list[str] | None = None) -> str:
    """Classify policy text into the strongest matching HK JRE tension archetype."""
    allowed = set(valid_ids) if valid_ids is not None else set(VALID_ARCHETYPE_IDS)
    lower = (text or "").lower()
    best_id = (
        valid_ids[0]
        if valid_ids
        else "regulation_freedom"
    )
    best_hits = 0
    for arch_id, _zh, _en, _stakeholders, keywords in ARCHETYPE_CLASSIFICATION_RULES:
        if arch_id not in allowed:
            continue
        hits = sum(1 for kw in keywords if kw in lower)
        if hits > best_hits:
            best_hits = hits
            best_id = arch_id
    return best_id


def cluster_hk_jre_articles_fallback(
    articles: list[dict[str, Any]],
    valid_ids: list[str] | None = None,
) -> list[dict[str, Any]]:
    """Deterministically group HK news items by tension archetype using shared taxonomy rules."""
    if not articles:
        return []
    allowed = set(valid_ids) if valid_ids is not None else set(VALID_ARCHETYPE_IDS)

    buckets: dict[str, list[dict[str, Any]]] = {}
    for art in articles:
        blob = (
            f"{art.get('title', '')} {art.get('summary', '')} "
            f"{str(art.get('extracted_text', ''))[:400]}"
        )
        matched_arch = classify_hk_jre_archetype(blob, valid_ids=list(allowed))
        buckets.setdefault(matched_arch, []).append(art)

    live_clusters: list[dict[str, Any]] = []
    for arch_id, label_zh, label_en, stakeholders, _kws in ARCHETYPE_CLASSIFICATION_RULES:
        group = buckets.get(arch_id)
        if not group:
            continue
        lead_zh = next((a for a in group if str(a.get("language", "")).startswith("zh")), group[0])
        lead_en = next((a for a in group if str(a.get("language", "")).startswith("en")), group[0])
        zh_headline = str(lead_zh.get("title", "")).strip()[:120]
        en_headline = str(lead_en.get("title", "")).strip()[:120]
        source_names = sorted({str(a.get("source_name", "HK Media")) for a in group[:5]})
        summary_parts = [
            f"綜合 {', '.join(source_names[:3])} 等 {len(group)} 篇最新報道：{zh_headline}。"
        ]
        for extra in group[1:3]:
            t = str(extra.get("title", "")).strip()
            if t and t != zh_headline:
                summary_parts.append(f"相關動態：{t[:90]}。")
        live_clusters.append(
            {
                "title_zh": f"【{label_zh}】{zh_headline}"[:280],
                "title_en": f"[{label_en}] {en_headline}"[:280],
                "tension_archetype": arch_id,
                "policy_summary": " ".join(summary_parts)[:600],
                "stakeholders": list(stakeholders),
                "source_article_ids": [
                    int(a["id"]) for a in group[:8] if a.get("id") is not None
                ],
                "score": min(96, 76 + len(group) * 2),
            }
        )
    return live_clusters


# Clean-room abstracted 5-layer executive policy essay architecture (Chinese & English)
FIVE_LAYER_OUTLINE_ZH: list[str] = [
    "第一層｜引言與立場界定：簡潔交代政策背景、數據口徑與核心張力，開宗明義提出明確及具條件的政策建議。",
    "第二層｜核心論證（分維度剖析利弊）：圍繞經濟、社會、文化及環境等相關維度，結合準確分母與比例數據支撐立場。",
    "第三層｜最強反方與風險回應（Steelmanning）：主動辨識最具說服力的反對理據、法定權限限制或執行缺口，提出具體反駁與緩解條件。",
    "第四層｜實務配套與分階段路線圖：運用多元政策工具提出互不重疊的補充措施，列明負責部門、資源來源與覆檢指標。",
    "第五層｜總結：重申如何在多重公共價值之間取得相稱平衡，以務實穩健的政務語氣收結。",
]

FIVE_LAYER_OUTLINE_EN: list[str] = [
    "Layer 1 — Executive Context & Clear Recommendation: Define the policy dilemma, verify data scope/denominators, and state a decisive, conditional recommendation upfront.",
    "Layer 2 — Structured Appraisal (Multi-Dimensional Weighing): Evaluate the competing options across relevant Economic, Social, Cultural, and Environmental dimensions using verified figures.",
    "Layer 3 — Steelmanned Counterargument & Risk Mitigation: Directly address the strongest objection, statutory or fiscal constraints (e.g., cash-flow phasing), and unintended behavioural distortions.",
    "Layer 4 — Actionable Safeguards & Implementation Roadmap: Pair distinct complementary instruments (consultation, phased rollout, governance audit, review KPIs) with clear institutional ownership.",
    "Layer 5 — Concise Conclusion: Synthesise the value trade-off and reaffirm why the recommended package best serves the long-term public interest.",
]

FOUR_DIMENSION_ANALYSIS: dict[str, dict[str, str]] = {
    "Economic": {
        "zh": "經濟維度",
        "focus": "Fiscal sustainability, annual cash-flow phasing, compliance burden on SMEs, market incentives, and long-term competitiveness.",
    },
    "Social": {
        "zh": "社會維度",
        "focus": "Distributional fairness, protection of vulnerable groups, public service accessibility, workforce transition, and stakeholder consensus.",
    },
    "Cultural": {
        "zh": "文化與制度維度",
        "focus": "Civic norms, behavioural habits, institutional trust, privacy expectations, and professional autonomy.",
    },
    "Environmental": {
        "zh": "環境與可持續發展維度",
        "focus": "Decarbonisation targets, energy/resource efficiency, local nuisance (noise/emissions), and long-term urban resilience.",
    },
}

SEVEN_RECOMMENDATION_TOOLKIT: list[dict[str, str]] = [
    {
        "id": "public_consultation",
        "name_en": "Public Consultation",
        "name_zh": "公眾諮詢與持份者協作",
        "guidance": "Structured engagement with affected industries, district bodies, and service users before finalising statutory thresholds.",
    },
    {
        "id": "overseas_reference",
        "name_en": "Overseas Reference",
        "name_zh": "借鏡海外及區域經驗",
        "guidance": "Adapt proven regulatory or operational benchmarks (e.g., Singapore, EU, Mainland cities) with explicit localisation to Hong Kong's statutory and spatial context.",
    },
    {
        "id": "education_promotion",
        "name_en": "Education & Promotion",
        "name_zh": "公眾教育與資訊透明",
        "guidance": "Targeted capacity building, clear operational guidelines, and transparent performance disclosure to shift behaviour without heavy-handed policing.",
    },
    {
        "id": "timely_review",
        "name_en": "Timely Review",
        "name_zh": "定期檢討與績效指標",
        "guidance": "Time-bound pilot evaluation (e.g., 12–24 months) with pre-declared KPIs, sunset clauses, and LegCo reporting.",
    },
    {
        "id": "policy_restriction",
        "name_en": "Policy Restriction",
        "name_zh": "精準規管與防濫用條款",
        "guidance": "Proportionate eligibility caps, audit trails, statutory exemptions for mission-critical operations, and anti-gaming rules.",
    },
    {
        "id": "grace_period",
        "name_en": "Grace Period",
        "name_zh": "過渡期與分階段落實",
        "guidance": "Phased compliance timelines (e.g., large operators first, SMEs later) paired with transitional technical or financial assistance.",
    },
    {
        "id": "other_replacements",
        "name_en": "Other Replacements",
        "name_zh": "替代方案與結構性配套",
        "guidance": "Non-punitive structural alternatives such as targeted co-payments, green leases, shared infrastructure, or process redesign.",
    },
]

# Unambiguous Cantonese colloquial characters to flag in formal HK written Chinese
CANTONESE_COLLOQUIALISMS: tuple[str, ...] = (
    "唔",
    "啲",
    "喺",
    "佢",
    "乜",
    "嘅",
    "咁",
    "冇",
    "嘢",
    "咗",
    "睇",
    "嚟",
)

# Unambiguous Simplified-only Chinese characters (excluded any character also valid in HK Traditional)
COMMON_SIMPLIFIED_CHARS: tuple[str, ...] = (
    "这",
    "们",
    "为",
    "与",
    "应",
    "发",
    "体",
    "关",
    "国",
    "会",
    "对",
    "时",
    "进",
    "经",
    "济",
    "业",
    "产",
    "设",
    "计",
    "数",
    "据",
    "显",
    "问",
    "题",
    "处",
    "议",
    "员",
    "长",
    "区",
    "务",
    "实",
    "际",
    "现",
    "资",
    "费",
    "权",
    "总",
    "动",
    "运",
    "电",
    "网",
)

# 6 Modern Policy Rigour Rubric Dimensions (aligned with implementation_plan.md)
RUBRIC_DIMENSIONS: list[dict[str, str]] = [
    {
        "dimension_id": "task_coverage",
        "name": "Task Coverage & Problem Framing",
        "zh_name": "審題與任務覆蓋",
    },
    {
        "dimension_id": "stance_tradeoffs",
        "name": "Stance Clarity & Value Trade-offs",
        "zh_name": "立場清晰與取捨交代",
    },
    {
        "dimension_id": "quantitative_denominator_accuracy",
        "name": "Data Scope & Denominator Accuracy",
        "zh_name": "數據口徑與分母準確性",
    },
    {
        "dimension_id": "multi_stakeholder_steelmanning",
        "name": "Strongest Counterargument (Steelmanning)",
        "zh_name": "最強反方回應（Steelmanning）",
    },
    {
        "dimension_id": "statutory_fiscal_feasibility",
        "name": "Actionable Feasibility & Statutory Authority",
        "zh_name": "建議可執行性與法定權責意識",
    },
    {
        "dimension_id": "evidence_boundaries",
        "name": "Evidence Boundaries (Zero Fabricated Data)",
        "zh_name": "證據邊界（不編造數據）",
    },
]

# 4 EO Civil-Service Writing Guardrails (aligned with implementation_plan.md)
EO_GUARDRAILS: list[dict[str, str]] = [
    {
        "check_name": "Five-Layer Structural Completeness",
        "description": "Follows clear five-layer executive policy progression (context/stance, multi-dimensional appraisal, steelmanned counterargument, distinct safeguards/roadmap, concise conclusion).",
    },
    {
        "check_name": "Paragraph Focus & Sentence Conciseness",
        "description": "Maintains crisp sentences and disciplined paragraphs (EN average sentence length <= 22 words; CN free of Cantonese colloquialisms like 唔/啲/喺/佢/乜 and simplified characters).",
    },
    {
        "check_name": "Formal Register & Consistent Polarity",
        "description": "Uses objective third-person/advisory civil-service register (avoiding conversational 'you/your') with consistent, proportionate evaluative polarity.",
    },
    {
        "check_name": "Constructive Civil-Service Tone (Avoid Attacking Existing Policy)",
        "description": "Frames gaps and trade-offs constructively within institutional boundaries without polemically attacking existing government policy.",
    },
]
