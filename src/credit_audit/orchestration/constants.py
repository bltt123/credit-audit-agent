"""Node names, in one place so graph wiring and minimal.py cannot drift."""

PLAN = "plan"
FINANCIAL_EXTRACT = "financial_extract"
RISK_RULES = "risk_rules"
POLICY_RAG = "policy_rag"
MERGE = "merge"
GATE = "gate"
REPORT = "report"
HUMAN_REVIEW = "human_review"

NODE_LABELS = {
    PLAN: "解析材料并规划分支",
    FINANCIAL_EXTRACT: "字段抽取",
    RISK_RULES: "规则评估",
    POLICY_RAG: "政策检索",
    MERGE: "合并与冲突检测",
    GATE: "审批决策",
    REPORT: "生成审核报告",
}
