"""실행: python -m pytest tests  (또는 python tests/test_main_confidence.py)"""
import os
import random
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from services.prediction.main_confidence import grade, signals  # noqa: E402


def _past(n=200):
    rnd = random.Random(1)
    out = []
    for _ in range(n):
        sig = {'conf': rnd.uniform(0.3, 0.9), 'cands': rnd.randint(0, 6), 'used': rnd.randint(0, 8)}
        out.append({'conf_signals': sig, 'conf_score': rnd.random()})
    return out


def test_signals_align_with_main_pick():
    rec = {'adaptive': {'pick': 'RED', 'prob': 0.7, 'used': [1, 2, 3]},
           'candidates': {'adaptive': 'RED', 'majority': 'BLACK', 'follow': 'BLACK', 'adaptive_rev': 'BLACK'}}
    assert signals(rec, 'BLACK') == {'conf': 0.3, 'cands': 2, 'used': 3}


def test_grade_by_composite_rank():
    past = _past()
    assert grade({'conf': 0.95, 'cands': 6, 'used': 9}, past)['grade'] == '강'
    assert grade({'conf': 0.2, 'cands': 0, 'used': 0}, past)['grade'] == '약'
    assert grade({'conf': 0.9, 'cands': 6, 'used': 9}, past[:10])['grade'] == '약'


if __name__ == '__main__':
    for name, fn in list(globals().items()):
        if name.startswith('test_'):
            fn()
            print('통과', name)
