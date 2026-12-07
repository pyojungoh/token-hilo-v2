"""패턴 검증: 최근 시험 구간의 각 칸을, 그 칸 직전 window 회차의 기호만으로 예측해 실제와 비교한다.
기준(baseline) = 같은 학습 구간에서 가장 많이 나온 기호를 그냥 찍었을 때."""
from collections import Counter

from services.analysis.patterns.miner import predict


def backtest(seq, latest_gid, window, test_rounds, max_k, min_support):
    """seq: [(회차, 기호)] 오름차순."""
    tested = hits = base_hits = 0
    by_pick = Counter()
    for j, (gid, sym) in enumerate(seq):
        if gid <= latest_gid - test_rounds:
            continue
        train = [s for g, s in seq[:j] if g > gid - window]
        if not train:
            continue
        pred = predict(train, max_k, min_support)
        if pred is None:
            continue
        tested += 1
        by_pick[pred['pick']] += 1
        if pred['pick'] == sym:
            hits += 1
        if Counter(train).most_common(1)[0][0] == sym:
            base_hits += 1
    return {
        'tested': tested,
        'hits': hits,
        'rate': round(hits / tested, 3) if tested else None,
        'baseline_rate': round(base_hits / tested, 3) if tested else None,
        'picks': dict(by_pick),
    }
