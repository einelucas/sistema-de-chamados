"""Small bounded rate limiter for sensitive endpoints.

Use a shared gateway/Redis limiter as an additional layer when running multiple replicas.
"""
from collections import defaultdict, deque
from threading import Lock
from time import monotonic

from fastapi import Request

from app.core.exceptions import AppError


class SlidingWindowLimiter:
    def __init__(self, limit: int, seconds: int):
        self.limit, self.seconds = limit, seconds
        self.events: dict[str, deque[float]] = defaultdict(deque)
        self.lock = Lock()

    def check(self, key: str) -> None:
        now = monotonic()
        with self.lock:
            bucket = self.events[key]
            while bucket and bucket[0] <= now - self.seconds: bucket.popleft()
            if len(bucket) >= self.limit:
                raise AppError("Muitas tentativas. Aguarde alguns minutos e tente novamente.", 429)
            bucket.append(now)

    def reset(self) -> None:
        with self.lock: self.events.clear()


login_limiter = SlidingWindowLimiter(8, 300)
integration_limiter = SlidingWindowLimiter(180, 60)


def client_key(request: Request) -> str:
    forwarded = request.headers.get("x-forwarded-for", "").split(",")[0].strip()
    return forwarded or (request.client.host if request.client else "unknown")
