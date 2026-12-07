"""실행: python tests/test_skip.py"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from services.prediction.skip import decide  # noqa: E402

ADAPTIVE = {'fallback': False}
STRONG = {'top': 0.1}
WEAK = {'top': 0.9}
VOTES = [{'name': str(i), 'color': 'RED'} for i in range(10)]
ABSTAIN = [{'name': str(i), 'color': None if i < 6 else 'RED'} for i in range(10)]


def _past(skips):
    return [{'skip': s} for s in skips]


def _orch(rates, pick='RED'):
    seats = [{'color': pick, 'rate': r, 'title': '색 줄'} for r in rates]
    seats.append({'color': 'BLACK' if pick == 'RED' else 'RED', 'rate': 0.9, 'title': '반대'})
    return {'pick': pick, 'seats': seats}


def test_plays_when_signal_was_called_weak():
    """확신 하위·보류 과다는 더 이상 쉼이 아니다."""
    assert decide(VOTES, ADAPTIVE, WEAK, _past([False] * 20))['skip'] is False
    assert decide(ABSTAIN, ADAPTIVE, STRONG, _past([False] * 20))['skip'] is False
    assert decide(VOTES, {'fallback': True}, STRONG, _past([False] * 20))['skip'] is False


def test_skips_once_after_two_losses():
    past = [{'hit': True, 'skip': False}] * 5 + [{'hit': False, 'skip': False}, {'hit': False, 'skip': False}]
    r = decide(VOTES, ADAPTIVE, STRONG, past)
    assert r['skip'] is True and '2연패' in r['reasons'][0]
    after = past + [{'hit': None, 'skip': True}]
    assert decide(VOTES, ADAPTIVE, STRONG, after)['skip'] is False


def test_skips_only_in_hot_band():
    hot = decide(VOTES, ADAPTIVE, STRONG, _past([False] * 20), _orch([0.59, 0.60]))
    assert hot['skip'] is True and '58~62%' in hot['reasons'][0]
    assert decide(VOTES, ADAPTIVE, STRONG, _past([False] * 20), _orch([0.53, 0.54]))['skip'] is False
    assert decide(VOTES, ADAPTIVE, STRONG, _past([False] * 20), _orch([0.63, 0.70]))['skip'] is False
    assert decide(VOTES, ADAPTIVE, STRONG, _past([False] * 20), {'pick': None, 'seats': []})['skip'] is False


def test_late_votes_not_counted_as_abstain():
    votes = VOTES + [{'name': f'x{i}', 'color': None, 'late': True} for i in range(20)]
    r = decide(votes, ADAPTIVE, STRONG, _past([False] * 20))
    assert r['skip'] is False and r['abstain'] == 0


def test_caps_streak_and_share():
    orch = _orch([0.59, 0.60])
    r = decide(VOTES, ADAPTIVE, STRONG, _past([False] * 18 + [True, True]), orch)
    assert r['skip'] is False and '연속' in r['note']
    r = decide(VOTES, ADAPTIVE, STRONG, _past([True, False] * 9 + [False] * 2), orch)  # 20회 중 9회(45%)
    assert r['skip'] is False and '최근' in r['note']


if __name__ == '__main__':
    for name, fn in list(globals().items()):
        if name.startswith('test_'):
            fn()
            print('통과', name)
