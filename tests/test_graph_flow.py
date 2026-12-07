"""실행: python tests/test_graph_flow.py"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from services.graph import attach_matches, flow  # noqa: E402


def _results():
    """1~30회. 10회는 조커. 16~30은 전부 빨강이라 정. 25회(15회 전이 조커)만 정/꺽 없음."""
    cards = []
    for i in range(1, 31):
        joker = i == 10
        cards.append({'gameID': i, 'color': None if joker else 'RED', 'joker': joker})
    return attach_matches(list(reversed(cards)))


def test_joker_bridge_keeps_ids_continuous():
    items = flow(_results(), 100)
    by_g = {it['g']: it for it in items}
    assert by_g[10]['j'] is True and by_g[10]['m'] is None
    assert by_g[25]['j'] is True and by_g[25]['m'] is None
    # 24정, 25(조커 때문에 모름), 26정 이 빠짐없이 이어져 열이 갈라지지 않는다
    assert [by_g[g]['m'] for g in (26, 25, 24)] == [True, None, True]


def test_real_gap_stays_missing():
    cards = [{'gameID': i, 'color': 'RED', 'joker': False} for i in range(1, 40) if i != 20]
    items = flow(attach_matches(list(reversed(cards))), 100)
    assert 20 not in {it['g'] for it in items}


if __name__ == '__main__':
    for name, fn in list(globals().items()):
        if name.startswith('test_'):
            fn()
            print('통과', name)
