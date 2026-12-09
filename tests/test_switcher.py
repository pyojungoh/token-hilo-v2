"""실행: python -m pytest tests  (또는 python tests/test_switcher.py)"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from services.prediction.ensemble import combine  # noqa: E402
from services.prediction.switcher import candidates, choose  # noqa: E402


def _past(results, method='adaptive'):
    """results: 지금 방식 adaptive 의 적중 여부 목록. follow 는 늘 맞음."""
    out = []
    for hit in results:
        actual = 'RED'
        cands = candidates('RED' if hit else 'BLACK', 'BLACK', None, 'RED')
        out.append({'actual': actual, 'methods': cands, 'final_method': method})
    return out


def test_keeps_method_when_winning():
    past = [{'actual': 'RED', 'methods': candidates('RED', 'RED', 'RED', 'RED'), 'final_method': 'adaptive'}] * 10
    f = choose(candidates('BLACK', 'RED', 'RED', 'RED'), past)
    assert f['method'] == 'adaptive' and '유지' in f['reason']


def test_switches_after_lose_streak(monkeypatch):
    import services.prediction.switcher as sw
    monkeypatch.setattr(sw, 'SWITCH_METHODS', ('adaptive', 'best_single', 'follow', 'ml'))
    f = choose(candidates('RED', 'BLACK', None, 'RED'), _past([True] * 5 + [False] * 3))
    assert f['method'] != 'adaptive' and '연패' in f['reason']


def test_does_not_switch_to_own_opposite(monkeypatch):
    # 종합이 3연패라 종합반대가 더 맞아 보여도, 그 반대로는 갈아타지 않는다.
    import services.prediction.switcher as sw
    monkeypatch.setattr(sw, 'SWITCH_METHODS', ('adaptive', 'adaptive_rev', 'best_single', 'ml'))
    past = []
    for _ in range(3):
        cands = candidates('BLACK', 'BLACK', 'BLACK', 'BLACK')
        past.append({'actual': 'RED', 'methods': cands, 'final_method': 'adaptive'})
    f = choose(candidates('BLACK', 'BLACK', 'BLACK', 'BLACK'), past)
    assert f['method'] != 'adaptive_rev'


def test_majority_never_chosen():
    # 다수결만 늘 맞아도 메인 방식으로 고르지 않는다
    past = [{'actual': 'RED', 'methods': candidates('BLACK', 'RED', 'BLACK', 'BLACK'), 'final_method': 'adaptive'}] * 10
    f = choose(candidates('BLACK', 'RED', 'BLACK', 'BLACK'), past)
    assert f['method'] not in ('majority', 'majority_rev')
    assert f['scores']['majority']['p'] > 0.7     # 성적은 계속 계산


def test_inverts_always_wrong_analyzer(monkeypatch):
    import services.prediction.ensemble as ens
    monkeypatch.setattr(ens, 'ENS_INVERT', 1)
    past = [{'state': 'pong', 'actual': 'RED', 'votes': {'w': 'BLACK'}} for _ in range(40)]
    r = combine([{'name': 'w', 'color': 'BLACK'}], 'pong', past, 'BLACK')
    assert r['pick'] == 'RED' and r['used'][0]['inverted'] is True


if __name__ == '__main__':
    for name, fn in list(globals().items()):
        if name.startswith('test_'):
            fn()
            print('통과', name)
