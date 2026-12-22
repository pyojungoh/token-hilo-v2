"""[사용자 요청] 복사 분석기(감시용)"""
from services.prediction import copy_watch as cw


def test_same_length_lines():
    # 3장 줄 · 3장 줄 · 지금 1장 → 이어감
    r = cw.read('BRRRBBBR' + 'B' + 'RRR' + 'BBB' + 'R')
    assert r['kind'] == 'same' and r['L'] == 3 and r['pick'] == 'RED'
    # 지금 3장째 → 끊김
    r = cw.read('BRRRBBBR' + 'B' + 'RRR' + 'BBB' + 'RRR')
    assert r['pick'] == 'BLACK'
    # 지금 4장째(이미 넘음) → 픽 없음
    assert cw.read('BRRRBBBRB' + 'RRR' + 'BBB' + 'RRRR')['pick'] is None


def test_counts_repeats_and_chunk():
    r = cw.read('RB' + 'RR' + 'BB' + 'RR' + 'B')
    assert r['kind'] == 'same' and r['k'] == 3
    r = cw.read('BRRRB' + 'RR' + 'B' + 'RR' + 'B' + 'R')
    assert r['kind'] == 'chunk' and r['L'] == 2 and r['pick'] == 'RED'
    assert cw.read('RBRBRBRB')['pick'] is None      # 퐁당은 복사로 안 봄


def test_stats_by_day():
    rows = [{'t': 1797900000, 'actual': 'RED', 'copy': {'kind': 'same', 'L': 3, 'pick': 'RED'}},
            {'t': 1797900020, 'actual': 'BLACK', 'copy': {'kind': 'same', 'L': 3, 'pick': 'RED'}},
            {'t': 1797900040, 'actual': 'BLACK', 'copy': {'kind': 'chunk', 'L': 2, 'pick': 'RED'}},
            {'t': 1797900060, 'actual': 'RED', 'copy': None}]
    d = list(cw.stats(rows).values())[0]
    assert d['all'] == {'n': 3, 'w': 1, 'rate': 33.3, 'max_lose': 2}
    assert d['same']['n'] == 2 and d['chunk']['n'] == 1 and d['same3']['w'] == 1
