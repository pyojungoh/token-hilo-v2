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


# [2027-01-01 사용자 "JJ 나 55 뒤엔 1판 쉬자"] HL 14-4번
def test_hl_rep_pair_only_5_and_j(monkeypatch):
    from services import practice, practice_engine as eng
    from services import game_state
    pz = eng.PRESETS['hilo_cap4_jk3_rep']
    assert pz['rep_nums'] == [5, 11] and pz['jk_rest'] == 3 and pz['cap'] == 4 and pz['fixed_no'] == '14-4'
    assert len('HL조커쉼+55·JJ쉼(14-4)') <= 20
    cards = {}
    monkeypatch.setattr(game_state.state, 'card', lambda g: cards.get(g))
    cards.update({98: {'number': 5}, 99: {'number': 5}})
    assert practice._rep_pair(100, [5, 11]) is True
    cards.update({98: {'number': 11}, 99: {'number': 11}})
    assert practice._rep_pair(100, [5, 11]) is True
    cards.update({98: {'number': 4}, 99: {'number': 4}})
    assert practice._rep_pair(100, [5, 11]) is False          # 4·4 는 안 쉼
    cards.update({98: {'number': 5}, 99: {'number': 11}})
    assert practice._rep_pair(100, [5, 11]) is False          # 다른 숫자
    cards.update({98: {'number': 5, 'joker': True}, 99: {'number': 5}})
    assert practice._rep_pair(100, [5, 11]) is False          # 조커 낀 건 아님
    cards.update({97: {'number': 5}, 98: {'number': 5}, 99: {'number': 3}})
    assert practice._rep_pair(100, [5, 11]) is False          # 한 판만 쉼(두 판째는 걸음)
