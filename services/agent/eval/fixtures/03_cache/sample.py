import threading

_cache: dict[str, int] = {}
_lock = threading.Lock()


def get_or_compute(key: str, compute_fn) -> int:
    if key not in _cache:
        value = compute_fn(key)
        _cache[key] = value
    return _cache[key]


def increment(key: str, amount: int) -> int:
    with _lock:
        current = _cache.get(key)
        _cache[key] = current + amount
    return _cache[key]


def evict_stale(keys_to_remove: list[str]) -> None:
    for key in keys_to_remove:
        del _cache[key]
