"""100% clean-room, original Hong Kong JRE mock exam fixtures and mock pipeline helpers.

All fictional scenario tables and math assertions are mathematically airtight and verified
against `verify_jre_paper()`. Zero copyrighted prose or third-party mock questions are used.
"""

from __future__ import annotations

import re
from datetime import date
from typing import Any

from app.packs.hk_jre.schemas import (
    ChinesePolicyQuestion,
    EnglishCaseQuestion,
    EnglishDataFile,
    EOStyleGuardrailCheck,
    FrameworkScaffold,
    JREAnswerKeyPayload,
    JREGradingReport,
    JREPaperPayload,
    MathAssertion,
    ParagraphCritique,
    PlantedTrap,
    QuestionAnswerKey,
    RubricDimensionScore,
    SourceAttribution,
    StructuredTable,
    TrapCheckResult,
)
from app.packs.hk_jre.taxonomy import (
    EO_GUARDRAILS,
    FIVE_LAYER_OUTLINE_EN,
    FIVE_LAYER_OUTLINE_ZH,
    RUBRIC_DIMENSIONS,
)


def _today_str(as_of_date: str | None) -> str:
    return as_of_date or date.today().isoformat()


def _detect_variant(
    topic_hint: str | None = None,
    variant: int = 0,
    paper_json: dict[str, Any] | None = None,
) -> int:
    if paper_json:
        cn_title = str(paper_json.get("chinese_question", {}).get("title", ""))
        en_title = str(paper_json.get("english_question", {}).get("title", ""))
        combined = f"{cn_title} {en_title}".lower()
        if any(k in combined for k in ("長者", "安老", "居家照護", "ai-literacy", "secondary school")):
            return 1
        return 0
    if topic_hint:
        hint = topic_hint.lower()
        if any(k in hint for k in ("冷氣", "商廈", "能源", "貨運", "物流", "cooling", "freight", "logistics")):
            return 0
        if any(k in hint for k in ("長者", "安老", "居家照護", "福利", "elderly", "welfare", "school", "education")) or re.search(
            r"\bai\b", hint
        ):
            return 1
    return variant % 2


def _build_cn_scaffold_v0() -> FrameworkScaffold:
    return FrameworkScaffold(
        five_layer_outline=list(FIVE_LAYER_OUTLINE_ZH),
        pros_cons_dimensions={
            "Economic": [
                "大型商場及甲級寫字樓長遠可節省冷氣電費開支，減低尖峰用電負荷。",
                "中小商廈及舊式樓宇更換或調校中央製冷機組需面對一次性資本開支，可能轉嫁商戶。",
            ],
            "Social": [
                "減少室內過冷對長者及長期病患者的不適，並回應社會對碳中和的期望。",
                "若執法對象錯配至無法控制中央冷氣的個別商戶，將引發業界強烈反彈及執法爭議。",
            ],
            "Cultural": [
                "逐步扭轉「冷氣愈凍愈顯商業檔次」的消費文化，建立公開透明的樓宇能源標籤習慣。",
            ],
            "Environmental": [
                "甲級寫字樓與大型商場僅佔整體商廈幢數 22.1%，卻佔全港商廈空調耗電 47.7%，精準規管邊際減碳效益顯著。",
            ],
        },
        recommendation_toolkit=[
            "過渡期與分階段落實（Grace Period）：先規管大型商場及甲級寫字樓，中小商廈設 24 個月寬限期。",
            "精準規管與防濫用條款（Policy Restriction）：豁免數據中心等具技術散熱需要之專門樓宇，責任鎖定於物業業主及中央系統營運者。",
            "公眾教育與資訊透明（Education & Promotion）：設立強制公開「商廈能源級別」平台及推動綠色租約（Green Lease）。",
            "定期檢討與績效指標（Timely Review）：實施 18 個月後向立法會匯報耗電減幅與投訴宗數。",
        ],
        public_consensus_note="香港社會普遍認同「香港氣候行動藍圖 2050」的減碳大方向，但對以硬性刑事或撤銷商業登記作懲處普遍存疑，傾向「精準分級、先大後小、輔以資助與資訊公開」的務實路線。",
        useful_connectors=[
            "綜觀各項數據口徑",
            "然而，若僅憑單一比例推論",
            "誠然，支持強制一刀切規管者或指出",
            "為平衡減碳效益與法定相稱原則",
            "具體而言，當局可從以下兩項互不重疊的配套著手",
        ],
    )


def _build_en_scaffold_v0() -> FrameworkScaffold:
    return FrameworkScaffold(
        five_layer_outline=list(FIVE_LAYER_OUTLINE_EN),
        pros_cons_dimensions={
            "Economic": [
                "Option 1 breaches the Year-1 HK$150m cap by HK$90m, creating an immediate cash-flow shortfall despite identical 3-year totals.",
                "Option 2 stays within Year-1 allocation (HK$130m vs HK$150m) and reaches small owner-operators (46.7% of fleet and peak trips), provided multi-year rollover is authorised.",
            ],
            "Social": [
                "Small owner-operators lack capital for depot IT systems; Option 1 risks subsidising large 3PLs (21.3% of trucks) disproportionately.",
                "Night-time freight shifts require residential noise safeguards near Kwai Tsing and Tsuen Wan corridors.",
            ],
            "Cultural": [
                "Traditional daytime-only warehouse receiving norms cannot shift unless shippers and receivers co-adopt off-peak docking schedules.",
            ],
            "Environmental": [
                "Shifting peak-hour heavy goods vehicles cuts daytime idling emissions and arterial congestion, but rebate farming by empty trucks would increase vehicle-kilometres.",
            ],
        },
        recommendation_toolkit=[
            "Policy Restriction: Cap off-peak rebates at actual tunnel tolls paid and require matched port gate-in or e-manifest records to eliminate empty-truck rebate farming.",
            "Other Replacements: Pair toll rebates with targeted night-shift receiving co-payments for mid-sized warehouses rather than duplicating grant structures.",
            "Grace Period & Pilot: Launch a 12-month corridor pilot with explicit multi-year funding rollover approval from the Financial Services and the Treasury Bureau.",
            "Timely Review: Audit peak-hour trip reduction against a 15% KPI before extending into Year 2.",
        ],
        public_consensus_note="Logistics stakeholders back congestion relief in principle, but small hauliers distrust subsidies designed around large 3PL polls while nearby residents demand strict night-noise mitigation.",
        useful_connectors=[
            "Upon closer scrutiny of the underlying denominator",
            "Crucially, total 3-year parity masks an acute Year-1 cash-flow deficit",
            "While proponents of Option 1 reasonably argue that",
            "To neutralise perverse incentives without exceeding statutory authority",
            "Taken together, a conditioned adoption of Option 2 delivers",
        ],
    )


def _build_cn_scaffold_v1() -> FrameworkScaffold:
    return FrameworkScaffold(
        five_layer_outline=list(FIVE_LAYER_OUTLINE_ZH),
        pros_cons_dimensions={
            "Economic": [
                "電子券單位經常成本低於新建資助院舍，但若忽略照護人手短缺，單純增發面值只會推高服務價格。",
                "重疊輪候人數高達 5,500 人，若以重複加總 34,000 人作預算基準，將嚴重高估淨需求。",
            ],
            "Social": [
                "院舍輪候者中高達 70.0% 屬中重度缺損，居家日間電子券難以替代 24 小時護理及認知障礙症照顧。",
                "新界東及新界西長者人口及輪候基數龐大，地區服務點不足會令電子券出現「有券無服務」現象。",
            ],
            "Cultural": [
                "「居家安老為本」契合多數長者留在熟悉社區的意願，惟獨居及雙老家庭對照顧者喘息支援需求迫切。",
            ],
            "Environmental": [
                "善用現有社區中心及閒置校舍改建日間護理與短暫住宿設施，可減少大規模土地平整與新建工程的碳足跡。",
            ],
        },
        recommendation_toolkit=[
            "公眾諮詢與持份者協作（Public Consultation）：聯同社福界、照顧者組織及地區康健中心核對分區服務缺口。",
            "替代方案與結構性配套（Other Replacements）：維持中重度缺損長者的院舍擴建名額，並以電子券重點分流輕中度輪候者。",
            "精準規管與防濫用條款（Policy Restriction）：設立服務質素獨立審計及按經濟能力分級共同付款機制。",
            "定期檢討與績效指標（Timely Review）：每 12 個月公佈各分區電子券實際兌現率及不重複輪候時間。",
        ],
        public_consensus_note="社會認同居家安老方向，但強烈關注「以券代床」會否犧牲中重度體弱長者及基層照顧者的實質保障，政策必須做到分層精準支援而非零和取捨。",
        useful_connectors=[
            "先就數據口徑釐清",
            "扣除雙重輪候重疊後",
            "不可否認，全面轉向居家電子券的倡議者著眼於",
            "然而，將中重度缺損長者與輕度需要者一概而論",
            "為免「有券無服務」並確保公共財政用得其所",
        ],
    )


def _build_en_scaffold_v1() -> FrameworkScaffold:
    return FrameworkScaffold(
        five_layer_outline=list(FIVE_LAYER_OUTLINE_EN),
        pros_cons_dimensions={
            "Economic": [
                "Option A creates a HK$35m Year-1 cash-flow deficit (HK$95m vs HK$60m annual envelope) for recurring vendor licences.",
                "Option B fits Year 1 with a HK$5m buffer (HK$55m vs HK$60m), balancing Year 2's HK$5m overage if rollover is permitted.",
            ],
            "Social": [
                "A 12% false-positive rate on ESL student essays risks wrongful academic penalties and disproportionate harm to students from non-English-speaking households.",
                "Teacher workload must be managed through curriculum-embedded assessment templates rather than bureaucratic audit checklists.",
            ],
            "Cultural": [
                "Building ethical AI literacy and oral-defence habits fosters genuine academic integrity better than adversarial surveillance.",
            ],
            "Environmental": [
                "Avoiding continuous cloud-wide scanning of millions of student drafts lowers institutional data-centre compute overhead.",
            ],
        },
        recommendation_toolkit=[
            "Policy Restriction & Privacy Compliance: Prohibit offshore uploads of identifiable student scripts without PDPO-compliant local hosting and parental notice.",
            "Statutory Respect: Channel disciplinary reviews through Incorporated Management Committees (IMCs) rather than centralised Bureau sanctions.",
            "Education & Promotion: Fund school-based AI pedagogy workshops and verified process-portfolio rubrics under Option B.",
            "Timely Review: Conduct a random stratified baseline survey across all 440 schools within 12 months to replace self-selected pilot data.",
        ],
        public_consensus_note="Parents, principals, and teachers want academic integrity protected, yet oppose error-prone automated policing that undermines student privacy and school-based governance.",
        useful_connectors=[
            "A rigorous reading of File B exposes a critical selection bias",
            "Beyond sample distortion, Option A fails the Year-1 fiscal constraint",
            "Proponents of Option A legitimately highlight",
            "Respecting both PDPO safeguards and IMC statutory autonomy",
            "Consequently, Option B—reinforced by a stratified baseline audit—offers",
        ],
    )


def _build_paper_variant_0(difficulty_mode: str, as_of_date: str) -> dict[str, Any]:
    cn_table_real = StructuredTable(
        table_id="cn_v0_real_targets",
        title="香港特區政府商廈節能及減碳政策框架摘要（真實公開政策方向）",
        is_fictional=False,
        unit_note="資料來源：環境及生態局《香港氣候行動藍圖2050》及機電工程署《建築物能源效益條例》（第610章）公開資料。",
        columns=["政策文件／法例", "現行核心目標或機制", "適用對象與性質"],
        rows=[
            ["《香港氣候行動藍圖2050》", "目標 2050 年前實現碳中和；商業樓宇用電量較 2015 年減少 30% 至 40%", "全港商業樓宇（長遠政策目標）"],
            ["《建築物能源效益條例》（第610章）", "規管新建及大型裝修商業樓宇屋宇裝備之能源效益標準及定期能源審核", "樓宇業主及中央屋宇裝備負責人（法定規管）"],
            ["《節能約章》夏季室內溫度倡議", "鼓勵商廈及商場於夏季維持平均室內溫度於攝氏 24 至 26 度", "參與物業管理公司及商戶（自願性質）"],
        ],
    )

    cn_table_survey = StructuredTable(
        table_id="cn_v0_cooling_survey",
        title="全港六類商業樓宇夏季室內冷氣溫度抽查與耗電概況（虛構練習數據）",
        is_fictional=True,
        unit_note="註：以下數字均屬虛構練習數據；「低於22°C折算幢數」按抽查比例折算全港同類樓宇幢數。",
        columns=[
            "樓宇類別",
            "全港幢數（幢）",
            "年空調耗電量（百萬度）",
            "夏季抽查低於22°C比例（%）",
            "低於22°C折算幢數（幢）",
        ],
        rows=[
            ["甲級寫字樓", 240, 1480, "40.0%", 96],
            ["大型購物商場", 180, 1620, "60.0%", 108],
            ["乙級及丙級商廈", 680, 940, "20.0%", 136],
            ["酒店及服務式住宅", 200, 760, "35.0%", 70],
            ["綜合商業基座（商住大廈）", 500, 620, "25.0%", 125],
            ["數據中心及專門商廈", 100, 1080, "85.0%", 85],
            ["全港合計", 1900, 6500, "32.6%", 620],
        ],
        sum_check_columns=[1, 2, 4],
        total_row_index=6,
        ratio_checks=[
            {"numerator_col": 4, "denominator_col": 1, "target_col": 3, "scale": 100}
        ],
    )

    cn_table_budget = StructuredTable(
        table_id="cn_v0_budget_plan",
        title="建議規管及配套計劃三年財政開支估算（虛構練習數據）",
        is_fictional=True,
        unit_note="單位：港幣百萬元（虛構練習數據）。",
        columns=[
            "項目",
            "首年一次性開支（百萬港元）",
            "三年經常開支合計（百萬港元）",
            "三年總開支（百萬港元）",
            "佔三年總開支比例（%）",
        ],
        rows=[
            ["巡查人員及監測儀器", 42, 108, 150, "30.0%"],
            ["中小商廈製冷機組改善資助", 180, 45, 225, "45.0%"],
            ["能源數據公開平台與審計系統", 38, 37, 75, "15.0%"],
            ["公眾教育及業界過渡培訓", 20, 30, 50, "10.0%"],
            ["合計", 280, 220, 500, "100.0%"],
        ],
        sum_check_columns=[1, 2, 3],
        total_row_index=4,
    )

    cn_question = ChinesePolicyQuestion(
        question_number=1,
        title="就香港大型商業樓宇強制訂立夏季室內最低冷氣溫度及公開能源表現之政策建議",
        tension_archetype="regulation_freedom",
        as_of_date=as_of_date,
        real_policy_background=(
            "香港建築物耗電佔全港總用電量約九成，當中商業樓宇空調系統乃主要電力負荷來源。特區政府於《香港氣候行動藍圖2050》"
            "提出 2050 年前達致碳中和，並以 2050 年商業樓宇用電量較 2015 年減少 30% 至 40% 為目標。現行《建築物能源效益條例》（第610章）"
            "規管屋宇裝備設計標準及能源審核，惟夏季室內溫度（24 至 26°C）仍屬《節能約章》自願參與性質。近日有環保團體及立法會議員"
            "促請政府立法強制商業樓宇夏季冷氣溫度不得低於攝氏 24 度，社會就規管相稱性、營商自由及技術可行性引發廣泛討論。"
        ),
        real_facts_table=cn_table_real,
        real_sources=[
            SourceAttribution(
                title="《香港氣候行動藍圖2050》— 節能綠建策略",
                publisher="香港特別行政區政府環境及生態局",
                url="https://www.climateready.gov.hk",
                published_date=as_of_date,
            ),
            SourceAttribution(
                title="《建築物能源效益條例》（第610章）及《節能約章》概覽",
                publisher="機電工程署（EMSD）",
                url="https://www.info.gov.hk/gia/rss/general_zh.xml",
                published_date=as_of_date,
            ),
        ],
        fictional_disclaimer="以下附表所載之分級商廈抽樣巡查、耗電分布及三年預算數據均為虛構，只供題目練習用途，並非香港特區政府官方統計。",
        fictional_tables=[cn_table_survey, cn_table_budget],
        scope_notes=(
            "口徑提示：(1)「數據中心及專門商廈」因伺服器散熱及醫療實驗設備需要，全年須維持較低室內溫度，分析全港一般商廈過冷比例及耗電佔比時須審慎區分口徑；"
            "(2) 本題所稱「大型商場及甲級寫字樓」多採用中央冷水機組，商場內個別零售租戶往往無權獨立調高中央供冷溫度；"
            "(3) 現行第 610 章並無賦權機電工程署署長直接撤銷企業商業登記，涉及懲處與執法權限的建議須區分現行法定職權與修例程序。"
        ),
        role="環境及生態局政務主任",
        proposal_summary=(
            "有政策倡議組織向局長提交建議書，要求立即立法規定全港所有商業樓宇於每年 5 月至 10 月室內溫度不得低於攝氏 24 度；"
            "同時建議授權機電工程署巡查人員向違規商場內個別零售商戶即場發出港幣五萬元定額罰款通知書，並對一年內累犯三次者直接撤銷其商業登記。"
        ),
        sub_tasks=[
            "(a) 根據附表數據及口徑提示，評估倡議組織引用「高達六成商場及八成半專門商廈過冷，反映全港絕大多數商廈浪費能源」之論斷是否準確，並指出規管優先次序應如何界定。",
            "(b) 權衡強制訂立夏季室內最低冷氣溫度的經濟、社會、環境利弊及法定執行可行性，明確提出你向局長建議採取的立場（支持有條件立法、分階段規管或反對硬性一刀切立法），並回應最強反方理據。",
            "(c) 除了直接訂立最低室內溫度罰則外，提出兩項性質互不重疊的結構性配套措施（須列明負責機構、實施條件、資源安排及檢討指標），以提升商廈長遠節能成效。",
        ],
        planted_traps=[
            PlantedTrap(
                trap_id="cn_v0_trap_denominator",
                trap_type="denominator_mix",
                title="混淆高比例子類別與全港整體口徑，並未剔除數據中心剛性散熱需求",
                embedded_location="附表一（全港六類商業樓宇抽查表）及口徑提示(1)",
                common_mistake="直接附和「多數商廈過冷」，忽略全港總體低於22°C比例僅為 32.6%（620/1,900），剔除數據中心後更降至 29.7%（535/1,800）；同時忽略甲級寫字樓與大型商場僅佔 22.1% 幢數卻佔全港空調耗電 47.7%（非數據中心耗電 57.2%）。",
                expected_insight="拆解全港與非數據中心兩個分母口徑，論證政策不應「一刀切」涵蓋全部 1,900 幢樓宇，而應豁免具技術需要的數據中心，集中規管僅佔 22.1% 幢數卻耗用近半空調電力的甲級商廈與大型商場。",
            ),
            PlantedTrap(
                trap_id="cn_v0_trap_statutory",
                trap_type="statutory_power",
                title="錯配法定責任主體並越權建議由機電署撤銷商業登記",
                embedded_location="建議書內容及口徑提示(2)-(3)",
                common_mistake="未經審視即贊同向商場內個別零售商戶即場罰款五萬元及由機電署撤銷商業登記。",
                expected_insight="指出中央冷水系統控制權在樓宇業主／物管公司而非零售租戶，懲處租戶有違比例原則及歸責邏輯；另撤銷商業登記屬稅務局／《商業登記條例》範疇且遠超相稱罰則，任何新罰則亦須經立法會修訂第610章主體法例。",
            ),
            PlantedTrap(
                trap_id="cn_v0_trap_distinct",
                trap_type="non_distinct_measures",
                title="（c）部分要求「兩項互不重疊的結構性配套措施」",
                embedded_location="分題(c)",
                common_mistake="同時提出「投放電視宣傳片」與「舉辦商場節能標語比賽」，兩者同屬公眾教育宣傳工具，缺乏結構互補性。",
                expected_insight="提出兩項機制截然不同的措施，例如：(1) 資訊透明與市場機制（強制大型商廈公開年度能源級別及推動綠色租約分攤節電回報）；(2) 財政誘因與技術支援（動用附表二 2.25 億元資助額為中小商廈安裝智能分區溫控與高效冷水機組）。",
            ),
        ],
        math_assertions=[
            MathAssertion(
                assertion_id="cn_v0_m1",
                description="剔除數據中心後一般商廈低於22°C比例（535 / 1800 * 100）",
                expression="(620 - 85) / (1900 - 100) * 100",
                expected=29.72,
                tolerance=0.25,
            ),
            MathAssertion(
                assertion_id="cn_v0_m2",
                description="甲級寫字樓及大型商場佔全港商廈幢數比例（(240+180)/1900*100）",
                expression="(240 + 180) / 1900 * 100",
                expected=22.11,
                tolerance=0.25,
            ),
            MathAssertion(
                assertion_id="cn_v0_m3",
                description="甲級寫字樓及大型商場佔全港商廈空調耗電比例（(1480+1620)/6500*100）",
                expression="(1480 + 1620) / 6500 * 100",
                expected=47.69,
                tolerance=0.25,
            ),
            MathAssertion(
                assertion_id="cn_v0_m4",
                description="甲級寫字樓及大型商場佔非數據中心商廈空調耗電比例（3100 / 5420 * 100）",
                expression="(1480 + 1620) / (6500 - 1080) * 100",
                expected=57.20,
                tolerance=0.25,
            ),
            MathAssertion(
                assertion_id="cn_v0_m5",
                description="建議計劃首年一次性開支佔三年總開支比例（280 / 500 * 100）",
                expression="280 / 500 * 100",
                expected=56.0,
                tolerance=0.25,
            ),
        ],
        framework_scaffold=_build_cn_scaffold_v0() if difficulty_mode == "foundation" else None,
    )

    en_table_fleet = StructuredTable(
        table_id="en_v0_fleet_survey",
        title="Harbourport Freight Fleet & Daily Corridor Trips by Operator Tier (Fictional Practice Data)",
        is_fictional=True,
        unit_note="Source: Fictional Transport & Logistics Policy Bureau corridor audit for practice use only.",
        columns=[
            "Operator Tier",
            "Registered Trucks",
            "Peak-Hour Trips / Day",
            "Off-Peak Trips / Day",
            "Total Daily Trips",
            "Peak Share (%)",
        ],
        rows=[
            ["Large 3PL Fleets (>=50 trucks)", 3200, 4800, 3200, 8000, "60.0%"],
            ["Mid-Sized Hauliers (10-49 trucks)", 4800, 7200, 2400, 9600, "75.0%"],
            ["Owner-Operators (1-9 trucks)", 7000, 10500, 1500, 12000, "87.5%"],
            ["Total", 15000, 22500, 7100, 29600, "76.0%"],
        ],
        sum_check_columns=[1, 2, 3, 4],
        total_row_index=3,
        ratio_checks=[
            {"numerator_col": 2, "denominator_col": 4, "target_col": 5, "scale": 100}
        ],
    )

    en_table_cashflow = StructuredTable(
        table_id="en_v0_cashflow",
        title="Three-Year Public Expenditure Phasing: Option 1 vs Option 2 (HK$ million, Fictional)",
        is_fictional=True,
        unit_note="Note: Treasury grants an annual recurrent ceiling of HK$150m/year (HK$450m total over 3 years). Unspent Year-1 balance requires explicit Treasury rollover approval to carry forward.",
        columns=[
            "Fiscal Year",
            "Annual Budget Allocation (HK$m)",
            "Option 1 Cash Outflow (HK$m)",
            "Option 2 Cash Outflow (HK$m)",
        ],
        rows=[
            ["Year 1", 150, 240, 130],
            ["Year 2", 150, 130, 160],
            ["Year 3", 150, 80, 160],
            ["3-Year Total", 450, 450, 450],
        ],
        sum_check_columns=[1, 2, 3],
        total_row_index=3,
    )

    en_question = EnglishCaseQuestion(
        question_number=2,
        title="Evaluating Smart Off-Peak Freight Logistics Reforms for Harbourport City",
        tension_archetype="economy_industry",
        as_of_date=as_of_date,
        city_or_bureau_context=(
            "You are an Administrative Officer in the Transport and Logistics Policy Bureau of Harbourport City, "
            "an international maritime and re-export gateway whose port-to-warehouse freight corridors mirror Hong Kong's "
            "Kwai Tsing container terminal arteries."
        ),
        scenario=(
            "Severe daytime congestion along port access tunnels has raised cargo turnaround times by 19% over three years, "
            "eroding regional transshipment competitiveness. The Financial Secretary has earmarked a 3-year funding ceiling of "
            "HK$450 million (disbursed at HK$150 million per fiscal year) to shift heavy goods vehicles from daytime peak periods "
            "(07:30–19:30) to off-peak night windows. Two competing policy options have been submitted to the Bureau for decision."
        ),
        task=(
            "Write a concise policy submission to the Secretary for Transport and Logistics (recommended 700–1,000 words) that: "
            "(1) critically evaluates the reliability of the evidence in Files A–D, flagging any statistical, sampling, or cash-flow pitfalls; "
            "(2) weighs the merits, risks, and distributional trade-offs of Option 1 versus Option 2 and recommends a clear course of action; and "
            "(3) proposes concrete operational safeguards, statutory/fiscal conditions, and review benchmarks to prevent misuse and ensure smooth rollout."
        ),
        data_files=[
            EnglishDataFile(
                file_label="File A",
                title="Strategic Context — Modern Logistics & Smart Port Competitiveness (Real Policy Anchor)",
                is_fictional=False,
                content_paragraphs=[
                    "Consistent with Hong Kong's Action Plan on Modern Logistics Development, strengthening smart port connectivity, digital cargo data sharing, and high-value supply-chain efficiency is essential to retain international maritime competitiveness.",
                    "Public funding initiatives must uphold strict fiscal discipline under annual Appropriation Ordinance ceilings while maintaining a level playing field between multinational third-party logistics (3PL) operators and local small-to-medium hauliers.",
                ],
                tables=[],
            ),
            EnglishDataFile(
                file_label="File B",
                title="Freight Corridor Traffic Audit & Chamber Poll Summary (Fictional Practice Data)",
                is_fictional=True,
                content_paragraphs=[
                    "A Bureau-commissioned corridor traffic count across all 15,000 registered heavy goods trucks recorded 29,600 daily freight trips, of which 22,500 occur during daytime peak windows.",
                    "Separately, the Harbourport Logistics & Shippers Chamber submitted results of a voluntary online member poll (n = 420 respondents; 78% from Large 3PL Fleets operating >=50 trucks) showing 82% support for Option 1 (Capital Smart-Scheduling Grant). Chamber leaders cited this poll as proof of overwhelming industry consensus.",
                ],
                tables=[en_table_fleet],
            ),
            EnglishDataFile(
                file_label="File C",
                title="Option 1 vs Option 2 Design & 3-Year Cash-Flow Schedule (Fictional Practice Data)",
                is_fictional=True,
                content_paragraphs=[
                    "Option 1 (Capital Smart-Scheduling Grant): Provides a 60% matching capital grant (up to HK$12m per operator) for automated warehouse docking and AI route-dispatch software. Vendors require upfront licensing and hardware payments in Year 1, front-loading HK$240m of the HK$450m total budget into Year 1.",
                    "Option 2 (Off-Peak Freight Toll Rebate & Night-Gate Co-Payment): Pays an automatic HK$80 per-trip electronic rebate for any registered heavy truck crossing port-corridor tunnels between 22:00 and 06:00 (where the statutory off-peak tunnel toll is currently HK$50), plus a modest co-payment for warehouses extending night receiving hours.",
                ],
                tables=[en_table_cashflow],
            ),
            EnglishDataFile(
                file_label="File D",
                title="Stakeholder Submissions & Operational Constraints (Fictional Practice Data)",
                is_fictional=True,
                content_paragraphs=[
                    "Owner-Operators Association: Small operators (1–9 trucks) lack owned warehouses and cannot qualify for Option 1's 60% matching capital grant. However, they warn that even with a toll rebate, drivers cannot shift trips to night hours unless consignees and multi-storey industrial buildings keep loading bays open past 20:00.",
                    "Audit Commission & District Councils Note: Auditors flagged that paying a flat HK$80 rebate against a HK$50 tunnel toll creates a HK$30 positive arbitrage per empty crossing, inviting 'rebate farming' loops if not tied to verified cargo movement. Residents near Kwai Tsing access viaducts also demand strict night-time noise barriers and heavy-vehicle speed enforcement.",
                ],
                tables=[],
            ),
        ],
        real_sources=[
            SourceAttribution(
                title="Action Plan on Modern Logistics Development",
                publisher="Transport and Logistics Bureau, HKSAR Government",
                url="https://www.info.gov.hk/gia/rss/general_en.xml",
                published_date=as_of_date,
            ),
            SourceAttribution(
                title="RTHK Hong Kong Local & Finance Policy Reporting",
                publisher="RTHK",
                url="https://rthk.hk/rthk/news/rss/e_expressnews_efinance.xml",
                published_date=as_of_date,
            ),
        ],
        planted_traps=[
            PlantedTrap(
                trap_id="en_v0_trap_sample",
                trap_type="non_representative_sample",
                title="Chamber poll (78% Large 3PLs) misrepresents an industry dominated by Owner-Operators",
                embedded_location="File B (Chamber Poll & Fleet Table)",
                common_mistake="Accepting the Chamber poll's 82% approval as genuine industry-wide consensus for Option 1.",
                expected_insight="Large 3PLs represent only 21.3% of registered trucks (3,200/15,000) and 21.3% of peak trips (4,800/22,500), whereas Owner-Operators represent 46.7% of trucks (7,000/15,000) and 46.7% of peak trips (10,500/22,500) with an 87.5% peak share.",
            ),
            PlantedTrap(
                trap_id="en_v0_trap_cashflow",
                trap_type="cashflow_timing",
                title="Equal 3-year total (HK$450m) masks Option 1's HK$90m Year-1 cash-flow deficit and Option 2's rollover requirement",
                embedded_location="File C (3-Year Cash-Flow Schedule)",
                common_mistake="Stating that both options are equally within the HK$450m budget cap.",
                expected_insight="Option 1 breaches Year 1's HK$150m cap by HK$90m (150 - 240 = -90), requiring supplementary appropriation or staged vendor milestones. Option 2 fits Year 1 with a HK$20m surplus, which exactly offsets HK$10m shortfalls in Years 2 and 3 ONLY if Treasury grants multi-year rollover authority.",
            ),
            PlantedTrap(
                trap_id="en_v0_trap_incentive",
                trap_type="incentive_distortion",
                title="HK$80 rebate vs HK$50 off-peak toll creates a HK$30/trip empty-truck arbitrage",
                embedded_location="File C & File D (Audit Note)",
                common_mistake="Endorsing Option 2's HK$80 flat rebate without capping the payout or verifying loaded cargo.",
                expected_insight="Cap the rebate at or below actual toll paid (<=HK$50) or require digital linkage to port gate-in/cargo manifest records, while channelling the saved HK$30/trip margin into night-shift warehouse receiving co-payments so receivers open loading bays.",
            ),
        ],
        math_assertions=[
            MathAssertion(
                assertion_id="en_v0_m1",
                description="Owner-operators share of total registered fleet (7000 / 15000 * 100)",
                expression="7000 / 15000 * 100",
                expected=46.67,
                tolerance=0.25,
            ),
            MathAssertion(
                assertion_id="en_v0_m2",
                description="Owner-operators share of peak-hour trips (10500 / 22500 * 100)",
                expression="10500 / 22500 * 100",
                expected=46.67,
                tolerance=0.25,
            ),
            MathAssertion(
                assertion_id="en_v0_m3",
                description="Large 3PLs share of total registered fleet (3200 / 15000 * 100)",
                expression="3200 / 15000 * 100",
                expected=21.33,
                tolerance=0.25,
            ),
            MathAssertion(
                assertion_id="en_v0_m4",
                description="Option 1 Year-1 cash-flow deficit in HK$m (150 - 240)",
                expression="150 - 240",
                expected=-90.0,
                tolerance=0.01,
            ),
            MathAssertion(
                assertion_id="en_v0_m5",
                description="Option 2 cumulative 3-year cash balance with rollover ((150-130)+(150-160)+(150-160))",
                expression="(150 - 130) + (150 - 160) + (150 - 160)",
                expected=0.0,
                tolerance=0.01,
            ),
        ],
        framework_scaffold=_build_en_scaffold_v0() if difficulty_mode == "foundation" else None,
    )

    payload = JREPaperPayload(
        pack_id="hk-jre",
        difficulty_mode="foundation" if difficulty_mode == "foundation" else "realistic",
        duration_minutes=180,
        chinese_question=cn_question,
        english_question=en_question,
    )
    return payload.model_dump()


def _build_paper_variant_1(difficulty_mode: str, as_of_date: str) -> dict[str, Any]:
    cn_table_real = StructuredTable(
        table_id="cn_v1_real_policy",
        title="香港現行安老服務「居家安老為本、院舍照顧為後援」政策架構（真實公開背景）",
        is_fictional=False,
        unit_note="資料來源：勞工及福利局與社會福利署公開政策資料。",
        columns=["現行計劃", "政策定位", "主要支援形式"],
        rows=[
            ["長者社區照顧服務券（CCSV）", "居家安老、錢跟人走", "合資格體弱長者按共同付款級別選購日間護理、上門復康及送飯服務"],
            ["長者院舍照顧服務券（RCSV）", "分流資助院舍輪候需求", "為中央輪候冊合資格長者提供認可私營／自負盈虧安老院宿位資助"],
            ["津助及合約安老院舍宿位", "長期高強度院舍照顧後援", "為中度至嚴重缺損、缺乏家庭支援之長者提供全日護理及住宿照顧"],
        ],
    )

    cn_table_waitlist = StructuredTable(
        table_id="cn_v1_waitlist",
        title="全港五大分區資助安老服務輪候與缺損程度分布（虛構練習數據）",
        is_fictional=True,
        unit_note="註：以下分區人數均為虛構練習數據；「同時輪候兩項人數」已分別計入資助院舍及社區照顧券輪候欄目內。",
        columns=[
            "分區",
            "65歲以上長者人口（千人）",
            "資助院舍輪候人數",
            "社區照顧券輪候人數",
            "同時輪候兩項人數（重疊）",
            "院舍輪候中屬中重度缺損比例（%）",
            "中重度缺損院舍輪候人數",
        ],
        rows=[
            ["香港島", 280, 3200, 1800, 800, "75.0%", 2400],
            ["九龍東", 360, 5000, 2600, 1250, "70.0%", 3500],
            ["九龍西", 310, 4000, 2100, 950, "75.0%", 3000],
            ["新界東", 420, 4800, 3000, 1400, "65.0%", 3120],
            ["新界西", 430, 5000, 2500, 1100, "67.6%", 3380],
            ["全港合計", 1800, 22000, 12000, 5500, "70.0%", 15400],
        ],
        sum_check_columns=[1, 2, 3, 4, 6],
        total_row_index=5,
        ratio_checks=[
            {"numerator_col": 6, "denominator_col": 2, "target_col": 5, "scale": 100}
        ],
    )

    cn_question = ChinesePolicyQuestion(
        question_number=1,
        title="以「長者居家照護電子券」替代部分資助安老院舍擴建資源之政策評估",
        tension_archetype="welfare_distribution",
        as_of_date=as_of_date,
        real_policy_background=(
            "香港人口高齡化持續加速，特區政府一直奉行「居家安老為本，院舍照顧為後援」方針，先後恆常化長者社區照顧服務券（CCSV）"
            "及擴展長者院舍照顧服務券（RCSV），務求在公共財政可持續前提下縮短安老服務輪候時間。面對土地資源緊絀及新建津助院舍"
            "建築期長、單位經常開支高昂的挑戰，近期有智庫建議把原定用於興建 2,000 個津助安老院舍宿位的港幣 12 億元撥款，"
            "全數改撥作增發 10,000 張「長者居家照護電子券」，社會對此「以券代床」方案意見紛紜。"
        ),
        real_facts_table=cn_table_real,
        real_sources=[
            SourceAttribution(
                title="長者社區照顧服務券及院舍照顧服務券政策簡介",
                publisher="香港特別行政區政府社會福利署",
                url="https://www.news.gov.hk/tc/common/html/topstories.rss.xml",
                published_date=as_of_date,
            ),
            SourceAttribution(
                title="安老服務規劃與財政可持續性公眾討論",
                publisher="香港電台本地新聞",
                url="https://rthk.hk/rthk/news/rss/c_expressnews_clocal.xml",
                published_date=as_of_date,
            ),
        ],
        fictional_disclaimer="以下分區長者輪候人數、重疊輪候及缺損比例數據均為虛構，只供題目練習用途，並非社會福利署官方統計。",
        fictional_tables=[cn_table_waitlist],
        scope_notes=(
            "口徑提示：(1)「資助院舍輪候人數」與「社區照顧券輪候人數」並非互斥集合，須扣除「同時輪候兩項人數（重疊）」方可得出全港不重複輪候長者總數；"
            "(2) 社區居家電子券主要提供日間上門護理、復康及暫託服務，對需要 24 小時貼身護理或嚴重認知障礙症之獨居長者，未必具備完全替代性；"
            "(3) 本港新界東與新界西合佔全港近半長者人口，惟該兩區認可上門護理人手空缺率較港島及九龍為高。"
        ),
        role="勞工及福利局政務主任",
        proposal_summary=(
            "某公共政策智庫主張：「全港安老輪候冊合計多達 34,000 名長者，若把 12 億元院舍擴建撥款全數轉為 10,000 張居家照護電子券，"
            "即可即時惠及五倍長者，大幅化解輪候困局。」局方須評估是否採納該「全數改撥」建議，抑或採取分層資源配置方案。"
        ),
        sub_tasks=[
            "(a) 根據附表數據及口徑提示，指出該智庫引述「34,000 名長者輪候」及「惠及五倍長者即可化解院舍困局」兩項推論的數據盲點。",
            "(b) 從福利分配公平性、中重度體弱長者保障、地區人手供應及公共財政效率等維度，提出你向局長建議的資源配置立場，並正面回應最強反方理據。",
            "(c) 提出兩項性質互不重疊的結構性配套措施（避免流於單純提高電子券面值），列明執行部門、防濫用或質素監管機制及成效檢討指標。",
        ],
        planted_traps=[
            PlantedTrap(
                trap_id="cn_v1_trap_overlap",
                trap_type="overlap_double_count",
                title="重複計算同時輪候院舍與社區券之 5,500 名重疊長者",
                embedded_location="附表（分區輪候表）及智庫引述 34,000 人",
                common_mistake="直接把 22,000 與 12,000 相加得出 34,000 名獨立輪候長者。",
                expected_insight="扣除 5,500 名雙重輪候長者後，全港不重複輪候長者實為 28,500 人（22,000 + 12,000 - 5,500）；而重疊人數已佔社區照顧券輪候者 45.8%（5,500/12,000），顯示不少長者僅將社區券視作輪候院舍前的過渡安排。",
            ),
            PlantedTrap(
                trap_id="cn_v1_trap_denominator",
                trap_type="denominator_mix",
                title="以名額倍數（10,000 vs 2,000）掩蓋 70.0% 院舍輪候者屬中重度缺損的不可替代性",
                embedded_location="附表（中重度缺損比例欄）及口徑提示(2)",
                common_mistake="純粹按受惠人頭倍數贊同全數放棄院舍宿位擴建。",
                expected_insight="資助院舍輪候冊中有 15,400 人（70.0%）屬中重度缺損，需要全天候院舍護理，居家電子券無法安全替代；若全數抽調建院資金，反令最脆弱群體輪候期惡化。",
            ),
            PlantedTrap(
                trap_id="cn_v1_trap_distinct",
                trap_type="non_distinct_measures",
                title="（c）部分要求兩項互不重疊的結構性配套，排除純粹加碼面值",
                embedded_location="分題(c)",
                common_mistake="提出「把電子券面值由每月 8,000 元加至 10,000 元」加「向合資格長者額外派發 2,000 元津貼」，兩者同屬現金／面值加碼，反而加劇新界區人手緊絀下的通脹。",
                expected_insight="提出機制互補的結構措施，例如：(1) 供應端人手擴容（針對新界東／西提供護理員及職業治療助理培訓與留任津貼，結合樂齡科技器材租借）；(2) 獨立質素審計與分級共付（建立公開服務滿意度及兌現率儀表板，並為獨居中重度長者保留優先宿位通道）。",
            ),
        ],
        math_assertions=[
            MathAssertion(
                assertion_id="cn_v1_m1",
                description="扣除雙重輪候重疊後之全港不重複輪候長者人數（22000 + 12000 - 5500）",
                expression="22000 + 12000 - 5500",
                expected=28500.0,
                tolerance=0.01,
            ),
            MathAssertion(
                assertion_id="cn_v1_m2",
                description="資助院舍輪候者中屬中重度缺損比例（15400 / 22000 * 100）",
                expression="15400 / 22000 * 100",
                expected=70.0,
                tolerance=0.25,
            ),
            MathAssertion(
                assertion_id="cn_v1_m3",
                description="雙重輪候者佔社區照顧券輪候人數比例（5500 / 12000 * 100）",
                expression="5500 / 12000 * 100",
                expected=45.83,
                tolerance=0.25,
            ),
            MathAssertion(
                assertion_id="cn_v1_m4",
                description="新界東與新界西合佔全港65歲以上長者人口比例（(420 + 430) / 1800 * 100）",
                expression="(420 + 430) / 1800 * 100",
                expected=47.22,
                tolerance=0.25,
            ),
        ],
        framework_scaffold=_build_cn_scaffold_v1() if difficulty_mode == "foundation" else None,
    )

    en_table_audit = StructuredTable(
        table_id="en_v1_pilot_audit",
        title="Voluntary AI Assessment-Integrity Pilot Findings by School Type (Fictional Practice Data)",
        is_fictional=True,
        unit_note="Source: Fictional Education & Digital Policy Bureau pilot audit. Only schools opting into the voluntary pilot were audited.",
        columns=[
            "School Type",
            "Total Public Schools",
            "Voluntary Pilot Schools",
            "Pilot Schools Reporting AI Incidents",
            "Incident Share Among Pilot Schools (%)",
        ],
        rows=[
            ["Government Schools", 30, 20, 12, "60.0%"],
            ["Aided Schools (Urban)", 180, 50, 22, "44.0%"],
            ["Aided Schools (New Towns)", 170, 30, 18, "60.0%"],
            ["Direct Subsidy (DSS) Schools", 60, 20, 8, "40.0%"],
            ["Total", 440, 120, 60, "50.0%"],
        ],
        sum_check_columns=[1, 2, 3],
        total_row_index=4,
        ratio_checks=[
            {"numerator_col": 3, "denominator_col": 2, "target_col": 4, "scale": 100}
        ],
    )

    en_table_budget = StructuredTable(
        table_id="en_v1_budget_phasing",
        title="3-Year Budget Phasing: Option A vs Option B (HK$ million, Fictional)",
        is_fictional=True,
        unit_note="Treasury funding envelope is fixed at HK$60m per fiscal year (HK$180m across 3 years). Year-1 unspent balance may carry forward only with formal rollover approval.",
        columns=[
            "Fiscal Year",
            "Annual Funding Envelope (HK$m)",
            "Option A Outflow (HK$m)",
            "Option B Outflow (HK$m)",
        ],
        rows=[
            ["Year 1", 60, 95, 55],
            ["Year 2", 60, 45, 65],
            ["Year 3", 60, 40, 60],
            ["3-Year Total", 180, 180, 180],
        ],
        sum_check_columns=[1, 2, 3],
        total_row_index=3,
    )

    en_question = EnglishCaseQuestion(
        question_number=2,
        title="Mandatory AI-Literacy & Assessment-Integrity Auditing Across Public Secondary Schools",
        tension_archetype="tech_new_economy",
        as_of_date=as_of_date,
        city_or_bureau_context=(
            "You are a Senior Policy Analyst in the Education and Digital Policy Bureau of Victoria Bay SAR, "
            "responsible for secondary curriculum modernisation and assessment governance across 440 government, "
            "aided, and Direct Subsidy Scheme (DSS) secondary schools."
        ),
        scenario=(
            "Following rapid student adoption of generative AI tools in take-home coursework, press reports citing an "
            "interim voluntary pilot have urged the Bureau to mandate automated AI-detection scanning across all 440 public "
            "secondary schools. The Bureau has a fixed HK$180 million three-year funding envelope (HK$60m per year) and "
            "must choose between Option A (Mandatory Automated AI-Detection Licence & Central Audit Unit) and Option B "
            "(Assessment Redesign, Oral-Defence Portfolios & Teacher AI-Pedagogy Capacity Grant)."
        ),
        task=(
            "Draft an advisory memorandum to the Secretary for Education and Digital Policy (recommended 700–1,000 words) that: "
            "(1) diagnoses the empirical, sampling, and fiscal flaws in the case for mandatory automated detection; "
            "(2) compares Option A and Option B across educational integrity, equity, privacy/statutory governance, and budget feasibility, stating a clear recommendation; and "
            "(3) sets out an actionable implementation roadmap with privacy safeguards, school-governance alignment, and measurable review indicators."
        ),
        data_files=[
            EnglishDataFile(
                file_label="File A",
                title="Policy Background — Digital Education & AI Literacy Direction (Real Policy Anchor)",
                is_fictional=False,
                content_paragraphs=[
                    "Hong Kong's education policy promotes responsible AI literacy, computational thinking, and ethical technology use in schools alongside fair school-based assessment governance.",
                    "Under the Education Ordinance, aided and DSS schools are governed by Incorporated Management Committees (IMCs) or School Management Committees (SMCs), and personal data handling must comply with the Personal Data (Privacy) Ordinance (PDPO).",
                ],
                tables=[],
            ),
            EnglishDataFile(
                file_label="File B",
                title="Voluntary Pilot Findings on Coursework AI Misuse (Fictional Practice Data)",
                is_fictional=True,
                content_paragraphs=[
                    "In the previous academic year, 120 of the 440 public secondary schools opted into a voluntary AI assessment-integrity pilot; principals who joined predominantly cited pre-existing concerns over student misuse in senior-form essays.",
                    "A widely circulated commentary claimed that '50% of Hong Kong secondary schools already experience widespread AI cheating, demanding immediate mandatory detector deployment across all 440 schools.'",
                ],
                tables=[en_table_audit],
            ),
            EnglishDataFile(
                file_label="File C",
                title="Option A vs Option B Technical Performance & 3-Year Budget (Fictional Practice Data)",
                is_fictional=True,
                content_paragraphs=[
                    "Option A (Mandatory Central AI-Detector Licence): Contracts an overseas commercial AI-detection SaaS platform to scan all senior-secondary assignments centrally. Vendor benchmarking revealed a 12% false-positive rate on English-as-a-Second-Language (ESL) student essays. Enterprise integration and multi-year platform onboarding require HK$95m in Year 1.",
                    "Option B (Assessment Redesign & Teacher AI-Pedagogy Grant): Allocates HK$180m over three years to redesign take-home coursework around staged drafting logs, brief oral defence rubrics, and teacher AI-literacy training, plus an opt-in locally hosted plagiarism/version-history toolkit.",
                ],
                tables=[en_table_budget],
            ),
            EnglishDataFile(
                file_label="File D",
                title="Principals' Council, Privacy Office & Teachers' Union Submissions (Fictional Practice Data)",
                is_fictional=True,
                content_paragraphs=[
                    "Privacy & Legal Division: Uploading identifiable minor-student essays to an offshore third-party SaaS detector without explicit parental consent and cross-border data-transfer contracts risks breaching PDPO data protection principles. Moreover, the Bureau lacks statutory authority to impose direct student disciplinary penalties on aided/DSS pupils without IMC/SMC due process.",
                    "Principals' Council & Teachers' Union: Principals welcome clear AI-disclosure rubrics but warn that adjudicating thousands of disputed false-positive flags under Option A would overwhelm teachers and fracture parent-school trust. Under Option B, small schools request ready-made assessment templates to avoid adding marking workload.",
                ],
                tables=[],
            ),
        ],
        real_sources=[
            SourceAttribution(
                title="GovHK Education & Innovation Press Releases",
                publisher="HKSAR Government Information Services",
                url="https://www.info.gov.hk/gia/rss/general_en.xml",
                published_date=as_of_date,
            ),
            SourceAttribution(
                title="SCMP Hong Kong Education & Technology Coverage",
                publisher="South China Morning Post",
                url="https://www.scmp.com/rss/2/feed",
                published_date=as_of_date,
            ),
        ],
        planted_traps=[
            PlantedTrap(
                trap_id="en_v1_trap_sample",
                trap_type="non_representative_sample",
                title="Extrapolating a 50% incident rate from a self-selected 27.3% voluntary pilot to all 440 schools",
                embedded_location="File B (Voluntary Pilot Table)",
                common_mistake="Repeating the claim that 50% of all secondary schools suffer widespread AI cheating.",
                expected_insight="Only 120 of 440 schools (27.3%) joined the voluntary pilot—and they self-selected due to pre-existing concerns. Reported-incident schools equal 13.6% of all 440 public schools (60/440), so a stratified random baseline is needed before mandating territory-wide surveillance.",
            ),
            PlantedTrap(
                trap_id="en_v1_trap_cashflow",
                trap_type="cashflow_timing",
                title="Option A incurs a HK$35m Year-1 cash-flow shortfall against the HK$60m annual ceiling",
                embedded_location="File C (3-Year Budget Phasing Table)",
                common_mistake="Assuming both options are equally affordable because both sum to HK$180m over 3 years.",
                expected_insight="Option A demands HK$95m in Year 1 against a HK$60m cap (a -HK$35m cash-flow breach), whereas Option B spends HK$55m in Year 1 (+HK$5m buffer) which offsets Year 2's HK$65m peak provided Treasury grants formal rollover.",
            ),
            PlantedTrap(
                trap_id="en_v1_trap_statutory",
                trap_type="statutory_power",
                title="Offshore student-essay uploads risk PDPO breaches and central sanctions bypass IMC autonomy",
                embedded_location="File A & File D (Privacy & Legal Note)",
                common_mistake="Recommending mandatory offshore SaaS scanning with centralised Bureau-issued exam deductions.",
                expected_insight="Respect PDPO cross-border data rules (requiring anonymised/local hosting and parental notice) and IMC/SMC statutory disciplinary authority, while noting that a 12% ESL false-positive rate makes automated detector scores legally indefensible as sole proof of misconduct.",
            ),
        ],
        math_assertions=[
            MathAssertion(
                assertion_id="en_v1_m1",
                description="Voluntary pilot share of total public secondary schools (120 / 440 * 100)",
                expression="120 / 440 * 100",
                expected=27.27,
                tolerance=0.25,
            ),
            MathAssertion(
                assertion_id="en_v1_m2",
                description="Pilot schools reporting incidents as % of all 440 schools (60 / 440 * 100)",
                expression="60 / 440 * 100",
                expected=13.64,
                tolerance=0.25,
            ),
            MathAssertion(
                assertion_id="en_v1_m3",
                description="Option A Year-1 cash-flow deficit in HK$m (60 - 95)",
                expression="60 - 95",
                expected=-35.0,
                tolerance=0.01,
            ),
            MathAssertion(
                assertion_id="en_v1_m4",
                description="Option B cumulative 3-year cash balance with rollover ((60-55)+(60-65)+(60-60))",
                expression="(60 - 55) + (60 - 65) + (60 - 60)",
                expected=0.0,
                tolerance=0.01,
            ),
        ],
        framework_scaffold=_build_en_scaffold_v1() if difficulty_mode == "foundation" else None,
    )

    payload = JREPaperPayload(
        pack_id="hk-jre",
        difficulty_mode="foundation" if difficulty_mode == "foundation" else "realistic",
        duration_minutes=180,
        chinese_question=cn_question,
        english_question=en_question,
    )
    return payload.model_dump()


def get_mock_clusters(articles: list[dict[str, Any]], as_of_date: str) -> dict[str, Any]:
    """Return clean-room HK JRE policy clusters.

    When real crawled articles are provided, clusters them directly into policy
    tensions anchored on actual headlines and source IDs so live HK RSS crawls
    immediately populate the Policy Radar even under MockProvider. When empty
    (initial empty-DB bootstrap), returns 4 curated clean-room showcase clusters.
    """
    if articles:
        archetype_rules: list[tuple[str, str, str, list[str], tuple[str, ...]]] = [
            (
                "welfare_distribution",
                "民生與福利資源配置焦點",
                "Welfare, Healthcare & Housing Policy Focus",
                ["勞工及福利局", "醫務衞生局", "房屋局", "基層及長者市民", "社會服務機構"],
                ("醫療", "醫院", "公屋", "房屋", "長者", "福利", "綜援", "津貼", "基層", "housing", "hospital", "health", "elderly", "welfare"),
            ),
            (
                "economy_industry",
                "經濟轉型、公共財政與產業政策焦點",
                "Economic Competitiveness, Budget & Industry Focus",
                ["財政司司長辦公室", "商務及經濟發展局", "本地中小企", "金融及旅遊業界", "納稅人"],
                ("經濟", "財政", "預算", "貿易", "金融", "旅遊", "盛事", "機場", "港口", "股市", "economy", "trade", "finance", "tourism", "budget", "market"),
            ),
            (
                "regulation_freedom",
                "公共規管、執法與營商彈性焦點",
                "Public Regulation, Safety & Market Freedom Focus",
                ["相關政策局及執法部門", "業界商會", "前線從業員", "消費者及市民", "立法會議員"],
                ("規管", "法例", "條例", "罰款", "牌照", "監管", "執法", "安全", "控煙", "交通", "regulation", "law", "bill", "license", "safety", "transport"),
            ),
            (
                "resources_environment",
                "土地資源、基建發展與環境可持續焦點",
                "Land Supply, Infrastructure & Sustainability Focus",
                ["發展局", "環境及生態局", "環保團體", "建造及物業業界", "受影響社區居民"],
                ("環保", "減廢", "碳", "能源", "氣候", "垃圾", "回收", "土地", "北部都會區", "基建", "climate", "energy", "waste", "land", "green", "environment"),
            ),
            (
                "tech_new_economy",
                "創科監管、人工智能與數碼經濟焦點",
                "AI Governance, Digital Economy & Innovation Focus",
                ["創新科技及工業局", "科技企業及初創", "傳統受影響從業員", "私隱專員公署", "數碼服務用戶"],
                ("科技", "創科", "數碼", "人工智能", "網約", "平台", "網絡", "數據", "私隱", "tech", "digital", "cyber", "data", "platform", "innovation"),
            ),
            (
                "social_consensus",
                "教育、文化保育與社會價值共識焦點",
                "Education, Culture & Social Consensus Focus",
                ["教育局", "文化體育及旅遊局", "學界及家長", "青年及社區組織", "公眾人士"],
                ("教育", "學校", "大學", "學生", "青年", "文化", "體育", "社區", "保育", "education", "school", "university", "youth", "culture", "community"),
            ),
        ]

        buckets: dict[str, list[dict[str, Any]]] = {}
        for art in articles:
            blob = f"{art.get('title', '')} {art.get('summary', '')}".lower()
            matched_arch = "regulation_freedom"
            best_hits = 0
            for arch_id, _zh, _en, _st, kws in archetype_rules:
                hits = sum(1 for kw in kws if kw in blob)
                if hits > best_hits:
                    best_hits = hits
                    matched_arch = arch_id
            buckets.setdefault(matched_arch, []).append(art)

        live_clusters: list[dict[str, Any]] = []
        for arch_id, label_zh, label_en, stakeholders, _kws in archetype_rules:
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
                    "stakeholders": stakeholders,
                    "source_article_ids": [
                        int(a["id"]) for a in group[:8] if a.get("id") is not None
                    ],
                    "score": min(96, 76 + len(group) * 2),
                }
            )
        if live_clusters:
            return {"as_of_date": _today_str(as_of_date), "clusters": live_clusters}

    return {
        "as_of_date": _today_str(as_of_date),
        "clusters": [
            {
                "title_zh": "大型商業樓宇強制夏季最低冷氣溫度與能源表現公開規管",
                "title_en": "Mandatory Summer Indoor Cooling Floors & Energy Disclosure for Large Commercial Buildings",
                "tension_archetype": "regulation_freedom",
                "policy_summary": "圍繞《香港氣候行動藍圖2050》商業樓宇減電 30%–40% 目標，權衡強制溫控立法與商業營運彈性、數據中心豁免及第610章法定執法邊界。",
                "stakeholders": ["環境及生態局", "機電工程署", "甲級商廈及商場業主", "中小零售商戶", "環保團體"],
                "source_article_ids": [],
                "score": 92,
            },
            {
                "title_zh": "港口貨運錯峰通行回贈與智慧物流資助方案比較",
                "title_en": "Smart Off-Peak Freight Logistics Reforms & Port Corridor Congestion Relief",
                "tension_archetype": "economy_industry",
                "policy_summary": "評估智慧調度資本資助與非繁忙時段貨車隧道費回贈之三年現金流、小型自僱貨車司機代表性及防範空車套利機制。",
                "stakeholders": ["運輸及物流局", "大型第三方物流企業", "中小型貨運自僱司機", "貨倉營運商", "葵青區居民"],
                "source_article_ids": [],
                "score": 90,
            },
            {
                "title_zh": "以「長者居家照護電子券」替代部分資助安老院舍擴建資源",
                "title_en": "Reallocating Subsidised Elderly Care Home Expansion Funds to Home-Care E-Vouchers",
                "tension_archetype": "welfare_distribution",
                "policy_summary": "檢視院舍與社區照顧券雙重輪候重疊口徑、中重度缺損長者對全日護理的剛性需要，以及新界地區照護人手供應瓶頸。",
                "stakeholders": ["勞工及福利局", "社會福利署", "體弱長者及照顧者", "安老服務機構", "立法會福利事務委員會"],
                "source_article_ids": [],
                "score": 89,
            },
            {
                "title_zh": "公營中學強制人工智能作業偵測審計與評估改革比較",
                "title_en": "Mandatory AI-Detection Auditing vs. Assessment Redesign in Public Secondary Schools",
                "tension_archetype": "tech_new_economy",
                "policy_summary": "分析自願先導計劃抽樣偏差、非母語英語作文高誤判率、跨境數據私隱合規及法團校董會法定紀律權限。",
                "stakeholders": ["教育局", "法團校董會", "中學校長及教師工會", "家長與學生", "個人資料私隱專員公署"],
                "source_article_ids": [],
                "score": 88,
            },
        ],
    }


def get_mock_blueprint(
    cn_topic: dict[str, Any],
    en_topic: dict[str, Any],
    difficulty_mode: str,
    as_of_date: str,
    variant: int = 0,
) -> dict[str, Any]:
    """Build a deterministic mock blueprint selecting Variant 0 or Variant 1."""
    cn_hint = f"{cn_topic.get('title_zh', '')} {cn_topic.get('tension_archetype', '')}"
    resolved_variant = _detect_variant(topic_hint=cn_hint, variant=variant)
    date_str = _today_str(as_of_date)

    if resolved_variant == 1:
        return {
            "difficulty_mode": difficulty_mode,
            "as_of_date": date_str,
            "variant": 1,
            "chinese_blueprint": {
                "title": "以「長者居家照護電子券」替代部分資助安老院舍擴建資源之政策評估",
                "tension_archetype": "welfare_distribution",
                "planned_traps": ["overlap_double_count", "denominator_mix", "non_distinct_measures"],
            },
            "english_blueprint": {
                "title": "Mandatory AI-Literacy & Assessment-Integrity Auditing Across Public Secondary Schools",
                "tension_archetype": "tech_new_economy",
                "planned_traps": ["non_representative_sample", "cashflow_timing", "statutory_power"],
            },
        }

    return {
        "difficulty_mode": difficulty_mode,
        "as_of_date": date_str,
        "variant": 0,
        "chinese_blueprint": {
            "title": "就香港大型商業樓宇強制訂立夏季室內最低冷氣溫度及公開能源表現之政策建議",
            "tension_archetype": "regulation_freedom",
            "planned_traps": ["denominator_mix", "statutory_power", "non_distinct_measures"],
        },
        "english_blueprint": {
            "title": "Evaluating Smart Off-Peak Freight Logistics Reforms for Harbourport City",
            "tension_archetype": "economy_industry",
            "planned_traps": ["non_representative_sample", "cashflow_timing", "incentive_distortion"],
        },
    }


def get_mock_paper(
    difficulty_mode: str = "realistic",
    as_of_date: str | None = None,
    topic_hint: str | None = None,
    variant: int = 0,
) -> dict[str, Any]:
    """Return a clean-room, mathematically airtight HK JRE mock exam payload (variant 0 or 1)."""
    resolved_variant = _detect_variant(topic_hint=topic_hint, variant=variant)
    date_str = _today_str(as_of_date)
    if resolved_variant == 1:
        return _build_paper_variant_1(difficulty_mode=difficulty_mode, as_of_date=date_str)
    return _build_paper_variant_0(difficulty_mode=difficulty_mode, as_of_date=date_str)


def _answer_key_variant_0() -> dict[str, Any]:
    cn_key = QuestionAnswerKey(
        recommended_stance_summary="建議採取「有條件、分級及分階段規管」路線：否決向所有商廈一刀切立法及懲處個別商戶的方案，改為先針對甲級寫字樓及大型商場推展能源披露與中央製冷系統規範，並豁免數據中心等具技術散熱需要之專門樓宇。",
        non_unique_stance_note="本題並無唯一標準立場：考生亦可主張「現階段維持自願約章、以強制公開能源表現配合資助替代溫控立法」，只要準確拆解非數據中心分母口徑、辨識第610章法定責任主體與撤銷商業登記越權問題，並正面回應最強反方，均可取得 A 級成績。",
        model_essay_paragraphs=[
            "商業樓宇空調耗電乃香港實現《香港氣候行動藍圖2050》減碳目標的關鍵環節，惟公共規管必須建基於準確數據口徑、法定權限及相稱原則。綜合附表數據與現行《建築物能源效益條例》（第610章）框架，本人建議局長否決倡議組織全面「一刀切」立法及懲處商場零售商戶的建議，改採「豁免專門樓宇、先規管高耗電大型商廈、明確業主及中央系統責任」的分階段務實方案。",
            "首先，倡議組織憑個別類別的高比例推論「全港絕大多數商廈浪費能源」，明顯混淆統計分母與樓宇用途。附表一顯示，全港 1,900 幢商業樓宇中，夏季低於攝氏 22 度者折算共 620 幢，整體比例僅為 32.6%，遠非過半。更重要的是，100 幢數據中心及專門商廈因伺服器安全及專業設備需要，低於 22 度比例達 85.0%（85 幢），實屬剛性技術負荷而非管理浪費；扣除該類別後，其餘 1,800 幢一般商業樓宇過冷比例僅 29.7%（535 幢）。反觀耗電集中度，甲級寫字樓（240 幢）與大型購物商場（180 幢）合共僅佔全港幢數 22.1%，卻佔總空調耗電 47.7%（3,100 百萬度／6,500 百萬度），佔非數據中心耗電更達 57.2%。因此，執法與減碳資源應精準聚焦於此 420 幢高耗電大型物業，而非耗費公帑全面巡查逾千幢乙丙級商廈及商住基座。",
            "其次，從經濟、社會及法定可行性審視，原建議存在嚴重權限錯配與比例失衡。其一，大型商場普遍採用中央冷水機組，個別零售商戶對室內出風溫度缺乏獨立控制權，若向商戶即場發出五萬元定額罰款，既違反歸責原則，亦打擊疫後復甦中的零售業。其二，現行第 610 章的法定規管主體為樓宇業主及中央屋宇裝備負責人，並未賦權機電工程署撤銷企業商業登記；商業登記屬稅務局職權範疇，以停業級別處分回應空調溫度超標，亦顯然違反行政相稱原則，且任何新增罰則均須經立法會修訂主體法例。其三，即使改為透過修例向大型商廈業主實施分級溫控基準，仍須顧及首年一次性開支高達 2.8 億元（佔三年 5 億元總預算 56.0%）的財政鋪排，避免過急推出令中小商廈陷入合規與資金雙重壓力。",
            "誠然，支持立即全面立法者會提出有力反方意見：自願性質的《節能約章》推行多年，大型商場過冷比例仍高達 60.0%，若缺乏硬性法例與阻嚇罰則，商業物業為迎合「冷氣充足」的商業形象，難以主動調高室溫，最終拖慢 2050 年商業用電減少三至四成的目標。此擔憂切中自願機制執行力不足的痛點。然而，加強約束力不等於採納越權且不具操作性的懲處：當局可將具法律效力的合規指標鎖定於大型商場及甲級商廈之「中央空調系統平均設定溫度及分時段耗電上限」，給予 18 至 24 個月過渡期，並只對屢勸不改之業主或物管法人按修訂後的第 610 章處以累進罰款，既回應減碳迫切性，亦嚴守法治與相稱原則。",
            "在直接溫控以外，本人建議推行兩項性質互不重疊的結構性配套。第一項為「強制能源表現分級公開及綠色租約機制」（市場與資訊工具）：由環境及生態局聯同機電署於 12 個月內建置公開平台（動用附表二 7,500 萬元預算），規定樓面達門檻之商廈每年公開空調耗電強度與能源級別，並聯同地產建設商會訂立標準「綠色租約」範本，讓業主與租戶按協議攤分節電成本與電費節省，解決「業主出資、租戶受惠」的誘因錯配。第二項為「中小商廈智能分區溫控與製冷機組升級資助」（財政與技術工具）：善用附表二預留的 2.25 億元（佔總預算 45.0%），為乙丙級商廈提供配對資助以加裝變頻冷水機與感應分區控溫裝置，同時訂明 18 個月檢討指標（包括目標商廈空調總耗電降幅不少於 8%、非數據中心過冷幢數比例降至 18% 以下），定期向立法會匯報。",
            "總括而言，推動商業樓宇節能須在減碳決心、營商彈性與法治相稱之間取得務實平衡。透過釐清數據口徑、豁免剛性技術設施、鎖定高耗電大型商廈中央系統責任，並配合資訊公開與技術升級資助，特區政府方能以最低社會摩擦換取最大實質減排效益。",
        ],
        alternative_stance_outline=[
            "立場二（反對現階段訂立硬性室內溫度法例，主張以「強制能源審計與公開表現評級＋綠色租約＋升級資助」取代）：",
            "1. 論點核心：室內體感溫度受濕度、人流密度、樓底高度及商戶類別影響，法定單一溫度門檻（如 24°C）巡查取證爭議極高，且 420 幢大型商廈雖耗電佔比高（47.7%），但以「單位面積耗電強度（EUI）」規管比以「即時溫度讀數」規管更科學。",
            "2. 最強反方回應：針對「欠缺溫控罰則會令商場維持 20°C 過冷」之質疑，提出強制於商場出入口張貼公開能源級別及 ESG 報告披露要求，透過上市公司可持續發展評級與公眾監督形成市場約束，並預設 24 個月日落條款，若耗電未達標再啟動溫控修例。",
        ],
        marking_analysis_sections=[
            {
                "heading": "一、數據口徑與分母拆解（得分關鍵）",
                "content": "高分答卷須明確算出全港整體低於22°C為 32.6%（620/1,900），剔除數據中心後為 29.7%（535/1,800），並同時點出甲級寫字樓加大型商場僅佔 22.1% 幢數卻佔總空調耗電 47.7%（非數據中心 57.2%），據此確立精準分級策略。",
            },
            {
                "heading": "二、法定權限與相稱原則",
                "content": "須具體指出第610章規管對象為樓宇業主／屋宇裝備負責人而非商場零售商戶，且撤銷商業登記既非機電署權限亦不合比例原則，建議修例須循立法會正式程序。",
            },
            {
                "heading": "三、EO 公文語體檢核",
                "content": "全篇保持香港書面繁體政務中文，嚴禁粵語口語（唔、啲、喺、嘅）及情緒化字眼，每段首句清晰提煉核心論點。",
            },
        ],
        trap_resolutions=[
            {
                "trap_id": "cn_v0_trap_denominator",
                "resolution": "以總表 620/1,900 = 32.6% 及剔除數據中心後 535/1,800 = 29.7% 駁斥「絕大多數商廈過冷」論斷，並指出甲級寫字樓與商場佔 22.1% 幢數卻佔 47.7% 總空調耗電（非數據中心 57.2%）。",
            },
            {
                "trap_id": "cn_v0_trap_statutory",
                "resolution": "指出商場租戶無法控制中央冷水系統、不應承擔五萬元即場罰款；撤銷商業登記屬稅務局範疇且違反比例原則，任何罰則改動須經立法會修訂第610章。",
            },
            {
                "trap_id": "cn_v0_trap_distinct",
                "resolution": "（c）部提出兩項結構互補措施：強制能源評級公開與綠色租約（資訊／契約機制）＋ 中小商廈變頻製冷與智能分區溫控資助（財政／技術機制），並附預算與檢討 KPI。",
            },
        ],
    )

    en_key = QuestionAnswerKey(
        recommended_stance_summary="Recommend conditional adoption of a redesigned Option 2 (Toll-Capped Off-Peak Rebate paired with Night-Gate Receiving Co-Payments), subject to FSTB multi-year rollover approval and manifest-linked anti-gaming controls, rather than Option 1.",
        non_unique_stance_note="Non-unique stance fairness applies: A candidate may legitimately recommend a restructured, milestone-phased Option 1 (or a hybrid allocating Year-1 cap to shared port-slot booking open to SMEs) and achieve Band A, provided they explicitly diagnose Option 1's HK$90m Year-1 cash-flow breach, debunk the Chamber poll bias, and resolve SME exclusion.",
        model_essay_paragraphs=[
            "Port-corridor congestion has lengthened cargo turnaround times by 19% over three years, threatening Harbourport City's maritime competitiveness. Having evaluated Files A to D against our HK$150 million annual fiscal ceiling (HK$450 million over three years), I recommend adopting a conditioned version of Option 2—capping off-peak rebates at actual tolls paid and pairing them with night-shift warehouse co-payments—while declining Option 1 in its current front-loaded form.",
            "First, the empirical case cited for Option 1 rests on a severely non-representative survey. Although the Chamber poll reports 82% support for Option 1, 78% of its 420 respondents come from Large 3PL Fleets. Corridor audit figures in File B show that Large 3PLs operate only 21.3% of registered trucks (3,200 of 15,000) and generate just 21.3% of peak-hour trips (4,800 of 22,500). By contrast, small Owner-Operators account for 46.7% of the fleet (7,000 trucks) and 46.7% of all peak trips (10,500), with 87.5% of their journeys concentrated in daytime hours. Funding a 60% matching capital grant for private warehouse IT would exclude nearly half of the peak-hour traffic problem.",
            "Second, identical three-year totals mask a decisive cash-flow constraint. While both proposals cost HK$450 million over three years, Option 1 demands HK$240 million in Year 1 against a strict HK$150 million annual ceiling—an immediate HK$90 million cash-flow deficit that violates annual appropriation rules without supplementary Finance Committee approval. Conversely, Option 2 stays within Year 1's cap at HK$130 million, generating a HK$20 million balance. If the Financial Services and the Treasury Bureau grants formal multi-year rollover authority, that Year-1 surplus exactly covers the HK$10 million overages projected in Years 2 and 3 (net balance HK$0m); without rollover, annual payout caps must be tightened before Year 2.",
            "Proponents of Option 1 reasonably argue that digital docking infrastructure yields durable productivity gains beyond a three-year subsidy, whereas toll rebates risk reversion to daytime traffic once funding expires. This objection merits serious attention. However, subsidising private software for large operators cannot decongest corridors if independent hauliers remain locked out of night-time receiving bays. Moreover, Option 2's raw design does contain a glaring incentive distortion: offering a flat HK$80 rebate against a HK$50 off-peak tunnel toll creates a HK$30 profit per empty loop, inviting 'rebate farming' that wastes public funds and increases night-time emissions.",
            "To capture Option 2's broad reach while eliminating fiscal leakage and operational bottlenecks, three concrete safeguards should govern rollout. First, cap the off-peak tunnel rebate at HK$50 (100% of actual toll paid) and require automated verification against port gate-in records or e-manifests so empty loops receive zero payment. Second, redirect the saved HK$30-per-trip margin into targeted night-gate co-payments for multi-storey warehouses and consignees extending loading hours past 20:00, unlocking the receiving-side constraint cited by Owner-Operators. Third, deploy acoustic speed cameras and noise-barrier upgrades along Kwai Tsing viaducts in consultation with District Councils, while opening a lightweight public slot-booking API so small hauliers gain digital scheduling benefits without capital grants.",
            "Implementation should proceed via a 12-month corridor pilot following Treasury rollover confirmation, audited quarterly by the Bureau against three published benchmarks: a minimum 15% reduction in Owner-Operator peak trips, zero verified empty-loop payouts, and compliance with night-time noise standards. Should mid-term review confirm durable behavioural shift, the Bureau can explore permanent time-varying freight tolling after Year 3 to anchor long-term congestion relief without perpetual subsidies.",
        ],
        alternative_stance_outline=[
            "Alternative Band-A Stance (Restructured Hybrid / Milestone-Phased Option 1):",
            "1. Renegotiate Option 1 vendor contracts into 3 equal tranches (HK$150m/year) to eliminate the HK$90m Year-1 cash-flow breach.",
            "2. Convert the private 60% matching grant into a shared public-utility Port-to-Warehouse Digital Slot Exchange free for Owner-Operators (46.7% of peak trips), removing Large 3PL capture.",
            "3. Pair the digital platform with a modest HK$50 toll-capped off-peak rebate only for verified loaded bookings, preventing empty-truck arbitrage.",
        ],
        marking_analysis_sections=[
            {
                "heading": "1. Quantitative & Sampling Diagnosis",
                "content": "Strong scripts explicitly contrast the Chamber poll (78% Large 3PLs) against actual fleet shares (Large 3PLs 21.3% vs Owner-Operators 46.7% of trucks and 46.7% of peak trips, with 87.5% peak concentration).",
            },
            {
                "heading": "2. Cash-Flow vs. Accounting Budget",
                "content": "Candidates must spot Option 1's -HK$90m Year-1 cash-flow deficit (150 - 240) and explain that Option 2's Years 2–3 solvency depends on explicit Treasury rollover approval of Year 1's HK$20m surplus.",
            },
            {
                "heading": "3. Civil-Service Register & Crispness",
                "content": "Concise topic sentences, average sentence length near or below 22 words, zero informal second-person 'you/your', and clear institutional ownership (FSTB, Audit Commission, District Councils).",
            },
        ],
        trap_resolutions=[
            {
                "trap_id": "en_v0_trap_sample",
                "resolution": "Exposed that Large 3PLs form 78% of the Chamber poll but only 21.3% of trucks (3,200/15,000), while Owner-Operators form 46.7% of trucks and 46.7% of peak trips (10,500/22,500).",
            },
            {
                "trap_id": "en_v0_trap_cashflow",
                "resolution": "Quantified Option 1's HK$90m Year-1 deficit (150 - 240) and flagged that Option 2 requires formal FSTB rollover of Year 1's HK$20m surplus to cover Year 2 (-HK$10m) and Year 3 (-HK$10m).",
            },
            {
                "trap_id": "en_v0_trap_incentive",
                "resolution": "Capped rebates at actual HK$50 toll paid, mandated port gate-in/e-manifest matching to block HK$30/trip empty-truck arbitrage, and reallocated savings to night-gate warehouse co-payments.",
            },
        ],
    )
    return JREAnswerKeyPayload(chinese_key=cn_key, english_key=en_key).model_dump()


def _answer_key_variant_1() -> dict[str, Any]:
    cn_key = QuestionAnswerKey(
        recommended_stance_summary="建議局長反對將 12 億元院舍擴建撥款「全數改撥」電子券，改採「分層精準雙軌配置」：保留約七成資源興建中重度護理資助宿位，將餘下約三成撥作精準分流輕中度輪候者的社區照護電子券，並同步解決新界區護理人手短缺。",
        non_unique_stance_note="本題並無唯一標準立場：考生亦可主張「維持原有 12 億元院舍擴建、另行透過檢討現行 CCSV 資源效率擴充電子券」，或主張「階段性將半數資金先行配置於社區券與日間暫託以爭取建院時間」，只要準確扣除 5,500 名重疊人數、正視 70.0% 中重度缺損剛性需要及新界區供應瓶頸，均可獲高分。",
        model_essay_paragraphs=[
            "面對人口急劇高齡化與公共財政壓力，特區政府貫徹「居家安老為本，院舍照顧為後援」方針，關鍵在於按長者缺損程度精準配置資源，而非陷入非此即彼的零和取捨。審視附表分區數據與服務特性後，本人建議局長否決智庫把 12 億元院舍擴建撥款全數轉為居家照護電子券的倡議，改採「保底中重度院舍宿位、精準分流輕中度居家支援、同步擴充新界區護理人手」的分層雙軌方案。",
            "首先，智庫論據建立於兩大數據盲點之上。其一為重複計算輪候人數：附表顯示資助院舍輪候人數為 22,000 人、社區照顧券輪候人數為 12,000 人，惟當中 5,500 人同時輪候兩項服務；扣除重疊後，全港不重複輪候長者實為 28,500 人，而非智庫所稱的 34,000 人。此外，該 5,500 名雙重輪候者已佔社區券輪候總數的 45.8%，反映近半申請社區券的長者仍以入住院舍為最終保障。其二為混淆人頭倍數與護理強度：資助院舍輪候冊中高達 70.0%（15,400 人）屬中重度缺損，當中港島及九龍西更達 75.0%，此類長者大多需要全天候貼身護理或認知障礙症監護，日間上門電子券根本無法安全替代，單以「一萬張券比二千個宿位多五倍」作類比，屬嚴重錯配分母與服務性質。",
            "其次，從地區供求與財政效率分析，全數改撥電子券將引發「有券無服務」及服務通脹風險。新界東（42 萬人）及新界西（43 萬人）合共佔全港 65 歲以上長者人口 47.2%（85 萬／180 萬），亦合佔資助院舍輪候人數近四成半（9,800 人／22,000 人），惟該兩區認可上門護理人手空缺率偏高。若未先解決前線護理員與治療師供應瓶頸，便貿然向市場投放一萬張新電子券，只會令現有營辦機構不勝負荷，推高單位收費或拉長上門排期，未能轉化為實質照顧時數，反削弱公共財政運用效率。",
            "誠然，倡議全數轉向居家電子券者提出具說服力的反方考量：新建資助院舍受制於覓地及建築周期，動輒需時五至七年方能落成，而社區電子券可於一年內批出，對正承受沉重壓力的基層照顧者具即時紓緩作用，且單位經常開支遠低於院舍。此觀點確實指出遠水難救近火的現實。然而，折衷之道並非放棄興建中重度長者必需的院舍宿位，而是採取「七三雙軌配置」：保留約七成（約 8.4 億元）結合市建局及公屋發展項目加快興建高護理強度院舍宿位，同時調撥約三成（約 3.6 億元）為輪候冊中屬輕度至中初度缺損的 6,600 名長者提供過渡期居家電子券及日間暫託，既爭取即時分流，又不犧牲最脆弱群體的長遠床位保障。",
            "為確保雙軌方案落地見效且不流於單純加碼電子券面值，本人建議推行兩項互不重疊的結構性配套。第一項為「地區護理人手定向擴容與樂齡科技支援」（供應端工具）：由勞工及福利局聯同社會福利署及僱員再培訓局，針對新界東及新界西增設護理員及保健員實習津貼與跨區交通留任補貼，並把防跌感應、自動移位機等樂齡科技器材納入認可租借清單，減輕前線人手及家庭照顧者體力負荷。第二項為「獨立服務質素審計及分級共付透明機制」（管治與需求端工具）：由社署建立公開電子券服務儀表板，每 12 個月公佈各分區實際兌現率、不重複輪候時間及使用者滿意度，並嚴格按經濟能力實施階梯式共同付款，對未達人手比例或違規拆單收費的認可服務機構設立除名機制。",
            "總括而言，安老政策的核心在於因人施助與供求並重。唯有釐清不重複輪候口徑、守住中重度體弱長者的院舍後援底線，並以供應端人手培訓與獨立質素監管配合分層電子券，方能在財政可持續與社會公義之間達致真正平衡。",
        ],
        alternative_stance_outline=[
            "立場二（維持 12 億元院舍擴建撥款，另行透過重整現行 CCSV／RCSV 跨計劃流轉擴充社區支援）：",
            "1. 論點核心：既然 70.0%（15,400 人）院舍輪候者屬中重度缺損，2,000 個新宿位本身已遠遠供不應求，不應從院舍建設計劃抽調任何資金。",
            "2. 應對過渡期反方質疑：建議運用現有獎券基金及長者院舍照顧服務券（RCSV）購買私營甲一級買位宿位作 3 至 5 年過渡緩衝，同時推動跨部門於閒置校舍改建日間護理中心。",
        ],
        marking_analysis_sections=[
            {
                "heading": "一、重疊輪候與中重度比例拆解",
                "content": "必須精準點出 22,000 + 12,000 - 5,500 = 28,500 名不重複輪候長者，重疊佔社區券輪候者 45.8%，以及院舍輪候者中 70.0%（15,400 人）屬中重度缺損。",
            },
            {
                "heading": "二、區域不均與人手供應瓶頸",
                "content": "運用數據指出新界東、西合佔全港長者 47.2%，解釋為何在缺乏人手配套下大量派券會造成「有券無服務」。",
            },
            {
                "heading": "三、結構性配套與公文語體",
                "content": "（c）部避開重覆加碼面值，明確區分供應端（人手與樂齡科技）與管治端（質素審計、兌現率指標與分級共付）。",
            },
        ],
        trap_resolutions=[
            {
                "trap_id": "cn_v1_trap_overlap",
                "resolution": "算出不重複輪候長者為 28,500 人（22,000 + 12,000 - 5,500），並指出雙重輪候佔社區券輪候者 45.8%。",
            },
            {
                "trap_id": "cn_v1_trap_denominator",
                "resolution": "指出 70.0%（15,400/22,000）院舍輪候者屬中重度缺損，居家日間電子券無法安全替代 24 小時院舍照顧。",
            },
            {
                "trap_id": "cn_v1_trap_distinct",
                "resolution": "避開面值加碼，提出新界區護理人手培訓／樂齡科技（供應端）與獨立質素審計／公開兌現率儀表板（管治端）兩項互補措施。",
            },
        ],
    )

    en_key = QuestionAnswerKey(
        recommended_stance_summary="Recommend Option B (Assessment Redesign, Oral-Defence Portfolios & Teacher AI-Pedagogy Capacity Grant), reinforced by a stratified random baseline audit and locally hosted opt-in drafting tools, while rejecting mandatory offshore AI detection under Option A.",
        non_unique_stance_note="Non-unique stance fairness applies: A candidate may endorse a heavily modified, PDPO-compliant local pilot of diagnostic text-analysis tools integrated into Option B, provided they expose the 27.3% self-selected pilot bias, Option A's HK$35m Year-1 cash-flow deficit, ESL false-positive harms, and IMC statutory boundaries.",
        model_essay_paragraphs=[
            "Generative AI has reshaped secondary coursework, prompting public calls for mandatory automated detection across all 440 public secondary schools. Having examined the pilot evidence, fiscal schedule, and legal constraints in Files A to D, I recommend adopting Option B (Assessment Redesign and Teacher AI-Pedagogy Capacity Grant), paired with a stratified territory-wide baseline survey, and rejecting Option A.",
            "First, the claim that '50% of all secondary schools suffer widespread AI cheating' rests on severe selection bias and denominator conflation. File B shows that only 120 of 440 public secondary schools (27.3%) entered the voluntary pilot, and participating principals self-selected because they already suspected misuse. Consequently, the 60 schools reporting incidents represent just 13.6% of all 440 public schools—not half the system. Extrapolating from a self-selected quarter of schools is an unsound evidentiary base for territory-wide surveillance.",
            "Second, Option A fails both fiscal phasing and technical reliability tests. Although both options total HK$180 million across three years, Option A requires HK$95 million in Year 1 against our fixed HK$60 million annual ceiling—a HK$35 million Year-1 cash-flow deficit that breaches annual appropriation limits. By contrast, Option B spends HK$55 million in Year 1, creating a HK$5 million buffer that covers Year 2's HK$65 million outlay provided the Treasury approves multi-year rollover. Worse still, Option A's vendor benchmark admits a 12% false-positive rate on ESL essays, meaning thousands of conscientious students from non-English-speaking homes could face wrongful academic sanctions.",
            "Third, Option A raises acute privacy and statutory governance risks highlighted in File D. Uploading identifiable minor-student essays to an offshore commercial SaaS detector without explicit parental consent and cross-border transfer safeguards risks breaching Personal Data (Privacy) Ordinance (PDPO) principles. Furthermore, under the Education Ordinance, disciplinary decisions in aided and DSS schools fall within the statutory remit of Incorporated Management Committees (IMCs) and SMCs; central Bureau penalties triggered by fallible algorithmic scores would invite judicial review and erode school autonomy.",
            "Proponents of Option A reasonably caution that redesigning coursework under Option B takes time and could increase marking workloads for smaller schools during transition. This operational concern is legitimate. Rather than retreating to error-prone detection software, the Bureau should ring-fence part of Option B's Year-1 HK$55 million budget to supply standardised subject-level oral-defence rubrics, cloud-local version-history drafting templates, and relief-teacher subsidies for aided schools in New Towns.",
            "Rollout should follow three clear governance steps. First, secure Treasury rollover approval for Year 1's HK$5 million surplus and disburse Option B grants via IMCs with explicit workload-reduction templates. Second, commission an independent stratified random baseline study across all 440 schools within 12 months to measure true AI-misuse prevalence accurately. Third, issue PDPO-compliant AI-disclosure guidelines prohibiting sole reliance on automated detectors in disciplinary hearings, reviewing teacher workload and assessment reliability against published Year-1 KPIs before scaling Year-2 funding.",
        ],
        alternative_stance_outline=[
            "Alternative Band-A Stance (Option B Core + Strict Opt-In Local Diagnostic Tool Pilot):",
            "1. Reject mandatory offshore scanning and central sanctions under Option A due to the -HK$35m Year-1 cash-flow deficit, 12% ESL false-positive rate, and PDPO/IMC constraints.",
            "2. Allocate 85% of the HK$180m envelope to Option B's assessment redesign and teacher pedagogy templates within the HK$60m/year ceiling.",
            "3. Allocate up to 15% to a strictly locally hosted, anonymised drafting-history diagnostic tool available opt-in to IMCs as formative feedback only (never as sole disciplinary evidence).",
        ],
        marking_analysis_sections=[
            {
                "heading": "1. Selection Bias & Denominator Precision",
                "content": "Must calculate pilot coverage (120/440 = 27.3%) and system-wide reported-incident share (60/440 = 13.6%), refuting the headline '50% of all schools' distortion.",
            },
            {
                "heading": "2. Cash-Flow Deficit, ESL Equity & Legal Governance",
                "content": "Must quantify Option A's -HK$35m Year-1 deficit (60 - 95), address the 12% ESL false-positive equity impact, and uphold PDPO cross-border privacy rules plus IMC/SMC statutory authority.",
            },
            {
                "heading": "3. Concise Civil-Service Style",
                "content": "Maintain clear executive signposting, keep average sentence length <= 22 words, avoid informal 'you/your', and propose workload-conscious templates for small schools.",
            },
        ],
        trap_resolutions=[
            {
                "trap_id": "en_v1_trap_sample",
                "resolution": "Exposed that only 27.3% of schools (120/440) opted into the self-selected pilot and 60/440 = 13.6% of all schools reported incidents, refuting the 50% territory-wide claim.",
            },
            {
                "trap_id": "en_v1_trap_cashflow",
                "resolution": "Identified Option A's -HK$35m Year-1 deficit (60 - 95) vs Option B's Year-1 +HK$5m buffer covering Year 2 (-HK$5m) subject to Treasury rollover.",
            },
            {
                "trap_id": "en_v1_trap_statutory",
                "resolution": "Flagged PDPO cross-border minor-data risks, IMC/SMC statutory disciplinary jurisdiction, and why a 12% ESL false-positive rate invalidates automated detector scores as sole proof.",
            },
        ],
    )
    return JREAnswerKeyPayload(chinese_key=cn_key, english_key=en_key).model_dump()


def get_mock_answer_key(
    difficulty_mode: str = "realistic",
    paper_json: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Return a clean-room JREAnswerKeyPayload tailored to the supplied paper variant."""
    _ = difficulty_mode
    variant = _detect_variant(paper_json=paper_json)
    if variant == 1:
        return _answer_key_variant_1()
    return _answer_key_variant_0()


def get_mock_grading_report(
    question_key: str,
    essay_text: str,
    paper_json: dict[str, Any],
    deterministic_metrics: dict[str, Any],
) -> dict[str, Any]:
    """Generate a realistic, deterministic JREGradingReport for MockProvider testing & offline demos."""
    q_key: str = "cn" if question_key == "cn" else "en"
    q_data = paper_json.get("chinese_question" if q_key == "cn" else "english_question", {})
    traps = q_data.get("planted_traps", [])
    text = essay_text or ""
    lower_text = text.lower()
    paragraphs = [p.strip() for p in re.split(r"\n+", text.strip()) if p.strip()]

    # Assess trap engagement heuristically from actual candidate essay text
    trap_results: list[TrapCheckResult] = []
    handled_count = 0
    for trap in traps:
        t_type = str(trap.get("trap_type", ""))
        t_id = str(trap.get("trap_id", "trap"))
        t_title = str(trap.get("title", "Analytical Trap"))
        hit = False
        if t_type == "cashflow_timing" and any(k in lower_text for k in ("cash-flow", "cash flow", "year-1", "year 1", "90m", "35m", "rollover", "deficit", "shortfall")):
            hit = True
        elif t_type == "non_representative_sample" and any(k in lower_text for k in ("non-representative", "sample", "poll", "pilot", "self-selected", "3pl", "21.3", "27.3", "13.6")):
            hit = True
        elif t_type == "denominator_mix" and any(k in lower_text for k in ("分母", "口徑", "32.6", "29.7", "47.7", "70.0", "數據中心", "中重度", "denominator")):
            hit = True
        elif t_type == "overlap_double_count" and any(k in lower_text for k in ("重疊", "重複", "28,500", "28500", "5,500", "5500")):
            hit = True
        elif t_type == "statutory_power" and any(k in lower_text for k in ("法定", "權限", "610", "修例", "pdpo", "privacy", "imc", "statutory")):
            hit = True
        elif t_type == "incentive_distortion" and any(k in lower_text for k in ("arbitrage", "farming", "empty", "manifest", "cap", "50")):
            hit = True
        elif t_type == "non_distinct_measures" and any(k in lower_text for k in ("綠色租約", "能源級別", "資助", "培訓", "審計", "樂齡科技")):
            hit = True

        if hit:
            handled_count += 1
            trap_results.append(
                TrapCheckResult(
                    trap_id=t_id,
                    title=t_title,
                    status="handled",
                    evidence="Candidate essay explicitly addressed key quantitative/institutional constraints associated with this trap.",
                )
            )
        else:
            trap_results.append(
                TrapCheckResult(
                    trap_id=t_id,
                    title=t_title,
                    status="missed",
                    evidence="Essay did not explicitly quantify or unpack this analytical trap; verify data scopes and institutional constraints.",
                )
            )

    word_count = int(deterministic_metrics.get("word_count", 0))
    length_bonus = 1.5 if word_count >= 250 else (0.5 if word_count >= 80 else -1.0)
    trap_ratio = (handled_count / len(traps)) if traps else 0.5

    base_score = min(9.2, max(4.5, 5.8 + trap_ratio * 2.4 + length_bonus * 0.5))

    rubric_scores: list[RubricDimensionScore] = []
    for idx, dim in enumerate(RUBRIC_DIMENSIONS):
        adj = 0.3 if idx in (0, 1) and handled_count > 0 else (-0.2 if idx == 5 and word_count < 120 else 0.0)
        dim_score = round(min(10.0, max(3.5, base_score + adj)), 1)
        rubric_scores.append(
            RubricDimensionScore(
                dimension_id=dim["dimension_id"],
                name=dim["name"],
                score=dim_score,
                comment=(
                    f"Assessed under Non-Unique Stance Fairness: score reflects analytical clarity and evidence precision ({handled_count}/{len(traps)} traps addressed)."
                ),
            )
        )

    avg_dim = sum(r.score for r in rubric_scores) / len(rubric_scores)
    overall_score = round(avg_dim * 10.0, 1)
    if overall_score >= 80.0:
        band = "A (Strong Interview)"
    elif overall_score >= 65.0:
        band = "B (Pass / Competitive)"
    elif overall_score >= 50.0:
        band = "C (Borderline)"
    else:
        band = "D (Below Pass)"

    # Build EO guardrails using real deterministic_metrics
    if q_key == "cn":
        colloq_cnt = int(deterministic_metrics.get("cantonese_colloquialism_count", 0))
        simp_cnt = int(deterministic_metrics.get("simplified_char_warning_count", 0))
        register_ok = colloq_cnt == 0 and simp_cnt == 0
        register_note = (
            "未發現粵語口語字或簡體字，書面政務語體合格。"
            if register_ok
            else f"偵測到 {colloq_cnt} 處粵語口語字及 {simp_cnt} 處簡體字，建議全面改為香港標準書面繁體中文。"
        )
        crisp_ok = int(deterministic_metrics.get("paragraph_count", 0)) >= 3
        crisp_note = (
            "段落劃分清晰，便於考官掃讀核心立場。"
            if crisp_ok
            else "段落數偏少，建議依五層結構分段並以鮮明主題句統領每段。"
        )
    else:
        sec_pronoun = int(deterministic_metrics.get("second_person_pronoun_count", 0))
        avg_sent = float(deterministic_metrics.get("avg_words_per_sentence", 0.0))
        register_ok = sec_pronoun == 0
        register_note = (
            "Formal third-person / restrained advisory register maintained (zero informal 'you/your')."
            if register_ok
            else f"Flagged {sec_pronoun} informal second-person pronoun(s); replace 'you/your' with 'the Bureau' or neutral institutional phrasing."
        )
        crisp_ok = 0 < avg_sent <= 22.0
        crisp_note = (
            f"Average sentence length ({avg_sent} words) meets the <=22-word civil-service benchmark."
            if crisp_ok
            else f"Average sentence length is {avg_sent} words (target <=22 words for crisp official prose)."
        )

    eo_guardrails = [
        EOStyleGuardrailCheck(check_name=EO_GUARDRAILS[0]["check_name"], passed=register_ok, note=register_note),
        EOStyleGuardrailCheck(check_name=EO_GUARDRAILS[1]["check_name"], passed=crisp_ok, note=crisp_note),
        EOStyleGuardrailCheck(
            check_name=EO_GUARDRAILS[2]["check_name"],
            passed=True,
            note="Checked against paper tables and verified math assertions; continue citing exact denominators.",
        ),
        EOStyleGuardrailCheck(
            check_name=EO_GUARDRAILS[3]["check_name"],
            passed=handled_count >= 1,
            note="Maintain balanced executive tone with explicit institutional ownership, statutory authority, and review KPIs.",
        ),
    ]

    # Paragraph critiques built directly from candidate's actual paragraphs
    critiques: list[ParagraphCritique] = []
    for idx, para in enumerate(paragraphs[:5]):
        excerpt = para[:120] + ("..." if len(para) > 120 else "")
        rating = "strong" if (idx == 0 and handled_count >= 1) else "improvable"
        if q_key == "cn":
            diagnosis = "段落具基本論述方向，但可進一步嵌入精準分母比例、法定權限邊界及具體落實時間表。"
            rewrite = "建議改寫範例：綜觀附表數據口徑，扣除特殊類別或重疊人數後，當局應採取分級精準配置並訂明18個月檢討指標。"
        else:
            diagnosis = "Clear policy intent; tighten clause length (<=22 words/sentence) and tie the claim directly to verified denominator and cash-flow figures."
            rewrite = "Suggested rewrite: To stay within the annual fiscal ceiling while reaching small operators, the Bureau should cap payouts at verified cost and pair implementation with a 12-month KPI review."
        critiques.append(
            ParagraphCritique(
                paragraph_index=idx,
                excerpt=excerpt,
                rating=rating,
                diagnosis=diagnosis,
                rewrite_suggestion=rewrite,
            )
        )

    if not critiques:
        critiques.append(
            ParagraphCritique(
                paragraph_index=0,
                excerpt="(Empty submission)",
                rating="flaw",
                diagnosis="No essay text was provided for evaluation.",
                rewrite_suggestion="Begin with an executive stance paragraph defining the policy tension, verified data scope, and conditional recommendation.",
            )
        )

    detected_stance = (
        "Conditional / Phased Policy Recommendation"
        if any(k in lower_text for k in ("option 2", "option b", "分階段", "雙軌", "有條件", "recommend"))
        else "Exploratory Policy Discussion (Clarify Recommendation Upfront)"
    )

    # Sanitise deterministic_metrics so every value strictly matches int | float | list[str]
    clean_metrics: dict[str, int | float | list[str]] = {}
    for k, v in deterministic_metrics.items():
        if isinstance(v, (int, float)) and not isinstance(v, bool):
            clean_metrics[k] = v
        elif isinstance(v, list) and all(isinstance(i, str) for i in v):
            clean_metrics[k] = v

    report = JREGradingReport(
        question_key="cn" if q_key == "cn" else "en",
        overall_score=overall_score,
        band=band,
        detected_stance=detected_stance,
        executive_summary=(
            f"Evaluated objectively under Non-Unique Stance Fairness. The response addressed {handled_count} of "
            f"{len(traps)} embedded analytical traps across {len(paragraphs)} paragraph(s). Focus next on "
            "explicit denominator checks, fiscal/statutory feasibility, and concise civil-service prose."
        ),
        rubric_dimensions=rubric_scores,
        eo_guardrails=eo_guardrails,
        trap_results=trap_results,
        paragraph_critiques=critiques,
        deterministic_metrics=clean_metrics,
        next_practice_actions=[
            "Explicitly state denominator scopes and annual cash-flow phasing before comparing options.",
            "Dedicate one paragraph to steelmanning the strongest counterargument and mitigating unintended incentives.",
            "End with two genuinely distinct, non-overlapping complementary measures specifying institutional owners and 12–18 month KPIs.",
        ],
    )
    return report.model_dump()
