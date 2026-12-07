"""실행: python -m pytest tests  (또는 python tests/test_ml_model.py)"""
import os
import random
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from services.prediction.ml_model import predict  # noqa: E402

OPP = {'RED': 'BLACK', 'BLACK': 'RED'}


def _row(rng, signal):
    last = rng.choice(['RED', 'BLACK'])
    vote = rng.choice(['RED', 'BLACK'])
    if signal:
        actual = vote                      # 분석기 a 가 늘 맞음
    else:
        actual = rng.choice(['RED', 'BLACK'])
    return {'state': 'pong', 'actual': actual, 'last_color': last, 'votes': {'a': vote, 'b': rng.choice(['RED', 'BLACK'])}}


def test_learns_real_signal():
    rng = random.Random(1)
    past = [_row(rng, True) for _ in range(200)]
    r = predict({'a': 'BLACK', 'b': 'RED'}, 'pong', 'RED', past, ['a', 'b'])
    assert r['pick'] == 'BLACK' and r['p_same'] < 0.2
    assert r['top'][0]['name'] == 'vote:a'


def test_random_data_stays_near_half():
    rng = random.Random(2)
    past = [_row(rng, False) for _ in range(300)]
    hits = []
    for i in range(100, 300):
        r = predict(past[i]['votes'], 'pong', past[i]['last_color'], past[:i], ['a', 'b'])
        assert 0.3 < r['p_same'] < 0.7       # 무작위면 확신이 크지 않아야 함
        hits.append(r['pick'] == past[i]['actual'])
    assert 0.35 < sum(hits) / len(hits) < 0.65


def test_abstains_with_little_data():
    rng = random.Random(3)
    r = predict({'a': 'RED'}, 'pong', 'RED', [_row(rng, True) for _ in range(10)], ['a', 'b'])
    assert r['pick'] is None and r['n'] == 10


if __name__ == '__main__':
    for name, fn in list(globals().items()):
        if name.startswith('test_'):
            fn()
            print('통과', name)
