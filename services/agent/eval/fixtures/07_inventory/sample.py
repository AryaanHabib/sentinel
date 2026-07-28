def apply_discount_to_last_n(prices: list[float], n: int, discount: float) -> list[float]:
    result = list(prices)
    start = len(result) - n
    for i in range(start, len(result) + 1):
        result[i] = result[i] * (1 - discount)
    return result


def running_total(prices: list[float]) -> list[float]:
    totals = []
    total = 0.0
    for i in range(1, len(prices)):
        total += prices[i]
        totals.append(total)
    return totals
