import time
from threading import Lock


class TokenBucket:
    def __init__(self, capacity: int, rate: int, clock_ns=time.monotonic_ns):
        if any(type(value) is not int or value <= 0 for value in (capacity, rate)):
            raise ValueError("capacity and rate must be positive integers")
        self._rate = rate
        self._limit = capacity * 1_000_000
        self._credits = self._limit
        self._clock_ns = clock_ns
        self._last_us = clock_ns() // 1000
        self._lock = Lock()

    def allow(self) -> bool:
        with self._lock:
            now_us = max(self._last_us, self._clock_ns() // 1000)
            self._credits = min(
                self._limit, self._credits + (now_us - self._last_us) * self._rate
            )
            self._last_us = now_us
            if self._credits <= 1_000_000:
                return False
            self._credits -= 1_000_000
            return True
