"""최근 줄/퐁당 추세: 최근 MOMENTUM_WINDOW 번의 색 전환 중 같은 색이 이어진 비율.
높으면 줄 추세(같은 색 따라가기), 낮으면 퐁당 추세(색 바뀜). 전체 기록이 아닌 지금 흐름만 본다.
color_flow: [(gameID, 'RED'|'BLACK')] 오래된 → 최신 (조커 제외)."""
from config import MOMENTUM_HIGH, MOMENTUM_LOW, MOMENTUM_WINDOW
from services.prediction.context import COLOR_TEXT, opposite


def momentum(color_flow):
    cols = [c for _, c in color_flow[-(MOMENTUM_WINDOW + 1):]]
    if len(cols) < MOMENTUM_WINDOW + 1:
        return None
    same = sum(1 for a, b in zip(cols, cols[1:]) if a == b)
    rate = same / MOMENTUM_WINDOW
    last = cols[-1]
    if rate >= MOMENTUM_HIGH:
        regime, pick = 'line', last
    elif rate <= MOMENTUM_LOW:
        regime, pick = 'pong', opposite(last)
    else:
        regime, pick = 'mixed', None
    label = {'line': '줄 추세', 'pong': '퐁당 추세', 'mixed': '섞임'}[regime]
    why = f'최근 {MOMENTUM_WINDOW}번 중 같은 색 이어짐 {same}번({round(rate * 100)}%) → {label}'
    if pick:
        why += f" → {COLOR_TEXT[pick]}"
    return {'same': same, 'window': MOMENTUM_WINDOW, 'rate': round(rate, 4), 'regime': regime, 'label': label,
            'pick': pick, 'why': why}
