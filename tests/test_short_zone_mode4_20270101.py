"""[2027-01-01 사용자 "1등 채굴기 색이 없을 땐 역방향이 나오게 하면?"] 짧은 줄 구간 모드 4."""
from services.prediction import short_zone as sz
from services.prediction import rules


def _ox(cells):
    return {'acts': 'RRRBBRRBRBBRRRBBBRBRRBBRBRRRBB',
            'history': {f'daily{i}': {'cells': c} for i, c in enumerate(cells, 1)}}


CELLS = [['O'] * 10, ['O'] * 14 + ['X'] * 6, ['X'] * 20, ['-'] * 20, ['O'] * 5]


def test_mode4_follows_best_when_it_has_pick():
    cur = {'daily2': 'RED', 'daily_mix': 'RED', 'daily_mix_recv': 'BLACK'}
    r = sz.check(_ox(CELLS), cur, 30, 5, 4)
    assert r['pick'] == 'RED' and r['mode'] == 4 and not r.get('fallback')


def test_mode4_falls_back_to_recv_when_best_empty():
    cur = {'daily2': None, 'daily_mix': 'RED', 'daily_mix_recv': 'BLACK'}
    r = sz.check(_ox(CELLS), cur, 30, 5, 4)
    assert r['pick'] == 'BLACK' and r['fallback'] == 'recv' and '역방향으로' in r['why']
    assert sz.check(_ox(CELLS), cur, 30, 5, 1)['pick'] is None      # 모드 1 은 그대로 쉼


def test_mode4_falls_back_on_tie_and_losing():
    cur = {'daily1': 'RED', 'daily2': 'RED', 'daily_mix': 'RED', 'daily_mix_recv': 'BLACK'}
    tie = _ox([['O'] * 10, ['O'] * 10, ['X'] * 20, [], []])
    assert sz.check(tie, cur, 30, 5, 4)['pick'] == 'BLACK'
    r = sz.check(_ox(CELLS), cur, 30, 5, 4, 1)                       # 1등(2번)이 연패 중 → 역방향
    assert r['pick'] == 'BLACK' and r['fallback'] == 'recv'
    assert sz.check(_ox(CELLS), cur, 30, 5, 1, 1)['pick'] is None


def test_mode4_rests_when_recv_also_empty_and_outside_zone():
    cur = {'daily2': None, 'daily_mix': 'RED', 'daily_mix_recv': None}
    r = sz.check(_ox(CELLS), cur, 30, 5, 4)
    assert r['pick'] is None and '쉼' in r['why']
    ox = _ox(CELLS); ox['acts'] = ox['acts'][:-5] + 'RRRRR'
    assert sz.check(ox, cur, 30, 5, 4) is None


def test_rule_allows_mode4_and_engine_maps_it():
    assert rules.NUM_SPEC['short_zone_mode'][2] == 4
    from services import practice_engine2 as e2
    src = open(e2.__file__, encoding='utf-8').read()
    assert "4: 'bestr'" in src
