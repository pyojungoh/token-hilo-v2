"""[사용자 요청 2026-12-24] 엇박자 강화 쉼."""
from services.prediction import pattern_log as pl
from services.prediction import whip_cold as wc


def _rows(wins, start=100):
    """wins: [True/False] — 정방향 쪽(recv_on False) 신호가 맞았는지."""
    out = []
    for i, w in enumerate(wins):
        out.append({'gid': start + i, 'mode': 'normal', 'recv_on': False,
                    'normal': 'RED', 'recv': 'BLACK', 'actual': 'RED' if w else 'BLACK'})
    return out


def _set(rows, monkeypatch):
    monkeypatch.setattr(pl, '_recent', list(rows))
    monkeypatch.setattr(pl, '_cur', {'gid': None, 'snap': None})
    monkeypatch.setattr(pl, 'rounds', lambda *a, **k: [])
    monkeypatch.setattr(wc, '_boot', {'rows': None})


def test_rest_when_cold(monkeypatch):
    _set(_rows([False] * 13 + [True] * 7), monkeypatch)
    r = wc.check(120, {}, 20, 7)
    assert r == {'n': 20, 'wins': 7, 'k': 7}


def test_no_rest_when_ok(monkeypatch):
    _set(_rows([False] * 12 + [True] * 8), monkeypatch)
    assert wc.check(120, {}, 20, 7) is None


def test_not_enough(monkeypatch):
    _set(_rows([False] * 10), monkeypatch)
    assert wc.check(110, {}, 20, 7) is None


def test_recv_side_and_skip(monkeypatch):
    rows = _rows([True] * 20)
    for r in rows:
        r['recv_on'] = True          # 역방향 쪽이 고른 쪽 → 전부 실패
    rows[0]['actual'] = 'JOKER'      # 조커는 안 셈
    _set(rows, monkeypatch)
    assert wc.check(120, {}, 19, 7)['wins'] == 0
    assert wc.check(120, {}, 20, 7) is None   # 조커 빼면 19개뿐


def test_current_block_from_acts(monkeypatch):
    rows = _rows([False] * 19)
    _set(rows, monkeypatch)
    cur = {'gid': 119, 'mode': 'normal', 'recv_on': False, 'normal': 'RED', 'recv': 'BLACK'}
    monkeypatch.setattr(pl, '_cur', {'gid': 119, 'snap': cur})
    r = wc.check(120, {'gids': [118, 119], 'acts': 'BB'}, 20, 7)   # 119 결과는 ox 에서
    assert r and r['wins'] == 0
