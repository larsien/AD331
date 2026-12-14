from textwrap import dedent

from src.schemas import CodeArtifact, QAReport, SpecArtifact

REQUEST = (
    "Build a thread-safe TokenBucket rate limiter with burst capacity, microsecond "
    "refill accounting, and a replaceable monotonic clock for deterministic tests."
)

SPEC = SpecArtifact(
    feature_name="Token Bucket rate limiter",
    requirements=[
        "Start full, consume one token per successful call, and deny when fewer than one remain.",
        "Refill at an integer tokens-per-second rate with microsecond accounting and cap at capacity.",
        "Guard refill and consumption with one lock. Reject nonpositive or noninteger parameters.",
    ],
    test_cases=[
        "A capacity of two grants two requests and denies the third.",
        "At two tokens per second, 499,999 µs is too early and 500,000 µs grants one token.",
        "After a long wait, grants are still capped at capacity.",
        "Parallel requests cannot acquire more tokens than the initial burst.",
        "Zero, negative, boolean, and noninteger parameters raise ValueError.",
    ],
    interfaces="TokenBucket(capacity: int, rate: int, clock_ns=time.monotonic_ns).allow() -> bool",
)

IMPLEMENTATION = dedent("""\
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
                if self._credits < 1_000_000:
                    return False
                self._credits -= 1_000_000
                return True
    """)

TESTS = dedent("""\
    from concurrent.futures import ThreadPoolExecutor

    import pytest

    from solution import TokenBucket


    def test_exact_burst():
        bucket = TokenBucket(2, 2, lambda: 0)
        assert [bucket.allow() for _ in range(3)] == [True, True, False]


    def test_refill_boundary():
        now = [0]
        bucket = TokenBucket(1, 2, lambda: now[0])
        assert bucket.allow()
        now[0] = 499_999_000
        assert not bucket.allow()
        now[0] = 500_000_000
        assert bucket.allow()


    def test_refill_caps_at_capacity():
        now = [0]
        bucket = TokenBucket(2, 2, lambda: now[0])
        assert bucket.allow()
        now[0] = 30_000_000_000
        assert [bucket.allow() for _ in range(3)] == [True, True, False]


    def test_parallel_acquisitions():
        bucket = TokenBucket(10, 1, lambda: 0)
        with ThreadPoolExecutor(max_workers=8) as pool:
            assert sum(pool.map(lambda _: bucket.allow(), range(40))) == 10


    @pytest.mark.parametrize("capacity, rate", [(0, 1), (1, -1), (True, 1), (1, 1.5)])
    def test_rejects_invalid_settings(capacity, rate):
        with pytest.raises(ValueError):
            TokenBucket(capacity, rate, lambda: 0)
    """)

CORRECT_CONDITION = "self._credits < 1_000_000"
FAULTY_CONDITION = "self._credits <= 1_000_000"


def demo_spec(_: str) -> SpecArtifact:
    return SPEC


def demo_coder(
    _: SpecArtifact, previous: CodeArtifact | None, report: QAReport | None,
    iteration: int, *, inject_bug: bool,
) -> CodeArtifact:
    implementation = IMPLEMENTATION
    if inject_bug and previous is None:
        implementation = implementation.replace(CORRECT_CONDITION, FAULTY_CONDITION, 1)
    elif previous is not None:
        implementation = previous.implementation_code
        if report and report.failed_tests and "test_refill_boundary" in report.execution_output:
            implementation = implementation.replace(FAULTY_CONDITION, CORRECT_CONDITION, 1)
    return CodeArtifact(implementation_code=implementation, test_code=TESTS, iteration=iteration)
