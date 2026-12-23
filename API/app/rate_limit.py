import math
import time
from collections import defaultdict, deque
from threading import Lock
from typing import Deque, Dict, Iterable

from fastapi import HTTPException, Request, status


class FailedAuthenticationRateLimiter:
    """Límite deslizante y local para intentos de autenticación fallidos."""

    def __init__(self, max_attempts: int = 5, window_seconds: int = 60):
        self.max_attempts = max_attempts
        self.window_seconds = window_seconds
        self._attempts: Dict[str, Deque[float]] = defaultdict(deque)
        self._lock = Lock()

    @staticmethod
    def _client_ip(request: Request) -> str:
        return request.client.host if request.client else "desconocida"

    def _keys(self, request: Request, scope: str, identity: str = "") -> Iterable[str]:
        ip_address = self._client_ip(request)
        normalized_identity = (identity or "desconocida").strip().casefold()
        return (
            f"{scope}:ip:{ip_address}",
            f"{scope}:cuenta:{normalized_identity}",
        )

    def _prune(self, bucket: Deque[float], now: float) -> None:
        cutoff = now - self.window_seconds
        while bucket and bucket[0] <= cutoff:
            bucket.popleft()

    def ensure_allowed(self, request: Request, scope: str, identity: str = "") -> None:
        now = time.monotonic()
        retry_after = 0
        with self._lock:
            for key in self._keys(request, scope, identity):
                bucket = self._attempts[key]
                self._prune(bucket, now)
                if len(bucket) >= self.max_attempts:
                    retry_after = max(
                        retry_after,
                        math.ceil(self.window_seconds - (now - bucket[0])),
                    )

        if retry_after:
            raise HTTPException(
                status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                detail=(
                    "Demasiados intentos de acceso. "
                    f"Espera {retry_after} segundos antes de volver a intentarlo."
                ),
                headers={"Retry-After": str(retry_after)},
            )

    def register_failure(self, request: Request, scope: str, identity: str = "") -> None:
        now = time.monotonic()
        with self._lock:
            for key in self._keys(request, scope, identity):
                bucket = self._attempts[key]
                self._prune(bucket, now)
                bucket.append(now)

    def reset(self, request: Request, scope: str, identity: str = "") -> None:
        with self._lock:
            for key in self._keys(request, scope, identity):
                self._attempts.pop(key, None)

    def clear_all(self) -> None:
        with self._lock:
            self._attempts.clear()


authentication_rate_limiter = FailedAuthenticationRateLimiter(
    max_attempts=5,
    window_seconds=60,
)
