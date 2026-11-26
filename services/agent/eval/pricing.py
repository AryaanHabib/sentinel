from __future__ import annotations

from dataclasses import dataclass

# Illustrative USD list prices per 1,000 tokens. Pricing changes over time and
# varies by provider agreement, so treat these as reasonable defaults to be
# updated (not a source of truth) before trusting the cost numbers this
# harness reports for anything beyond relative comparisons between runs.
@dataclass(frozen=True)
class ModelPricing:
    prompt_per_1k: float
    completion_per_1k: float


PRICING: dict[str, ModelPricing] = {
    "gpt-4": ModelPricing(prompt_per_1k=0.03, completion_per_1k=0.06),
    "gpt-4-turbo": ModelPricing(prompt_per_1k=0.01, completion_per_1k=0.03),
    "gpt-4o": ModelPricing(prompt_per_1k=0.005, completion_per_1k=0.015),
    "gpt-4o-mini": ModelPricing(prompt_per_1k=0.00015, completion_per_1k=0.0006),
    "gpt-6-luna": ModelPricing(prompt_per_1k=0.0001, completion_per_1k=0.0005),
    "text-embedding-3-small": ModelPricing(prompt_per_1k=0.00002, completion_per_1k=0.0),
    "text-embedding-3-large": ModelPricing(prompt_per_1k=0.00013, completion_per_1k=0.0),
}

# Used for any model name not found in PRICING above, so a cost is always
# reported (conservatively, using gpt-4 rates) rather than silently zero.
DEFAULT_PRICING = ModelPricing(prompt_per_1k=0.03, completion_per_1k=0.06)


def price_usage(model: str, prompt_tokens: int, completion_tokens: int) -> float:
    pricing = PRICING.get(model, DEFAULT_PRICING)
    return (prompt_tokens / 1000) * pricing.prompt_per_1k + (completion_tokens / 1000) * pricing.completion_per_1k
