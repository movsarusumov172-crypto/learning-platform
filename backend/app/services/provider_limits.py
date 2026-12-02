"""Per-process limit for external model calls, shared by all Backend AI flows."""
import os
import time
from collections import deque
from threading import Lock
from app.database.connection import connect


class RateLimitedProvider:
    def __init__(self, provider, error_type, limit=None):
        if limit is None:
            try:
                limit = int(os.environ.get('LEARNING_AI_REQUESTS_PER_MINUTE', '60'))
                if not 1 <= limit <= 10000:
                    raise ValueError()
            except ValueError:
                raise RuntimeError('Invalid LEARNING_AI_REQUESTS_PER_MINUTE configuration') from None
        self._provider = provider
        self._error_type = error_type
        self._limit = limit
        self._times = deque()
        self._lock = Lock()
        self._database_path = None
        self._twins: list[RateLimitedProvider] = []

    def bind_database(self, path):
        self._database_path = path
        for twin in self._twins:
            twin._database_path = path

    def sharing_limit(self, provider) -> "RateLimitedProvider":
        """Wrap another provider, e.g. one with a longer timeout, in this same request budget."""
        twin = RateLimitedProvider(provider, self._error_type, self._limit)
        twin._times = self._times
        twin._lock = self._lock
        twin._database_path = self._database_path
        self._twins.append(twin)
        return twin

    def __getattr__(self, name):
        return getattr(self._provider, name)

    async def generate(self, **kwargs):
        if self._database_path is not None:
            now = time.time()
            with connect(self._database_path, write=True) as db:
                db.execute("DELETE FROM ai_rate_events WHERE occurred_at <= ?", (now - 60,))
                count = db.execute("SELECT count(*) FROM ai_rate_events").fetchone()[0]
                if count >= self._limit:
                    raise self._error_type("AI request rate limit reached")
                db.execute("INSERT INTO ai_rate_events(occurred_at) VALUES (?)", (now,))
        else:
            now = time.monotonic()
            with self._lock:
                while self._times and self._times[0] <= now - 60:
                    self._times.popleft()
                if len(self._times) >= self._limit:
                    raise self._error_type("AI request rate limit reached")
                self._times.append(now)
        return await self._provider.generate(**kwargs)
