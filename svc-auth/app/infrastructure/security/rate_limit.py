import threading
from collections import deque

MAX_TRACKED_KEYS = 10_000


class SlidingWindowLimiter:
    """Limite de tentativas em janela deslizante, em memória do processo.

    Por processo: com várias réplicas do serviço, o limite vale por réplica.
    """

    def __init__(self, limit: int, window_seconds: float):
        if limit <= 0 or window_seconds <= 0:
            raise ValueError("limit e window_seconds devem ser positivos")
        self._limit = limit
        self._window = window_seconds
        self._hits: dict[str, deque[float]] = {}
        self._lock = threading.Lock()

    def allow(self, key: str, now_seconds: float) -> bool:
        with self._lock:
            if len(self._hits) > MAX_TRACKED_KEYS:
                self._hits = {k: v for k, v in self._hits.items() if v and v[-1] > now_seconds - self._window}
            hits = self._hits.setdefault(key, deque())
            cutoff = now_seconds - self._window
            while hits and hits[0] <= cutoff:
                hits.popleft()
            if len(hits) >= self._limit:
                return False
            hits.append(now_seconds)
            return True
