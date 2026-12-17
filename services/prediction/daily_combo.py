"""오늘의 조합: 하루 한 번(또는 '분석기 바꿔줘' 때), 최근 1000판으로 '실제 베팅 기준 4연패 이상'이 가장 적었던 조합 6개를 고른다.
순서: 최대 연패가 짧은 것 → 4연패+ 비율이 적은 것 → 많이 거는 것.
그다음 6개 종합이 최근 1000판에서 5연패 이상이면, 상위 40개 후보와 바꿔 끼우며 종합 연패가 가장 짧은 6개로 다시 고른다.

조합 = 소스(예측·1순위연승·1순위승률·꼴찌≤39·꼴찌전체·분석기 21개) 중 2~3개가 모두 같은 색일 때만 거는 규칙.
※ 과거 1000판에서 좋았던 조합이 다음 날에도 좋다는 보장은 없다(시험 결과 다음 1000판은 동전 수준).
"""
from datetime import datetime, timedelta, timezone
from itertools import combinations

KST = timezone(timedelta(hours=9))
WINDOW = 1000
MIN_BETS = 150       # 1000판 중 15% 이상 거는 조합만
TOP_N = 6
POOL = 40           # 6조합 종합을 맞춰 볼 후보 수 (개별 순위 상위)
MIX_MAX_OK = 4      # 6조합 종합이 최근 1000판에서 5연패 이상이면 다시 연구 (조합 바꿔 끼우기)
# '분석기 바꿔줘' 할 때 바꾸는 값 (바꾸면 그 자리에서 최근 1000판으로 다시 고름)
REPICK = '2026-12-17 12:45 (종합 5연패면 다시 연구)'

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
        out.append(item + (key,))
        if len(out) >= POOL:
            break
    return out


def _mix_stats(colsets, acts):
    """6조합 종합(다수결, 3개 중 2:1·동점이면 쉼)의 (최대 연패, 4연패+ 횟수, -건 판수)."""
    bets = []
    for i, t in enumerate(acts):
        r = b = 0
        for cs in colsets:
            v = cs[i]
            if v == 1:
                r += 1
            elif v == -1:
                b += 1
        if r + b == 3 and r and b:
            continue
        if r == b:
            continue
        bets.append((1 if r > b else -1) == t)
    n, l4, mx = _bet_stats(bets)
    return (mx, l4, -n)


def _choose_set(pool, acts):
    """상위 6개로 시작 → 종합이 5연패 이상이면 한 자리씩 다른 후보로 바꿔 끼워 가며
    종합 (최대 연패, 4연패+ 횟수)가 가장 작은 6개를 찾는다."""
    chosen = list(range(min(TOP_N, len(pool))))
    best = _mix_stats([pool[i][-1] for i in chosen], acts)
    for _round in range(10):
        if best[0] <= MIX_MAX_OK and _round > 0:
            break
        improved = False
        for slot in range(len(chosen)):
            for cand in range(len(pool)):
                if cand in chosen:
                    continue
                trial = chosen[:slot] + [cand] + chosen[slot + 1:]
                st = _mix_stats([pool[i][-1] for i in trial], acts)
                if st < best:
                    best, chosen, improved = st, trial, True
        if not improved:
            break
    chosen.sort(key=lambda i: pool[i][0])
    return [pool[i] for i in chosen], best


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
    pool = _search(cols, ac)
    top6 = pool[:TOP_N]
    mix_before = _mix_stats([p[-1] for p in top6], ac) if top6 else None
    if mix_before and mix_before[0] > MIX_MAX_OK:
        top6, mix_after = _choose_set(pool, ac)
    else:
        mix_after = mix_before
    picked = []
    for _key, comb, n, l4, mx, wins, _cols in top6:
        picked.append({'sources': [src_keys[i] for i in comb], 'idx': list(comb),
                       'bets': n, 'ge4': l4, 'max_lose': mx, 'wins': wins})
    if picked and mix_after:
        picked[0]['mix_check'] = {'before_max': mix_before[0], 'before_ge4': mix_before[1],
                                  'after_max': mix_after[0], 'after_ge4': mix_after[1]}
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
