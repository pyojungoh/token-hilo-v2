"""실행: python tests/test_balance.py"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from services.analysis.balance import balance, state_at  # noqa: E402
from services.analysis.momentum import momentum  # noqa: E402

C = {'R': 'RED', 'B': 'BLACK', 'J': 'JOKER'}


def cols(s):
    return [C[x] for x in s]


def test_shrinking_red_keeps_black_while_line_is_short():
    # 앞은 빨강이 많다가 검정이 늘었다. 장줄 표본이 적어 되돌아오기 판단은 하지 않는다.
    s = 'RRRRR' + 'RBRBRBRBRB' + 'BBBBB'
    st = state_at(cols(s), len(s))
    assert st['red'] == 5 and st['black'] == 10
    assert st['fade'] == 'RED' and st['lead'] == 'BLACK' and st['pick'] == 'BLACK'
    assert st['due'] is False


def test_even_middle_is_a_flow():
    st = state_at(cols('RB' * 30), len(cols('RB' * 30)))
    assert st['middle'] is True and st['lead'] is None
    assert st['mode'] == 'middle' and st['pick'] in ('RED', 'BLACK')
    assert st['middle_len'] >= 4


def test_joker_not_counted_and_leaving_card():
    s = 'RRRRR' + 'J' + 'BRBRBRBRBRBRBR'
    b = balance([{'color': c} for c in cols(s)])
    assert b['red'] + b['black'] == 14
    assert b['leaving'] == 'JOKER'
    assert b['series'][0] == {'red': b['red'], 'black': b['black']}


def test_long_middle_learns_the_recent_break():
    # 가운데(RB 반복)가 6장 근처에서 검정으로 이탈한 기록이 쌓인 뒤, 지금 가운데 6장째면 검정을 본다.
    spell = 'RB' * 8 + 'BB'
    st = state_at(cols(spell * 6 + 'RB' * 8), len(cols(spell * 6 + 'RB' * 8)))
    assert st['middle'] is True and st['middle_len'] >= 4
    assert st['mode'] == 'middle_break' and st['pick'] == 'BLACK'


def test_long_line_turns_back_when_it_reaches_recent_lengths():
    # 길이 4 장줄이 여러 번 끝난 뒤, 지금 검정 4장째이고 15장도 검정이 많다 → 빨강으로 되돌아온다고 본다.
    s = 'RRRRBBBB' * 8 + 'RR' + 'BBBB'
    st = state_at(cols(s), len(s))
    assert st['run_color'] == 'BLACK' and st['run_len'] == 4
    assert st['lead'] == 'BLACK' and st['due'] is True and st['pick'] == 'RED'


def test_recent_six_outweigh_older_cards_including_the_seventh():
    # 개수는 빨강 9 · 검정 6. 최근 6장이 검정이면 7번째 이후의 빨강보다 무거워 검정으로 기운다.
    s = 'B' * 20 + 'R' * 9 + 'B' * 6
    st = state_at(cols(s), len(s))
    assert st['red'] == 9 and st['black'] == 6
    assert st['lead'] == 'BLACK' and st['pick'] == 'BLACK'
    assert '7번째' in st['why']


def test_momentum():
    flow = list(enumerate(cols('R' * 15 + 'B' * 6)))
    m = momentum(flow)
    assert m['regime'] == 'line' and m['pick'] == 'BLACK'
    flow = list(enumerate(cols('RB' * 11)))
    assert momentum(flow)['regime'] == 'pong'


if __name__ == '__main__':
    for name, fn in list(globals().items()):
        if name.startswith('test_'):
            fn()
            print('통과', name)
