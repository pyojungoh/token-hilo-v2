"""실행: python -m pytest tests  (또는 python tests/test_patterns.py)"""
import os
import random
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from services.analysis.patterns.backtest import backtest  # noqa: E402
from services.analysis.patterns.miner import periodicity, predict, rules  # noqa: E402
from services.analysis.patterns.sequences import build_sequences  # noqa: E402


def test_alternating_found():
    syms = list('RB' * 20)
    p1 = periodicity(syms, 3)[0]
    assert p1['p'] == 1 and p1['agree'] == 0 and p1['diff'] < 0
    assert predict(syms, 3, 4)['pick'] == 'R'          # 끝이 B → 다음 R
    assert rules(syms, 1, 4, 0.9, 5)[0]['conf'] == 1.0


def test_backtest_beats_baseline_on_pattern():
    seq = list(enumerate('RRBB' * 60, start=1))       # 2개씩 반복
    bt = backtest(seq, 240, 100, 100, 4, 4)
    assert bt['tested'] == 100 and bt['rate'] == 1.0 and bt['baseline_rate'] < 0.7


def test_backtest_random_has_no_edge():
    rnd = random.Random(7)
    seq = [(i, rnd.choice('RB')) for i in range(1, 401)]
    bt = backtest(seq, 400, 100, 200, 4, 4)
    assert abs(bt['rate'] - 0.5) < 0.12


def test_sequences_completed_only():
    cards = [{'gameID': i, 'color': c, 'match': None} for i, c in enumerate(
        ['RED', 'RED', 'BLACK', 'RED', 'RED', 'RED', 'BLACK'], start=1)]
    seqs = build_sequences(cards, 4)
    assert [s for _, s in seqs['color']] == list('RRBRRRB')
    assert seqs['color_len'] == [(2, '2'), (3, '1'), (6, '3')]     # 마지막 블랙 1은 진행 중이라 제외
    assert [s for _, s in seqs['color_seg']] == ['줄', '퐁당']       # 마지막 '줄'(레드3)은 아직 안 끝남


if __name__ == '__main__':
    for name, fn in list(globals().items()):
        if name.startswith('test_'):
            fn()
            print('통과', name)
