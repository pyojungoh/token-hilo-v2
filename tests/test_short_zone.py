"""[사용자 요청 2026-12-28] 짧은 줄 구간."""
from services.prediction import short_zone as sz


def test_zone_detect():
    acts = 'RRRBBRRBRBBRRRBBBRBRRBBRBRRRBB'   # 30장, 최장 3
    assert sz.zone(acts, 30, 5) == (True, 3)
    assert sz.zone(acts[:-5] + 'RRRRR', 30, 5) == (False, 5)
    assert sz.zone('RB' * 5, 30, 5)[0] is False   # 블록 모자라면 구간 아님


def _ox(cells):
    return {'acts': 'RRRBBRRBRBBRRRBBBRBRRBBRBRRRBB',
            'history': {f'daily{i}': {'cells': c} for i, c in enumerate(cells, 1)}}


def test_best_rig_follow_and_tie():
    ox = _ox([['O'] * 10, ['O'] * 14 + ['X'] * 6, ['X'] * 20, ['-'] * 20, ['O'] * 5])
    cur = {'daily2': 'BLACK', 'daily_mix': 'RED', 'daily_mix_recv': 'BLACK'}
    r = sz.check(ox, cur, 30, 5, 1)
    assert r['pick'] == 'BLACK' and r['rig'] == 'daily2' and '1등 채굴기 2번(14/20)' in r['why']
    ox2 = _ox([['O'] * 10, ['O'] * 10, ['X'] * 20, [], []])
    assert sz.check(ox2, cur, 30, 5, 1)['pick'] is None   # 동점이면 쉼
    assert sz.check(ox, cur, 30, 5, 0)['pick'] is None    # 쉼 모드
    assert sz.check(ox, cur, 30, 5, 2)['pick'] == 'BLACK'  # 역방향만
    ox3 = dict(ox, acts=ox['acts'][:-5] + 'RRRRR')
    assert sz.check(ox3, cur, 30, 5, 1) is None           # 긴 줄 있으면 구간 아님


def test_best_rig_losing_streak_skip():
    # [2026-12-28 사용자] 1등이 최근 2연패 중이면 안 따라감
    ox = _ox([['O'] * 10, ['O'] * 14 + ['X'] * 4 + ['-', 'X'], ['X'] * 20, [], []])
    cur = {'daily2': 'BLACK', 'daily_mix': 'RED'}
    r = sz.check(ox, cur, 30, 5, 1, lose=2)
    assert r['pick'] is None and '2연패 중' in r['why']
    assert sz.check(ox, cur, 30, 5, 1, lose=0)['pick'] == 'BLACK'      # 끔
    assert sz.check(ox, cur, 30, 5, 1, lose=6)['pick'] == 'BLACK'      # 6연패까진 아님
    ox2 = _ox([['O'] * 10, ['O'] * 14 + ['X'] * 5 + ['O'], ['X'] * 20, [], []])
    assert sz.check(ox2, cur, 30, 5, 1, lose=2)['pick'] == 'BLACK'     # 직전 성공이면 따라감
    assert sz.losing(['X', 'X'], 2) and not sz.losing(['X', 'O'], 1) and not sz.losing([], 2)
