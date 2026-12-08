import time
from collections import defaultdict


class TokenBucket:
    """Simple in-memory token bucket rate limiter.

    Not safe across multiple processes; for multi-instance deployment
    back this with Redis instead.
    """

    def __init__(self, rate: float, capacity: int):
        self.rate = rate          # tokens per second
        self.capacity = capacity  # max bucket size
        self._tokens = defaultdict(lambda: float(capacity))
        self._last = defaultdict(float)

    def allow(self, key: str) -> bool:
        now = time.time()
        last = self._last[key]
        tokens = min(self.capacity, self._tokens[key] + (now - last) * self.rate)
        self._last[key] = now
        if tokens >= 1.0:
            self._tokens[key] = tokens - 1.0
            return True
        self._tokens[key] = tokens
        return False


# Default limits: (tokens_per_second, burst_capacity)
RATE_LIMITS = {
    "message": TokenBucket(rate=2.0, capacity=10),      # ~2 msgs/sec, burst 10
    "auth": TokenBucket(rate=1.0, capacity=5),          # ~1 auth/sec, burst 5
    "api": TokenBucket(rate=5.0, capacity=20),          # ~5 api/sec, burst 20
}

# In-memory store: bucket_name -> TokenBucket
_buckets: dict[str, TokenBucket] = {}


def check_rate_limit(bucket_name: str, key: str) -> bool:
    bucket = _buckets.get(bucket_name)
    if bucket is None:
        return True
    return bucket.allow(key)
