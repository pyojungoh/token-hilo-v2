"""길이를 묶지 않은 같은 그림이 반복되면 그 색을 낸다.

그림은 끝난 줄 길이만 본다. 색이 반대여도 길이가 같으면 같은 그림이다.
3개와 4개는 다른 그림이다. 지금 길이보다 짧게 끝난 과거는 세지 않는다.
오늘이 어제보다, 같은 오전·오후가 다른 쪽보다 무겁다.
cards 는 대상 회차 직전, 오래된 → 최신.
"""
from datetime import datetime, timedelta, timezone

from config import (
    DEFAULT_ROUND_SEC, KST_OFFSET_HOURS, PICTURE_K_MAX, PICTURE_K_MIN, PICTURE_MIN_N, PICTURE_MIN_RATE,
    RECENT_W_OLDER_DAY, RECENT_W_OTHER_HALF, RECENT_W_SAME_HALF, RECENT_W_TODAY, RECENT_W_YESTERDAY,
)
from services.analysis.flows import color_flow

KST = timezone(timedelta(hours=KST_OFFSET_HOURS))
KO = {'RED': '빨강', 'BLACK': '검정'}
_PLAIN = {'pick': None, 'why': '', 'text': '', 'n': 0}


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
    dt = datetime.fromtimestamp(ts, KST)
    gap = (now_dt.date() - dt.date()).days
    day = RECENT_W_TODAY if gap <= 0 else (RECENT_W_YESTERDAY if gap == 1 else RECENT_W_OLDER_DAY)
    half = RECENT_W_SAME_HALF if (dt.hour >= 12) == (now_dt.hour >= 12) else RECENT_W_OTHER_HALF
    return day * half


def _label(key, cur_len):
    nums = [cur_len, *reversed(key)]
    if any(n >= 10 for n in nums):
        return '-'.join(str(n) for n in nums)
    return ''.join(str(n) for n in nums)


def read(cards, now):
    """같은 그림이 최소 횟수·쏠림을 넘으면 {pick, why, text, n}. 아니면 pick 은 None."""
    flow = color_flow(cards or [])
    rs = _runs(flow)
    if len(rs) < PICTURE_K_MIN + 1:
        return dict(_PLAIN)
    done, cur = rs[:-1], rs[-1]
    lens = [r['length'] for r in done]
    stamps = _stamp(cards, now)
    now_dt = datetime.fromtimestamp(now, KST)
    longest = min(PICTURE_K_MAX, len(lens) - 1)
    for k in range(longest, PICTURE_K_MIN - 1, -1):
        key = tuple(lens[-k:])
        hits = []
        for j in range(k, len(lens)):
            if tuple(lens[j - k:j]) != key or done[j]['length'] < cur['length']:
                continue
            gid = done[j]['gids'][cur['length'] - 1]
            hits.append((stamps.get(gid, now), done[j]['length'] > cur['length']))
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
        why = (f"그림 {text} 이 {len(hits)}번. 이어짐 {raw_longer}, 꺾임 {raw_stop}. "
               f"오늘과 같은 시간대를 더 실어 {side} → {KO[color]}")
        return {'pick': color, 'why': why, 'text': text, 'n': len(hits)}
    return dict(_PLAIN)
