"""HK JRE policy tension taxonomy and clean-room civil-service structural frameworks."""

from __future__ import annotations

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

RUBRIC_DIMENSIONS: list[dict[str, str]] = [
    {
        "dimension_id": "issue_framing_stance",
        "name": "Problem Framing & Conditional Stance Clarity",
        "zh_name": "問題界定與條件式立場清晰度",
    },
    {
        "dimension_id": "quantitative_denominator_accuracy",
        "name": "Quantitative Rigour & Denominator Accuracy",
        "zh_name": "數據解讀與分母口徑準確度",
    },
    {
        "dimension_id": "multi_stakeholder_steelmanning",
        "name": "Multi-Stakeholder Balance & Steelmanning",
        "zh_name": "多方持份者權衡與反方剖析",
    },
    {
        "dimension_id": "statutory_fiscal_feasibility",
        "name": "Statutory Authority & Fiscal/Operational Feasibility",
        "zh_name": "法定權限、財政及執行可行性",
    },
    {
        "dimension_id": "distinct_recommendations",
        "name": "Distinctness & Concrete Design of Recommendations",
        "zh_name": "建議方案互補性與落地細節",
    },
    {
        "dimension_id": "civil_service_prose_structure",
        "name": "Structure, Signposting & Civil-Service Register",
        "zh_name": "篇章結構與政務公文語體",
    },
]

EO_GUARDRAILS: list[dict[str, str]] = [
    {
        "check_name": "Formal Register & Zero Colloquialism",
        "description": "Traditional Chinese formal written prose free of Cantonese colloquialisms (CN) or crisp official English avoiding conversational 'you/your' (EN).",
    },
    {
        "check_name": "Sentence Crispness & Paragraph Focus",
        "description": "Clear topic sentences, one core idea per paragraph, and disciplined sentence length (EN benchmark <= 22 words/sentence on average).",
    },
    {
        "check_name": "Evidence Fidelity (Zero Fabricated Statistics)",
        "description": "Relies strictly on figures supplied in the prompt/data files without inventing unverified numbers or misquoting scopes.",
    },
    {
        "check_name": "Neutral Executive Tone & Actionable Ownership",
        "description": "Balances competing public values objectively, avoids polemical language, and specifies accountable bureaus/timelines/KPIs.",
    },
]
