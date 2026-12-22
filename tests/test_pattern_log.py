"""회차 그림 수집 · 나쁜 그림(둘 다 죽음 / 화살표 왔다 갔다) 저장"""
import json
import sys
import types

from services.prediction import pattern_log as pl


def _setup(tmp_path, monkeypatch):
    monkeypatch.setattr(pl, 'ROUNDS_FILE', str(tmp_path / 'r.jsonl'))
    monkeypatch.setattr(pl, 'EVENTS_FILE', str(tmp_path / 'e.jsonl'))
    pl._cur.update(gid=None, snap=None)
    pl._recent.clear()
    pl._last_event.clear()
    bl = types.ModuleType('services.bet_log')
    bl.placed = lambda g: 'RED' if g % 2 else None
    monkeypatch.setitem(sys.modules, 'services.bet_log', bl)
    import services
    monkeypatch.setattr(services, 'bet_log', bl, raising=False)


def _ox(gids, acts, plain):
    return {'gids': gids, 'acts': acts, 'daily_mode': 'normal', 'mood': {'combo_w': 0.4, 'combo_100r': 0.5},
            'history': {'mix_plain': {'cells': plain}}, 'daily_meta': [{'label': 'a'}]}


def test_round_saved_when_next_round_starts(tmp_path, monkeypatch):
    _setup(tmp_path, monkeypatch)
    pl.note(101, _ox([100], 'R', []), {'daily_mix': 'RED', 'daily_recv_on': False})
    assert pl.rounds() == []
    pl.note(102, _ox([100, 101], 'RB', []), {'daily_mix': 'BLACK', 'daily_recv_on': True})
    rows = pl.rounds()
    assert len(rows) == 1 and rows[0]['gid'] == 101 and rows[0]['actual'] == 'BLACK' and rows[0]['bet'] == 'RED'


def test_both_die_event(tmp_path, monkeypatch):
    _setup(tmp_path, monkeypatch)
    plain = list('XXXXXXO' + 'OOOOOOX' * 4 + 'OXOXOXOXOX')
    gids = list(range(1, 62))
    pl.note(60, _ox(gids[:59], 'R' * 59, plain), {'daily_mix': 'RED'})
    pl.note(61, _ox(gids[:60], 'R' * 60, plain), {'daily_mix': 'RED'})
    ev = pl.events()
    assert ev and ev[0]['kind'] == 'both_die'


def test_arrow_whipsaw_event(tmp_path, monkeypatch):
    _setup(tmp_path, monkeypatch)
    for i, rv in enumerate([False, True, False, True, False, True]):
        g = 200 + i
        pl.note(g, _ox(list(range(150, g)), 'R' * (g - 150), []), {'daily_mix': 'RED', 'daily_recv_on': rv})
    kinds = [e['kind'] for e in pl.events()]
    assert 'arrow_whipsaw' in kinds


def test_snapshot_locked_after_close(tmp_path, monkeypatch):
    import services.prediction.pattern_log as pl2
    monkeypatch.setattr(pl2, 'ROUNDS_FILE', tmp_path / 'r.jsonl', raising=False)
    pl2._cur.update(gid=None, snap=None)
    pl2.note(300, {'gids': [], 'acts': ''}, {'daily_mix': 'RED'})
    pl2.note(300, {'gids': [], 'acts': ''}, {'daily_mix': 'BLACK'}, closed=True)
    assert pl2._cur['snap']['pick'] == 'RED'
