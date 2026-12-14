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
