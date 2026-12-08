"""길게-짧게 반복, 오늘의 낮은 2장 덩어리, 줄만 이어지는 덩어리, 최근 끊김.
줄만 이어지는 덩어리에서 지금 줄이 이미 길면 끊김을 기다리지 않고 지금 색을 유지한다.
끝난 줄 4개가 긴 길이와 짧은 길이를 번갈아 내면, 다음 길이까지 그 색을 따라가고 채워지면 바꾼다.
그 반복이 없으면, 최근 줄이 보통 끊기는 길이 전에는 줄을 따라가고 그 길이에 닿으면 바꾼다.
끊기는 길이는 최근 50판의 끝난 줄로 잡고, 최근 줄일수록 더 무겁게 센다.
cards 는 대상 회차 직전, 오래된 → 최신."""
from collections import defaultdict
from datetime import datetime, timedelta, timezone

from config import (
    DEFAULT_ROUND_SEC, KST_OFFSET_HOURS, WAVE_BREAK_MIN_N, WAVE_BREAK_WEIGHT, WAVE_BREAK_WINDOW,
    WAVE_CHUNK, WAVE_CHUNK_NEED, WAVE_HOLD_FROM, WAVE_HOLD_RUNS, WAVE_MIN_LINE, WAVE_NEAR, WAVE_READS,
)
from services.analysis.flows import color_flow
from services.analysis.segments import runs

KST = timezone(timedelta(hours=KST_OFFSET_HOURS))
KO = {'RED': '빨강', 'BLACK': '검정'}
_SLOT = (24 * 60) // WAVE_READS
_PLAIN = {'pick': None, 'why': '', 'break_at': None, 'near': [], 'chunk': False}


def _opposite(color):
    return 'BLACK' if color == 'RED' else 'RED'


def _slot_start(now):
    local = datetime.fromtimestamp(now, KST)
    minutes = local.hour * 60 + local.minute
    start = (minutes // _SLOT) * _SLOT
    return local.replace(hour=start // 60, minute=start % 60, second=0, microsecond=0)


def _stamp(cards, now):
    """카드마다 추정 시각. 기록에 시각이 없으면 마지막 카드에서 회차 간격으로 되돌린다."""
    if not cards:
        return {}
    last = cards[-1]['gameID']
    out = {}
    for card in cards:
        gid = card['gameID']
        out[gid] = card.get('at') or now - (last - gid) * DEFAULT_ROUND_SEC
    return out


def _weighted_mode(lengths, weights):
    if not lengths:
        return None
    score = defaultdict(float)
    for length, weight in zip(lengths, weights):
        score[length] += weight
    best = max(score.values())
    tops = sorted(n for n, s in score.items() if s == best)
    if len(tops) == 1:
        return tops[0]
    pairs = sorted(zip(lengths, weights), key=lambda x: x[0])
    total = sum(weights)
    acc = 0.0
    for length, weight in pairs:
        acc += weight
        if acc >= total / 2:
            return length
    return pairs[-1][0]


def _recent_break(cards):
    """최근 WAVE_BREAK_WINDOW 장 안의 끝난 줄(WAVE_MIN_LINE 이상). 최근일수록 무겁게 최빈."""
    if not cards:
        return None
    window = cards[-WAVE_BREAK_WINDOW:]
    rs = runs(color_flow(window))
    if len(rs) < 2:
        return None
    lengths = [run['length'] for run in rs[:-1] if run['length'] >= WAVE_MIN_LINE]
    if len(lengths) < WAVE_BREAK_MIN_N:
        return None
    weights = [WAVE_BREAK_WEIGHT ** i for i in range(len(lengths))]
    return _weighted_mode(lengths, weights)


def _near(done):
    return [run['length'] for run in done[-WAVE_NEAR:]][::-1]


def _today_chunk(done, stamps, now):
    """오늘 끝난 줄이 낮은 길이로 이어진 개수. 날짜가 바뀌거나 길이가 달라지면 멈춘다."""
    today = datetime.fromtimestamp(now, KST).date()
    n = 0
    for run in reversed(done):
        ts = stamps.get(run['end'], now)
        if datetime.fromtimestamp(ts, KST).date() != today or run['length'] != WAVE_CHUNK:
            break
        n += 1
    return n


def _holding(done, cur):
    """퐁당 없이 줄만 이어지는 덩어리이고, 지금 줄이 이미 길어졌는지."""
    if len(done) < WAVE_HOLD_RUNS or cur['length'] < WAVE_HOLD_FROM:
        return False
    return all(run['length'] >= 2 for run in done[-WAVE_HOLD_RUNS:])


def _pattern(done, cur):
    """A-B-A-B 이고 A와 B가 다르면 다음은 A. 지금 길이가 A보다 짧으면 따라가고, A면 바꾼다."""
    if len(done) < 4:
        return None
    a, b, c, d = [run['length'] for run in done[-4:]]
    if not (a == c and b == d and a != b):
        return None
    if cur['length'] < a:
        return cur['value'], a
    if cur['length'] == a:
        return _opposite(cur['value']), a
    return None


def read(cards, now):
    """→ {pick, why, break_at, near}. pick 이 있으면 그 색을 메인 픽에 쓴다."""
    flow = color_flow(cards or [])
    rs = runs(flow)
    if len(rs) < 2:
        return dict(_PLAIN)
    done, cur = rs[:-1], rs[-1]
    stamps = _stamp(cards, now)
    break_at = _recent_break(cards)
    near = _near(done)
    if _today_chunk(done, stamps, now) >= WAVE_CHUNK_NEED and cur['length'] <= WAVE_CHUNK:
        color = cur['value'] if cur['length'] < WAVE_CHUNK else _opposite(cur['value'])
        why = _chunk_why(cur, color, near)
        return {'pick': color, 'why': why, 'break_at': break_at, 'near': near, 'chunk': True}
    if _holding(done, cur):
        heights = '·'.join(str(n) for n in near) or '-'
        recent = f"최근 {WAVE_BREAK_WINDOW}판은 {break_at}장에서 많이 끊기지만, " if break_at else ''
        why = (f"줄만 이어지는 덩어리. {recent}지금 {KO[cur['value']]} {cur['length']}개째라 "
               f"끊지 않고 따라감. 주변 줄 {heights} → {KO[cur['value']]}")
        return {'pick': cur['value'], 'why': why, 'break_at': break_at, 'near': near, 'chunk': True}
    found = _pattern(done, cur)
    if found:
        color, length = found
        why = _why(cur, color, near, break_at, length)
        return {'pick': color, 'why': why, 'break_at': break_at, 'near': near, 'chunk': False}
    if cur['length'] >= 2 and break_at:
        color = cur['value'] if cur['length'] < break_at else _opposite(cur['value'])
        why = _why(cur, color, near, break_at, None)
        return {'pick': color, 'why': why, 'break_at': break_at, 'near': near, 'chunk': False}
    return {'pick': None, 'why': _why(cur, None, near, break_at, None), 'break_at': break_at, 'near': near, 'chunk': False}


def _chunk_why(cur, color, near):
    heights = '·'.join(str(n) for n in near) or '-'
    now = f"지금 {KO.get(cur['value'], '')} {cur['length']}개째"
    if color == cur['value']:
        head = f"오늘 2장 덩어리. {now}라 2장까지 따라감"
    else:
        head = f"오늘 2장 덩어리. {now}라 2장이 차서 다음 색으로 넘어감"
    return f"{head}. 주변 줄 {heights} → {KO[color]}"


def _why(cur, color, near, break_at, pattern_len):
    heights = '·'.join(str(n) for n in near) or '-'
    now = f"지금 {KO.get(cur['value'], '')} {cur['length']}개째"
    recent = (f"최근 {WAVE_BREAK_WINDOW}판은 {break_at}장에서 많이 끊김"
              if break_at else f'최근 {WAVE_BREAK_WINDOW}판 끊김은 아직 모름')
    if pattern_len and color == cur['value']:
        head = f"길게·짧게 {pattern_len}장 반복. {now}라 {pattern_len}장까지 따라감"
    elif pattern_len:
        head = f"길게·짧게 {pattern_len}장 반복. {now}라 그 길이가 차서 색을 바꿈"
    elif color == cur['value']:
        head = f"{now}라 {break_at}장이 되기 전에는 줄을 따라감"
    elif color:
        head = f"{now}라 {break_at}장에 닿아 색을 바꿈"
    else:
        head = now
    text = f"{head}. 주변 줄 {heights}. {recent}"
    if color:
        text += f" → {KO[color]}"
    return text
