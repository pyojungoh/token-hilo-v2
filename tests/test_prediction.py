"""실행: python -m pytest tests  (또는 python tests/test_prediction.py)"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from services.graph import attach_matches  # noqa: E402
from services.prediction.analyzers import Context, chunk_shape  # noqa: E402
from services.prediction.stats import streaks, summarize  # noqa: E402
from services.prediction.tracker import PredictionTracker  # noqa: E402
from services.prediction.vote import decide  # noqa: E402


class MemoryStore:
    def __init__(self):
        self.saved = []

    def load(self):
        return {}

    def save(self, recs):
        self.saved.extend(recs)


def _v(name, color):
    return {'name': name, 'color': color}


def test_vote_majority_and_tiebreak():
    assert decide([_v('a', 'RED'), _v('b', 'RED'), _v('c', 'BLACK'), _v('d', None)], {}, 'BLACK')[0] == 'RED'
    pick, _, tb = decide([_v('a', 'RED'), _v('b', 'BLACK')], {'a': 0.4, 'b': 0.7}, 'RED')
    assert (pick, tb) == ('BLACK', 'recent_rate')
    assert decide([], {}, 'RED')[0:3:2] == ('RED', 'last_color')


def test_streaks():
    s = streaks([True, True, False, False, False, True])
    assert s == {'current': {'kind': 'win', 'length': 1}, 'max_win': 2, 'max_lose': 3}
    assert summarize([True, False, True, True], 2)['recent_rate'] == 1.0


def test_chunk_shape():
    def ctx(colors):
        cards = [{'gameID': i, 'color': c, 'match': None} for i, c in enumerate(colors, start=1)]
        return Context(len(cards) + 1, cards, None)
    assert chunk_shape(ctx(['RED', 'BLACK', 'RED']))[0] == 'BLACK'                       # 퐁당 → 바뀜
    assert chunk_shape(ctx(['RED', 'RED', 'RED', 'BLACK', 'BLACK']))[0] == 'BLACK'       # 2 < 3 → 이어짐
    assert chunk_shape(ctx(['RED', 'RED', 'BLACK', 'BLACK']))[0] == 'RED'                # 2 ≥ 2 → 바뀜


def _cards(n, start=1000):
    colors = ['RED', 'RED', 'BLACK', 'BLACK']
    cards = [{'gameID': start + i, 'color': colors[i % 4], 'joker': False} for i in range(n)]
    return list(reversed(attach_matches(list(reversed(cards)))))


def test_tracker_predict_then_resolve():
    store = MemoryStore()
    t = PredictionTracker(store)
    cards = _cards(60)
    t.sync(cards)
    p = t.payload()
    assert p['next']['gameID'] == 1060 and p['next']['sim'] is False
    assert p['counts']['sim'] == 30                          # 기록 30회차 이후부터 재현
    assert p['all']['total'] == 30                           # 쉰 회차 포함
    assert p['final']['total'] + p['skipped']['total'] == 30   # 참여 + 쉼
    # 2개씩 반복 흐름이라 적중률이 높아야 한다
    assert p['all']['rate'] >= 0.8
    nxt_pick = p['next']['pick']
    cards.append({**_cards(61)[-1]})
    cards = list(reversed(attach_matches(list(reversed(cards)))))
    t.sync(cards)
    p2 = t.payload()
    assert p2['recent'][0]['gameID'] == 1060 and p2['recent'][0]['sim'] is False
    assert p2['recent'][0]['hit'] == (nxt_pick == cards[-1]['color'])
    assert p2['next']['gameID'] == 1061
    names = {a['name'] for a in p2['analyzers']}
    assert 'color_pattern' in names and all(a['total'] + a['abstain'] == 31 for a in p2['analyzers'])


if __name__ == '__main__':
    for name, fn in list(globals().items()):
        if name.startswith('test_'):
            fn()
            print('통과', name)
