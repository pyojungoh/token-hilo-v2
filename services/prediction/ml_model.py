"""AI 모델: 분석기 투표 + 지금 상황을 입력으로 '직전 카드 색이 이어질지'를 학습하는 로지스틱 회귀.
- 입력은 직전 색 기준: 분석기가 직전과 같은 색이면 +1, 반대면 -1, 보류면 0. 상황(퐁당 중 등)은 해당하면 1.
  → 빨강/검정이 아니라 '이어짐/바뀜'을 배우므로 같은 데이터로 두 배 효율.
- 대상 회차 직전 기록(최대 ML_WINDOW)만으로 매번 다시 학습 (미래 정보 없음). 최근 기록이 마지막에 학습돼 더 크게 반영된다.
- L2 로 가중치를 0 쪽으로 당겨, 표본이 적을 때 우연한 패턴을 외우지 않게 한다.
past 항목: {'state', 'actual', 'votes': {분석기: 색}, 'last_color'} (오래된 → 최신)."""
import math

from config import ML_EPOCHS, ML_L2, ML_LR, ML_MIN_TRAIN, ML_TOP_FEATURES, ML_WINDOW
from services.prediction.context import opposite
from services.prediction.situation import STATES


def feature_names(analyzers):
    return ['bias'] + [f'vote:{n}' for n in analyzers] + [f'state:{s}' for s in STATES]


def _features(votes, state, last_color, analyzers):
    x = [1.0]
    for n in analyzers:
        c = votes.get(n)
        x.append(0.0 if not c else (1.0 if c == last_color else -1.0))
    x.extend(1.0 if state == s else 0.0 for s in STATES)
    return x


def _sigmoid(z):
    return 1 / (1 + math.exp(-max(-30.0, min(30.0, z))))


def fit(past, analyzers):
    rows = [(_features(r['votes'], r.get('state'), r['last_color'], analyzers), 1.0 if r['actual'] == r['last_color'] else 0.0)
            for r in past[-ML_WINDOW:] if r.get('last_color') in ('RED', 'BLACK')]
    if len(rows) < ML_MIN_TRAIN:
        return None, len(rows)
    w = [0.0] * len(rows[0][0])
    for epoch in range(ML_EPOCHS):
        lr = ML_LR / (1 + epoch)
        for x, y in rows:
            g = _sigmoid(sum(a * b for a, b in zip(w, x))) - y
            for j, xj in enumerate(x):
                w[j] -= lr * (g * xj + (ML_L2 * w[j] if j else 0.0))
    return w, len(rows)


def predict(votes, state, last_color, past, analyzers):
    """→ {'pick', 'p_same', 'n', 'top': [{'name', 'weight', 'value'}]} 또는 None."""
    if last_color not in ('RED', 'BLACK'):
        return None
    w, n = fit(past, analyzers)
    if w is None:
        return {'pick': None, 'p_same': None, 'n': n, 'top': []}
    x = _features(votes, state, last_color, analyzers)
    p = _sigmoid(sum(a * b for a, b in zip(w, x)))
    names = feature_names(analyzers)
    contrib = sorted(((names[j], w[j], x[j]) for j in range(1, len(w)) if x[j]), key=lambda t: -abs(t[1] * t[2]))
    return {'pick': last_color if p >= 0.5 else opposite(last_color), 'p_same': round(p, 4), 'n': n,
            'top': [{'name': nm, 'weight': round(wt, 4), 'value': v} for nm, wt, v in contrib[:ML_TOP_FEATURES]]}
