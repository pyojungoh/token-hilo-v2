"""오늘 반복된 특정 그림이면 그 색을 낸다.

끝난 줄 4개 이상의 길이만 본다. 짧은 조각은 경우가 너무 많아 쓰지 않는다.
어제와 그 전은 세지 않는다. 오늘 안에서는 같은 오전·오후가 더 무겁다.
색이 반대여도 길이가 같으면 같은 그림이다. 3과 4는 다른 그림이다.
쏠림이 모자라도 오늘 자주 나오는 그림(EXACT_RIDE_PICTURES)이 여러 번째면 지금 색을 낸다. 이때는 초강이 아니다.
cards 는 대상 회차 직전, 오래된 → 최신.
"""
from datetime import datetime, timedelta, timezone

from config import (
    DEFAULT_ROUND_SEC, EXACT_K_MIN, EXACT_RIDE_FROM, EXACT_RIDE_PICTURES, KST_OFFSET_HOURS, PICTURE_K_MAX,
    PICTURE_MIN_N, PICTURE_MIN_RATE, RECENT_W_OTHER_HALF, RECENT_W_SAME_HALF,
)
from services.analysis.flows import color_flow

KST = timezone(timedelta(hours=KST_OFFSET_HOURS))
KO = {'RED': '빨강', 'BLACK': '검정'}
_PLAIN = {'pick': None, 'why': '', 'text': '', 'n': 0, 'ultra': False}


def _opposite(color):
    return 'BLACK' if color == 'RED' else 'RED'


def _runs(flow):
    out = []
    for gid, color in flow:
        if out and out[-1]['color'] == color:
            out[-1]['length'] += 1
            out[-1]['end'] = gid
            out[-1]['gids'].append(gid)
        else:
            out.append({'color': color, 'length': 1, 'start': gid, 'end': gid, 'gids': [gid]})
    return out


def _stamp(cards, now):
    if not cards:
        return {}
    last = cards[-1]['gameID']
    return {c['gameID']: c.get('at') or now - (last - c['gameID']) * DEFAULT_ROUND_SEC for c in cards}


def _weight(ts, now_dt):
    """오늘 그림만 무게가 있다. 같은 오전·오후가 더 무겁다."""
    dt = datetime.fromtimestamp(ts, KST)
    if dt.date() != now_dt.date():
        return 0.0
    return RECENT_W_SAME_HALF if (dt.hour >= 12) == (now_dt.hour >= 12) else RECENT_W_OTHER_HALF


def _label(key, cur_len):
    nums = [cur_len, *reversed(key)]
    if any(n >= 10 for n in nums):
        return '-'.join(str(n) for n in nums)
    return ''.join(str(n) for n in nums)


def read(cards, now):
    """같은 그림이 최소 횟수·쏠림을 넘으면 {pick, why, text, n}. 아니면 pick 은 None."""
    flow = color_flow(cards or [])
    rs = _runs(flow)
    if len(rs) < EXACT_K_MIN + 1:
        return dict(_PLAIN)
    done, cur = rs[:-1], rs[-1]
    lens = [r['length'] for r in done]
    stamps = _stamp(cards, now)
    now_dt = datetime.fromtimestamp(now, KST)
    longest = min(PICTURE_K_MAX, len(lens) - 1)
    for k in range(longest, EXACT_K_MIN - 1, -1):
        key = tuple(lens[-k:])
        hits = []
        for j in range(k, len(lens)):
            if tuple(lens[j - k:j]) != key or done[j]['length'] < cur['length']:
                continue
            gid = done[j]['gids'][cur['length'] - 1]
            ts = stamps.get(gid, now)
            if _weight(ts, now_dt) <= 0:
                continue
            hits.append((ts, done[j]['length'] > cur['length']))
        if len(hits) < PICTURE_MIN_N:
            continue
        longer = stop = 0.0
        raw_longer = raw_stop = 0
        for ts, went_on in hits:
            w = _weight(ts, now_dt)
            if went_on:
                longer += w
                raw_longer += 1
            else:
                stop += w
                raw_stop += 1
        total = longer + stop
        if total <= 0 or max(longer, stop) / total < PICTURE_MIN_RATE or longer == stop:
            continue
        same = longer > stop
        color = cur['color'] if same else _opposite(cur['color'])
        text = _label(key, cur['length'])
        side = '이어짐' if same else '꺾임'
        why = (f"오늘 그림 {text} 이 {len(hits)}번. 이어짐 {raw_longer}, 꺾임 {raw_stop}. "
               f"오늘 같은 시간대를 더 실어 {side} → {KO[color]}")
        return {'pick': color, 'why': why, 'text': text, 'n': len(hits), 'ultra': True}
    return _ride_repeat(done, cur, stamps, now_dt)


def _ride_repeat(done, cur, stamps, now_dt):
    """오늘 자주 나온 그림이 이미 여러 번 나왔으면 지금 색. 지금이 몇 번째인지 센다."""
    for picture in EXACT_RIDE_PICTURES:
        head, tail = picture[0], list(reversed(picture[1:]))
        k = len(tail)
        if cur['length'] != head or len(done) < k or [r['length'] for r in done[-k:]] != tail:
            continue
        seen = 0
        for j in range(k, len(done)):
            if done[j]['length'] < head or [r['length'] for r in done[j - k:j]] != tail:
                continue
            ts = stamps.get(done[j]['gids'][head - 1], now_dt.timestamp())
            if datetime.fromtimestamp(ts, KST).date() == now_dt.date():
                seen += 1
        if seen + 1 < EXACT_RIDE_FROM:
            continue
        text = ''.join(str(n) for n in picture)
        why = f"오늘 그림 {text} 이 {seen + 1}번째. 자주 나온 그림이라 지금 {KO[cur['color']]}을 따라감"
        return {'pick': cur['color'], 'why': why, 'text': text, 'n': seen + 1, 'ultra': False}
    return dict(_PLAIN)
