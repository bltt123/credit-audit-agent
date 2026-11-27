"""Token accounting.

Prices are per 1M tokens and are configuration, not code: keep them in this table
so a cost regression shows up as a diff rather than an argument.
"""

from __future__ import annotations

from dataclasses import dataclass, field

from credit_audit.domain.llm import Usage

# model -> (input USD per 1M tokens, output USD per 1M tokens)
PRICES: dict[str, tuple[float, float]] = {
    "mock": (0.0, 0.0),
    "gpt-4o-mini": (0.15, 0.60),
    "gpt-5-mini": (0.25, 2.00),
    "deepseek-chat": (0.27, 1.10),
    "qwen-plus": (0.11, 1.20),
    "claude-sonnet-4-5": (3.00, 15.00),
}
DEFAULT_PRICE = (0.50, 1.50)


@dataclass(slots=True)
class CostCall:
    stage: str
    model: str
    input_tokens: int
    output_tokens: int
    cost_usd: float


@dataclass(slots=True)
class CostMeter:
    calls: list[CostCall] = field(default_factory=list)

    def add(self, usage: Usage, stage: str) -> None:
        rate_in, rate_out = PRICES.get(usage.model, DEFAULT_PRICE)
        cost = (usage.input_tokens * rate_in + usage.output_tokens * rate_out) / 1_000_000
        self.calls.append(
            CostCall(
                stage=stage,
                model=usage.model,
                input_tokens=usage.input_tokens,
                output_tokens=usage.output_tokens,
                cost_usd=round(cost, 6),
            )
        )

    @property
    def total_usd(self) -> float:
        return round(sum(call.cost_usd for call in self.calls), 6)

    @property
    def total_tokens(self) -> int:
        return sum(call.input_tokens + call.output_tokens for call in self.calls)

    def by_stage(self) -> dict[str, dict[str, float]]:
        summary: dict[str, dict[str, float]] = {}
        for call in self.calls:
            bucket = summary.setdefault(call.stage, {"calls": 0, "input": 0, "output": 0, "usd": 0.0})
            bucket["calls"] += 1
            bucket["input"] += call.input_tokens
            bucket["output"] += call.output_tokens
            bucket["usd"] = round(bucket["usd"] + call.cost_usd, 6)
        return summary

    def as_dict(self) -> dict[str, float]:
        return {
            "calls": len(self.calls),
            "input_tokens": sum(call.input_tokens for call in self.calls),
            "output_tokens": sum(call.output_tokens for call in self.calls),
            "cost_usd": self.total_usd,
        }
