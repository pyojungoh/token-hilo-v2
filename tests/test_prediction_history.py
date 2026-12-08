"""실행: python -m pytest tests  (또는 python tests/test_prediction_history.py)"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from services.prediction.history import build_rows, page  # noqa: E402


def _rec(gid, pick, actual, sim=False, votes=None):
    if actual is None:
        hit = None
    elif actual == 'JOKER':
        hit = False
    else:
        hit = pick == actual
    return {'gameID': gid, 'pick': pick, 'actual': actual, 'hit': hit, 'sim': sim, 'votes': votes or []}


def test_rows_streak_and_order():
    recs = [_rec(1, 'RED', 'RED'), _rec(2, 'RED', 'RED'), _rec(3, 'RED', 'JOKER'),
            _rec(4, 'BLACK', 'RED'), _rec(5, 'RED', None)]
    rows = build_rows(recs)
    assert [r['gameID'] for r in rows] == [5, 4, 3, 2, 1]
    assert rows[3]['streak'] == {'kind': 'win', 'length': 2}
    assert rows[2]['streak'] == {'kind': 'lose', 'length': 1}  # 조커 = 패
    assert rows[1]['streak'] == {'kind': 'lose', 'length': 2}
    assert rows[0]['actual'] is None and rows[0]['streak'] is None


def test_joker_without_stored_hit_still_counts_as_loss():
    rec = {'gameID': 1, 'pick': 'RED', 'actual': 'JOKER', 'hit': None, 'votes': []}
    row = build_rows([rec])[0]
    assert row['hit'] is False
    assert row['streak'] == {'kind': 'lose', 'length': 1}


def test_tally_ignores_late_votes_and_vote_hits():
    votes = [{'name': 'a', 'color': 'RED'}, {'name': 'b', 'color': 'BLACK'},
             {'name': 'c', 'color': 'BLACK', 'late': True}, {'name': 'd', 'color': None}]
    row = build_rows([_rec(1, 'RED', 'BLACK', votes=votes)])[0]
    assert row['tally'] == {'RED': 1, 'BLACK': 1}
    assert [v['hit'] for v in row['votes']] == [False, True, True, None]


def test_situation_column_uses_agreed_pong_color():
    votes = [{'name': 'height_phase', 'color': 'RED'}, {'name': 'run_impact', 'color': 'RED'}]
    rec = _rec(1, 'BLACK', 'RED', votes=votes)
    rec['state'] = 'pong'
    row = build_rows([rec])[0]
    assert row['situation'] == 'RED'
    assert '퐁당' in row['situation_why']


def test_llm_pick_included():
    rec = _rec(1, 'RED', 'BLACK')
    rec['llm'] = {'pick': 'BLACK'}
    assert build_rows([rec])[0]['llm'] == 'BLACK'
    assert build_rows([_rec(2, 'RED', 'RED')])[0]['llm'] is None


def test_page_before_and_live_only():
    rows = build_rows([_rec(g, 'RED', 'RED', sim=g < 4) for g in range(1, 7)])
    assert [r['gameID'] for r in page(rows, before=5, limit=2)['rows']] == [4, 3]
    assert page(rows, before=5, limit=2)['has_more'] is True
    assert [r['gameID'] for r in page(rows, live_only=True)['rows']] == [6, 5, 4]


if __name__ == '__main__':
    for name, fn in list(globals().items()):
        if name.startswith('test_'):
            fn()
            print('통과', name)
