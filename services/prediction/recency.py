"""나올 색에 가까운 기록을 더 싣는다.
색 줄과 정/꺽 줄을 같은 방식으로 본다.
회차 창: 최근 50회 > 최근 100회 > 전체. 각 창은 비율로만 한 표 (오래된 장수가 최근을 덮지 않음).
시각: 오늘 > 어제 > 그 전, 지금과 같은 오전/오후 > 다른 쪽. 이 배율은 창 안의 각 카드에 곱한다.
오늘 하루 같은 끝이 길게 반복되고 최근 50회도 그 쪽이면 초강.
정 = 15회 전 카드와 같은 색, 꺽 = 반대 색.
cards: 오래된 → 최신. at(unix)이 없으면 마지막 카드 시각에서 회차 간격으로 추정."""
import math
from datetime import datetime, timedelta, timezone

from config import (
    COMPARE_OFFSET, DAY_MIN_HOURS, DAY_MIN_N, DAY_SHARE, DEFAULT_ROUND_SEC, KST_OFFSET_HOURS,
    PATTERN_MAX_CONTEXT, RECENT_CLEAR, RECENT_MID, RECENT_MIN_ALL, RECENT_MIN_MID, RECENT_MIN_NEAR,
    RECENT_NEAR, RECENT_W_ALL, RECENT_W_MID, RECENT_W_NEAR, RECENT_W_OLDER_DAY, RECENT_W_OTHER_HALF,
    RECENT_W_SAME_HALF, RECENT_W_TODAY, RECENT_W_YESTERDAY,
)

KST = timezone(timedelta(hours=KST_OFFSET_HOURS))
KO = {'RED': '빨강', 'BLACK': '검정', '정': '정', '꺽': '꺽'}
_WINDOWS = (
    ('near', '최근 50회', RECENT_NEAR, RECENT_MIN_NEAR, RECENT_W_NEAR),
    ('mid', '최근 100회', RECENT_MID, RECENT_MIN_MID, RECENT_W_MID),
    ('all', '전체', None, RECENT_MIN_ALL, RECENT_W_ALL),
)


def _half(dt):
    return '오후' if dt.hour >= 12 else '오전'


def _time_weight(ts, now_dt):
    dt = datetime.fromtimestamp(ts, KST)
    gap = (now_dt.date() - dt.date()).days
    day = RECENT_W_TODAY if gap == 0 else (RECENT_W_YESTERDAY if gap == 1 else RECENT_W_OLDER_DAY)
    half = RECENT_W_SAME_HALF if _half(dt) == _half(now_dt) else RECENT_W_OTHER_HALF
    return day * half


def _stamp(cards, now):
    last = cards[-1]['gameID']
    out = {}
    for c in cards:
        gid = c['gameID']
        out[gid] = c['at'] if c.get('at') else now - (last - gid) * DEFAULT_ROUND_SEC
    return out


def _symbol(card):
    m = card.get('match')
    if m is True or m == '정':
        return '정'
    if m is False or m == '꺽':
        return '꺽'
    return None


def _sequence(cards, times, kind):
    seq = []
    for c in cards:
        sym = c.get('color') if kind == 'color' else _symbol(c)
        if sym in ('RED', 'BLACK', '정', '꺽'):
            seq.append((c['gameID'], sym, times[c['gameID']]))
    return seq


def _matches(seq, k, ctx, newest_gid):
    rows = []
    for i in range(k, len(seq)):
        if tuple(s[1] for s in seq[i - k:i]) != ctx:
            continue
        gid, sym, ts = seq[i]
        rows.append((newest_gid - gid, sym, ts))
    return rows


def _window(rows, limit, min_n, now_dt, pos):
    picked = rows if limit is None else [r for r in rows if r[0] < limit]
    if len(picked) < min_n:
        return None
    pos_w = other = 0.0
    for _, sym, ts in picked:
        w = _time_weight(ts, now_dt)
        if sym == pos:
            pos_w += w
        else:
            other += w
    total = pos_w + other
    if total <= 0:
        return None
    return {'n': len(picked), 'pos': pos_w / total}


def _side(share_pos, pick, pos):
    return share_pos if pick == pos else 1 - share_pos


def _ultra(rows, pick, pos, now_dt, near):
    if not near or _side(near['pos'], pick, pos) < DAY_SHARE:
        return False, None
    today = now_dt.date()
    day_rows = [r for r in rows if datetime.fromtimestamp(r[2], KST).date() == today]
    if len(day_rows) < DAY_MIN_N:
        return False, None
    pos_w = other = 0.0
    dts = []
    for _, sym, ts in day_rows:
        w = _time_weight(ts, now_dt)
        if sym == pos:
            pos_w += w
        else:
            other += w
        dts.append(datetime.fromtimestamp(ts, KST))
    total = pos_w + other
    if total <= 0 or _side(pos_w / total, pick, pos) < DAY_SHARE:
        return False, None
    hours = [d.hour + d.minute / 60.0 for d in dts]
    span = max(hours) - min(hours)
    halves = {_half(d) for d in dts}
    if span < DAY_MIN_HOURS and len(halves) < 2:
        return False, None
    return True, {'n': len(day_rows), 'span': round(span, 1)}


def _why(family, ctx, pick, pos, windows, now_dt, ultra, day):
    bits = []
    for key, label, _, _, _ in _WINDOWS:
        w = windows.get(key)
        if not w:
            continue
        bits.append(f"{label} {KO[pick]} {round(_side(w['pos'], pick, pos) * 100)}% ({w['n']}번)")
    head = f"{family} 끝 {ctx} 다음은 {KO[pick]}"
    tail = f"최근 50회를 가장 크게, 100회를 그다음, 전체는 작게. 오늘 {_half(now_dt)}를 어제와 다른 시간대보다 크게"
    if ultra and day:
        tail = f"오늘 이 끝이 {day['span']}시간에 걸쳐 {day['n']}번 {KO[pick]} → 초강. {tail}"
    return f"{head}. {' · '.join(bits)}. {tail}."


def _score(rows, now_dt, pos, neg):
    windows = {}
    score = used = 0.0
    for key, _label, limit, min_n, weight in _WINDOWS:
        w = _window(rows, limit, min_n, now_dt, pos)
        if not w:
            continue
        windows[key] = w
        score += weight * (w['pos'] - 0.5)
        used += weight
    if used <= 0 or abs(score) / used < RECENT_CLEAR:
        return None
    pick = pos if score > 0 else neg
    ultra, day = _ultra(rows, pick, pos, now_dt, windows.get('near'))
    return {'pick': pick, 'margin': abs(score) / used, 'n': len(rows), 'windows': windows,
            'ultra': ultra, 'day': day, 'pos': pos}


def _best(seq, newest, now_dt, pos, neg, family, text_of):
    if len(seq) <= PATTERN_MAX_CONTEXT:
        return None
    best = None
    for k in range(1, PATTERN_MAX_CONTEXT + 1):
        if len(seq) <= k:
            break
        ctx = tuple(s[1] for s in seq[-k:])
        rows = _matches(seq, k, ctx, newest)
        scored = _score(rows, now_dt, pos, neg)
        if not scored:
            continue
        rank = (scored['margin'] * math.log(1 + scored['n']), -k)
        if best is None or rank > best[0]:
            best = (rank, ctx, scored)
    if best is None:
        return None
    _rank, ctx, scored = best
    text = text_of(ctx)
    return {
        'pick': scored['pick'], 'margin': scored['margin'], 'ultra': scored['ultra'],
        'k': len(ctx), 'context': text, 'n': scored['n'],
        'why': _why(family, text, scored['pick'], pos, scored['windows'], now_dt, scored['ultra'], scored['day']),
    }


def _compare_color(cards):
    """다음 회차의 15회 전 카드 색. 정이면 그 색, 꺽이면 반대 색."""
    want = cards[-1]['gameID'] + 1 - COMPARE_OFFSET
    for c in cards:
        if c['gameID'] == want and c.get('color') in ('RED', 'BLACK'):
            return c['color']
    return None


def _match_color(hit, compare):
    if not hit or compare not in ('RED', 'BLACK'):
        return None
    color = compare if hit['pick'] == '정' else ('BLACK' if compare == 'RED' else 'RED')
    out = dict(hit)
    out['pick'] = color
    out['why'] = f"{hit['why']} → {KO[color]} (15회 전 {KO[compare]})."
    return out


def _combine(color_hit, match_hit):
    hits = [h for h in (color_hit, match_hit) if h]
    if not hits:
        return None
    score = 0.0
    for h in hits:
        score += h['margin'] if h['pick'] == 'RED' else -h['margin']
    if len(hits) > 1 and abs(score) < RECENT_CLEAR:
        return None
    pick = hits[0]['pick'] if len(hits) == 1 else ('RED' if score > 0 else 'BLACK')
    agree = [h for h in hits if h['pick'] == pick]
    src = max(agree, key=lambda h: h['margin'])
    ultra = bool(agree) and all(h['pick'] == pick for h in hits) and any(h['ultra'] for h in hits)
    return {
        'pick': pick, 'ultra': ultra, 'why': ' '.join(h['why'] for h in hits),
        'k': src['k'], 'context': src['context'], 'n': src['n'],
    }


def judge(cards, now):
    """다음 색 판단. 색 줄과 정/꺽 줄을 같이 보고, 기울기가 약하면 None."""
    if not cards:
        return None
    times = _stamp(cards, now)
    now_dt = datetime.fromtimestamp(now, KST)
    newest = cards[-1]['gameID']
    color_hit = _best(
        _sequence(cards, times, 'color'), newest, now_dt, 'RED', 'BLACK', '색',
        lambda ctx: ''.join('R' if c == 'RED' else 'B' for c in ctx))
    match_hit = _match_color(
        _best(_sequence(cards, times, 'match'), newest, now_dt, '정', '꺽', '정/꺽', lambda ctx: ''.join(ctx)),
        _compare_color(cards))
    return _combine(color_hit, match_hit)


def pull(pick, method, info):
    """최근 창이 지금 픽과 다르면 그 색으로 당긴다. 줄타기·끝규칙 전에 호출."""
    if not info or info.get('pick') not in ('RED', 'BLACK') or info['pick'] == pick:
        return pick, method
    return info['pick'], 'recent'


def stamp_ultra(pick, method, info):
    """하루 패턴이 최종 픽과 같으면 초강. 줄타기·끝규칙은 방식 이름을 유지한다."""
    if not info or not info.get('ultra') or info.get('pick') != pick:
        return pick, method, False
    if method in ('ride', 'tail', 'picture', 'run', 'rhythm', 'intervene', 'research', 'similar', 'flow', 'wide_flow', 'color_line', 'wave', 'flow_exit', 'line_hold', 'exact'):
        return pick, method, True
    return pick, 'day', True
