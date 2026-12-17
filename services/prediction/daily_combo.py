"""오늘의 조합: 하루 한 번, 최근 1000판으로 '실제 베팅 기준 4연패 이상'이 가장 적었던 조합 6개를 고른다.
순서: 최대 연패가 짧은 것 → 4연패+ 비율이 적은 것 → 많이 거는 것.

조합 = 소스(예측·1순위연승·1순위승률·꼴찌≤39·꼴찌전체·분석기 21개) 중 2~3개가 모두 같은 색일 때만 거는 규칙.
※ 과거 1000판에서 좋았던 조합이 다음 날에도 좋다는 보장은 없다(시험 결과 다음 1000판은 동전 수준).
"""
from datetime import datetime, timedelta, timezone
from itertools import combinations

KST = timezone(timedelta(hours=9))
WINDOW = 1000
MIN_BETS = 150       # 1000판 중 15% 이상 거는 조합만
TOP_N = 6
# '분석기 바꿔줘' 할 때 바꾸는 값 (바꾸면 그 자리에서 최근 1000판으로 다시 고름)
REPICK = '2026-12-17 10:54 (같은 조합 하나만)'

_cache = {'day': None, 'sig': None, 'picked': None}


def _bet_stats(bets):
    """bets: 1(맞음)/0(틀림) 리스트 → (판수, 4연패+ 횟수, 최대 연패)."""
    cur = mx = l4 = 0
    for b in bets:
        if b:
            if cur >= 4:
                l4 += 1
            cur = 0
        else:
            cur += 1
            if cur > mx:
                mx = cur
    if cur >= 4:
        l4 += 1
    return len(bets), l4, mx


def _search(cols, acts):
    """cols: 소스별 [1/-1/0] 리스트, acts: [1/-1]. 상위 조합 목록 반환."""
    k = len(cols)
    scored = []
    for r in (2, 3):
        for comb in combinations(range(k), r):
            cs = [cols[i] for i in comb]
            bets = []
            if r == 2:
                a, b = cs
                for x, y, t in zip(a, b, acts):
                    if x and x == y:
                        bets.append(x == t)
            else:
                a, b, c = cs
                for x, y, z, t in zip(a, b, c, acts):
                    if x and x == y == z:
                        bets.append(x == t)
            n, l4, mx = _bet_stats(bets)
            if n < MIN_BETS:
                continue
            scored.append(((mx, l4 * 100.0 / n, -n), comb, n, l4, mx, sum(bets)))
    scored.sort(key=lambda s: s[0])
    # 이름만 다르고 거는 판·색이 완전히 같은 조합(예: 모양 교집합 = 색 모양 ∩ 정꺽 모양)은 하나만 남긴다
    out, seen = [], set()
    for item in scored:
        comb = item[1]
        key = tuple(_colors(cols, comb))
        if key in seen:
            continue
        seen.add(key)
        out.append(item)
        if len(out) >= TOP_N:
            break
    return out


def _colors(cols, comb):
    cs = [cols[i] for i in comb]
    for vals in zip(*cs):
        first = vals[0]
        yield first if first and all(v == first for v in vals) else 0


def pick_today(src_keys, src_rows, acts, now=None):
    """src_rows: 회차별 소스 색 튜플(1/-1/0), acts: 회차별 실제(1/-1). 오늘 고른 조합 정보(캐시)."""
    day = (now or datetime.now(KST)).strftime('%Y-%m-%d')
    sig = (REPICK,) + tuple(src_keys)
    if _cache['day'] == day and _cache['sig'] == sig and _cache['picked'] is not None:
        return _cache['picked']
    rows = src_rows[-WINDOW:]
    ac = acts[-WINDOW:]
    cols = [[row[i] for row in rows] for i in range(len(src_keys))]
    picked = []
    for _key, comb, n, l4, mx, wins in _search(cols, ac):
        picked.append({'sources': [src_keys[i] for i in comb], 'idx': list(comb),
                       'bets': n, 'ge4': l4, 'max_lose': mx, 'wins': wins})
    _cache.update(day=day, sig=sig, picked=picked)
    return picked


def combo_color(row, idx):
    """한 회차 소스 튜플에서 조합 색(1/-1) 또는 0."""
    first = row[idx[0]]
    if not first:
        return 0
    for i in idx[1:]:
        if row[i] != first:
            return 0
    return first
