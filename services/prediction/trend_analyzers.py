"""지금 흐름을 보는 분석기: 15장 색 밸런스, 최근 줄/퐁당 추세, 흐름 로테이션."""
from services.analysis.balance import state_at
from services.analysis.momentum import momentum
from services.analysis.rotation import rotation
from services.prediction.context import COLOR_TEXT, flip_match, match_vote, opposite


def balance_color(ctx):
    cards = ctx.history_cards
    s = state_at([c.get('color') for c in cards], len(cards))
    if not s:
        return None, '기록 부족'
    return s['pick'], s['why']


def line_momentum(ctx):
    m = momentum(ctx.color_flow)
    if not m:
        return None, '기록 부족'
    return m['pick'], m['why']


def rotation_color(ctx):
    r = rotation(ctx.history_flows()[0])
    if not r or not r['pick']:
        return None, r['why'] if r else '기록 부족'
    c = r['value']
    pick = c if r['pick'] == 'same' else opposite(c)
    return pick, f"{COLOR_TEXT[c]} {r['label']}: {r['why']}"


def rotation_match(ctx):
    r = rotation(ctx.history_flows()[1])
    if not r or not r['pick']:
        return None, r['why'] if r else '기록 부족'
    m = r['value'] if r['pick'] == 'same' else flip_match(r['value'])
    return match_vote(ctx, m, f"{r['value']} {r['label']}: {r['why']}")
