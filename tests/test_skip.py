"""실행: python tests/test_skip.py"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from services.prediction.skip import bucket_of, decide, gap_of  # noqa: E402
import pytest  # noqa: E402
from services.prediction import skip as skip_module  # noqa: E402


@pytest.fixture(autouse=True)
def _skip_on(monkeypatch):
    """기본 설정은 쉼을 끈다. 여기서는 쉼 판단 로직만 시험하려고 켠다."""
    monkeypatch.setattr(skip_module, 'SKIP_ENABLED', 1)

VOTES = [{'name': str(i), 'color': 'RED'} for i in range(10)]
ABSTAIN = [{'name': str(i), 'color': None if i < 6 else 'RED'} for i in range(10)]
CLOSE = {'a': {'p': 0.60}, 'b': {'p': 0.58}}   # 차이 2%p
WIDE = {'a': {'p': 0.70}, 'b': {'p': 0.55}}    # 차이 15%p


def _rows(n, hit_rate, gap):
    hits = int(round(n * hit_rate))
    return [{'method_gap': gap, 'hit': i < hits, 'skip': False} for i in range(n)]


def test_gap_buckets():
    assert abs(gap_of(CLOSE) - 0.02) < 1e-9
    assert bucket_of(gap_of(CLOSE)) == 'close'
    assert bucket_of(gap_of(WIDE)) == 'wide'
    assert gap_of({'only': {'p': 0.5}}) is None


def test_two_losses_and_weak_signals_do_not_skip():
    past = [{'hit': False, 'skip': False, 'method_gap': 0.02}] * 2
    assert decide(VOTES, {}, {'top': 0.9}, past, CLOSE)['skip'] is False
    assert decide(ABSTAIN, {'fallback': True}, {'top': 0.9}, past, CLOSE)['skip'] is False


def test_skips_close_bucket_only_after_eighty_below_half():
    short = _rows(79, 0.40, 0.02)
    assert decide(VOTES, {}, {}, short, CLOSE)['skip'] is False
    cold = _rows(80, 0.40, 0.02)
    skipped = decide(VOTES, {}, {}, cold, CLOSE)
    assert skipped['skip'] is True and skipped['past_n'] == 80
    assert '47% 미만' in skipped['reasons'][0]
    wide = decide(VOTES, {}, {}, cold, WIDE)
    assert wide['skip'] is False and wide['bucket'] == 'wide'


def test_returns_when_same_bucket_reaches_half():
    mixed = _rows(40, 0.0, 0.02) + _rows(40, 1.0, 0.02)
    assert decide(VOTES, {}, {}, mixed, CLOSE)['skip'] is False
    assert decide(VOTES, {}, {}, mixed, CLOSE)['past_rate'] == 0.5


def test_simulated_rounds_are_not_counted():
    live = _rows(80, 0.40, 0.02)
    sim = [{'method_gap': 0.02, 'hit': True, 'skip': False, 'sim': True}] * 80
    skipped = decide(VOTES, {}, {}, live + sim, CLOSE)
    assert skipped['skip'] is True and skipped['past_n'] == 80


def test_wide_bucket_is_counted_separately():
    cold_wide = _rows(80, 0.40, 0.15)
    assert decide(VOTES, {}, {}, cold_wide, WIDE)['skip'] is True
    assert decide(VOTES, {}, {}, cold_wide, CLOSE)['skip'] is False


if __name__ == '__main__':
    for name, fn in list(globals().items()):
        if name.startswith('test_'):
            fn()
            print('통과', name)
