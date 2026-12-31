"""오늘의 조합: 하루 한 번(또는 '분석기 바꿔줘' 때), 최근 1000판으로 '실제 베팅 기준 4연패 이상'이 가장 적었던 조합 6개를 고른다.
순서: 4연패+ 비율 4% 이하 먼저(2026-12-27) → 최대 연패가 짧은 것 → 최근 연패·적중 → 4연패+ 비율 → 많이 거는 것.
6개 종합이 최근 100판에서 5연패 이상이면 ① 종합 규칙(같은 색 몇 개 이상·차이·반대 없음)을 다시 연구,
'3개 중 2:1이면 쉼'은 항상 고정. ② 그래도 안 되면 6개 중 일부를 상위 후보로 바꿔 끼운다.

조합 = 소스(예측·1순위연승·1순위승률·꼴찌≤39·꼴찌전체·분석기 21개) 중 2~3개가 모두 같은 색일 때만 거는 규칙.
※ 과거 1000판에서 좋았던 조합이 다음 날에도 좋다는 보장은 없다(시험 결과 다음 1000판은 동전 수준).
"""
import json
import os
import time
from datetime import datetime, timedelta, timezone
from itertools import combinations

KST = timezone(timedelta(hours=9))
WINDOW = 1000
MIN_BETS = 250       # 1000판 중 250판 이상 픽을 내는 조합만 (사용자: 픽이 너무 안 나와서 150→250)
TOP_N = 5            # 오늘의 조합 개수 (6 → 5로 줄임)
# 고르는 방식: 'long' = 1000판 최대 연패 짧은 순 / 'flow' = 최근 100판 흐름을 잘 탄 순
# (flow: 최근 100판 최대 연패 짧은 것 → 최근 100판 승률 높은 것 → 1000판 최대 연패 짧은 것)
MODE = 'flow'
# [사용자 규칙 2026-12-27 확정] 최고 연패 4 이하 조합을 먼저 쓰고, 모자랄 때만 5연패짜리로 채운다 (4짜리는 절대 건너뛰지 않음)
MAX_LOSE_OK = int(os.environ.get('COMBO_MAX_LOSE_OK', '5') or 5)
PREFER_MAX = 4        # [사용자 규칙] 최고 연패 4회 이하가 있으면 먼저 고름 (없으면 5회 이하)
# [사용자 규칙 2026-12-27] "분석기 연패 4% 이하를 우선으로": 1000판 4연패+ 비율이 이 값 이하인 조합을 맨 먼저 고른다 (0 = 안 씀)
GE4_PCT_FIRST = float(os.environ.get('COMBO_GE4_PCT_FIRST', '4') or 0)
FLOW_MIN_RECENT = 12   # flow 모드: 최근 100판에 12판 이상 건 조합만
POOL = 40           # 6조합 종합을 맞춰 볼 후보 수 (개별 순위 상위)
RECENT = 100        # 종합 5연패 검사는 최근 100판
MIX_MIN_BETS = 300   # 종합 규칙을 바꿔도 1000판에 300판 이상은 걸어야 함
MIX_MAX_OK = 5      # 종합이 최근 100판에서 6연패 이상이면 다시 연구 (5연패까지 인정)
# '분석기 바꿔줘' 할 때 바꾸는 값 (바꾸면 그 자리에서 최근 1000판으로 다시 고름)
# 교체 종류: 'normal' = 잘 맞는 조합 / 'lose' = '연패 분석기로 교체해줘' — 연패를 많이 하는 조합 5개
#   (리시버로 뒤집어 쓰는 용도. 같은 1000판에서 '뒤집었을 때' 기준으로 똑같은 규칙(최대 4연패 이하·흐름순)으로 고른다
#    = 원래 픽은 많이 지고, 연승은 4번을 넘지 않은 조합)
REPICK_KIND = 'lose'
REPICK = '2026-12-20 10:33'

_cache = {'day': None, 'sig': None, 'picked': None}
# '그 분석기만 바꿔줘': (표시, [바꿀 자리 0부터]) — 표시를 바꾸면 그 자리만 다음 후보로 한 번 바꾼다
REPLACE = ('2026-12-18 23:05', [3])

# 서버가 다시 시작돼도(배포 등) 오늘 고른 6개가 바뀌지 않게 파일에 남긴다
try:
    from config import DATA_DIR
    PICK_FILE = os.path.join(DATA_DIR, 'daily_combo_pick.json')
except Exception:  # 설정 없이 단독 실행할 때
    PICK_FILE = None


def _load_saved():
    if not PICK_FILE:
        return
    try:
        with open(PICK_FILE, encoding='utf-8') as f:
            d = json.load(f)
        _cache.update(day=d['day'], sig=tuple(d['sig']), picked=d['picked'])
    except (OSError, ValueError, KeyError, TypeError):
        pass


def _save_pick():
    if not PICK_FILE:
        return
    try:
        os.makedirs(os.path.dirname(PICK_FILE), exist_ok=True)
        tmp = PICK_FILE + '.tmp'
        with open(tmp, 'w', encoding='utf-8') as f:
            json.dump({'day': _cache['day'], 'sig': list(_cache['sig']), 'picked': _cache['picked']}, f,
                      ensure_ascii=False)
        os.replace(tmp, PICK_FILE)
    except OSError as e:
        print(f'[daily_combo] 저장 실패: {e}')


_load_saved()

# [사용자 규칙] 모바일 메뉴에서 바로 분석기 교체: 버튼을 누른 시각·종류를 저장해 두고,
# 코드의 REPICK 보다 나중이면 그걸 쓴다 (배포 없이 바로 다시 고름)
REQ_FILE = os.path.join(os.path.dirname(PICK_FILE), 'repick_req.json') if PICK_FILE else None
_req = {'at': '', 'kind': ''}


def _load_req():
    if not REQ_FILE:
        return
    try:
        with open(REQ_FILE, encoding='utf-8') as f:
            d = json.load(f)
        if isinstance(d, dict):
            _req.update(at=str(d.get('at') or ''), kind=str(d.get('kind') or ''))
            if isinstance(d.get('reco'), dict):
                _req['reco'] = d['reco']
    except (OSError, ValueError):
        pass


_load_req()


def request_repick(kind, now=None, reco=None):
    """모바일 버튼: kind = normal | lose | pong. 다음 계산 때 바로 새로 고른다.
    reco: '추천대로 교체'면 그 이유(팝업에 보여 줌)."""
    kind = kind if kind in ('normal', 'lose', 'pong') else 'normal'
    _req.clear()
    _req.update(at=(now or datetime.now(KST)).strftime('%Y-%m-%d %H:%M:%S'), kind=kind)
    if reco:
        _req['reco'] = reco
    if REQ_FILE:
        try:
            os.makedirs(os.path.dirname(REQ_FILE), exist_ok=True)
            tmp = REQ_FILE + '.tmp'
            with open(tmp, 'w', encoding='utf-8') as f:
                json.dump(_req, f)
            os.replace(tmp, REQ_FILE)
        except OSError as e:
            print(f'[daily_combo] 교체 요청 저장 실패: {e}')
    return dict(_req)


def current_repick():
    """지금 쓰는 교체 시각·종류: 코드(REPICK)와 모바일 버튼 중 나중 것."""
    if _req.get('at') and _req['at'] > REPICK:
        return _req['at'], _req.get('kind') or 'normal'
    return REPICK, REPICK_KIND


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


# [사용자 규칙] 퐁당 분석기 (REPICK_KIND='pong'): 연패 분석기처럼 '뒤집어서' 고르되,
#   직전 3장이 번갈아 나온(퐁당) 판에서의 성적만 보고 고른다. 종합 픽도 퐁당일 때만 낸다 (아니면 쉼).
PONG_K = 3            # 직전 몇 장이 번갈아 나오면 퐁당으로 보나
PONG_MIN_BETS = 60    # 퐁당 판(1000판 중 약 1/4)에서 이만큼 이상 건 조합만
PONG_MIN_RECENT = 4   # 최근 100판 중 퐁당 판에서 이만큼 이상 건 조합만


def is_pong(acts, i, k=PONG_K):
    """i 번째 판 직전 k장이 서로 번갈아 나왔는가 (i 는 아직 결과 안 난 다음 판이어도 됨)."""
    if i < k:
        return False
    seq = acts[i - k:i]
    return all(seq[j] and seq[j] != seq[j + 1] for j in range(k - 1))


def pong_mask(acts, k=PONG_K):
    return [is_pong(acts, i, k) for i in range(len(acts))]


def _search(cols, acts, mask=None, min_bets=None, min_recent=None):
    """cols: 소스별 [1/-1/0] 리스트, acts: [1/-1]. 상위 조합 목록 반환.
    mask 가 있으면 mask[i] 가 참인 판만 성적에 넣는다 (퐁당 분석기)."""
    min_bets = MIN_BETS if min_bets is None else min_bets
    min_recent = FLOW_MIN_RECENT if min_recent is None else min_recent
    k = len(cols)
    scored = []
    for r in (2, 3):
        for comb in combinations(range(k), r):
            cs = [cols[i] for i in comb]
            bets = []
            recent = []
            cut = len(acts) - RECENT
            if r == 2:
                a, b = cs
                for i, (x, y, t) in enumerate(zip(a, b, acts)):
                    if mask is not None and not mask[i]:
                        continue
                    if x and x == y:
                        bets.append(x == t)
                        if i >= cut:
                            recent.append(x == t)
            else:
                a, b, c = cs
                for i, (x, y, z, t) in enumerate(zip(a, b, c, acts)):
                    if mask is not None and not mask[i]:
                        continue
                    if x and x == y == z:
                        bets.append(x == t)
                        if i >= cut:
                            recent.append(x == t)
            n, l4, mx = _bet_stats(bets)
            if n < min_bets or mx > MAX_LOSE_OK:
                continue
            if MODE == 'flow':
                rn, _rl4, rmx = _bet_stats(recent)
                if rn < min_recent:
                    continue
                rrate = round(sum(recent) / rn, 2)
                # [사용자 규칙] 1000판 최고 연패 4회 이하 조합이 있으면 그걸 먼저, 모자라면 5회짜리로 채움
                # [사용자 규칙 2026-12-22] 3연패 이하 → 4연패 → 5연패 순으로 먼저
                tier = 0 if mx <= PREFER_MAX - 1 else (1 if mx <= PREFER_MAX else 2)
                l4p = l4 * 100.0 / n
                # [사용자 규칙 2026-12-27] 4연패+ 비율 4% 이하가 먼저, 그 안에서 기존 순서
                g4 = 0 if (GE4_PCT_FIRST and l4p <= GE4_PCT_FIRST) else 1
                key = (g4, tier, rmx, -rrate, mx, l4p, -n)
            else:
                key = (mx, l4 * 100.0 / n, -n)
            scored.append((key, comb, n, l4, mx, sum(bets)))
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


ONE_FLOW_CANDS = 15   # 한 흐름 고르기: 연패 순위 상위 이만큼 안에서만 고름 (연패 기준이 먼저)


def _agree(a, b, n=RECENT):
    """두 조합이 최근 n판에서 둘 다 픽을 냈을 때 같은 색 비율 (겹친 판이 적으면 0.5)."""
    same = tot = 0
    for x, y in zip(a[-n:], b[-n:]):
        if x and y:
            tot += 1
            same += x == y
    return same / tot if tot >= 10 else 0.5


def one_flow_pick(pool, k=TOP_N, cands=ONE_FLOW_CANDS):
    """[사용자 규칙] 화살표 기준이면 분석기를 한 흐름으로: 연패 1위를 먼저 넣고,
    나머지는 연패 순위 상위 cands 개 안에서 이미 고른 것들과 같은 색을 가장 많이 내는 것부터 채운다.
    (같으면 원래 연패 순위가 앞선 것) · 최고 연패 4회 이하(tier 0)가 k개 넘게 있으면 그 안에서만."""
    if len(pool) <= k:
        return list(pool)
    # 4연패+ 비율 4% 이하(g4=0) 이면서 최고 연패 4회 이하(tier 0·1) — key = (g4, tier, …) · flow 가 아니면 key 가 (mx, …) 라 그대로
    ti = 1 if MODE == 'flow' else 0   # key 안의 '최고 연패 등급' 자리 (flow: (g4, tier, rmx, …) / long: (mx, …))
    t0 = [p for p in pool if p[0][ti] <= 1] if MODE == 'flow' else [p for p in pool if p[0][0] <= 4]
    base = t0 if len(t0) >= k else pool
    # [점검 2026-12-22] 같은 색만 많이 내는 약한 조합(1000판 50% 미만 · 최근 연패가 원래 5위보다 긴 것)은 후보에서 뺌
    ri = 2 if MODE == 'flow' else 1   # key 안의 '최근 연패' 자리
    lim = base[min(k, len(base)) - 1][0][ri]
    good = [p for p in base[:max(k, cands)] if p[5] / max(1, p[2]) >= 0.5 and p[0][ri] <= lim]
    if base[0] not in good:
        good = [base[0]] + good
    base = good if len(good) >= k else base[:k]
    # [사용자 규칙 2026-12-27] 최고 연패 4 이하 조합은 모자라더라도 전부 먼저 넣고, 그 다음에 5짜리로 채운다 (4짜리를 걸러내지 않음)
    must = [p for p in t0 if p not in base][:k]
    base = (t0[:k] + [p for p in base if p not in t0])[:max(k, len(base))] if len(t0) < k else base
    chosen = [base[0]]
    rest = list(base[1:])
    while len(chosen) < k and rest:
        best = max(range(len(rest)), key=lambda i: (sum(_agree(rest[i][-1], c[-1]) for c in chosen) / len(chosen), -i))
        chosen.append(rest.pop(best))
    order = {id(p): i for i, p in enumerate(pool)}
    return sorted(chosen, key=lambda p: order[id(p)])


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


DEFAULT_RULE = {'same': 1, 'diff': 1, 'skip21': True, 'pure': False}


def mix_pick(colors, rule=None):
    """6조합 색(1/-1/0) → 종합 색(1/-1) 또는 0.
    same: 같은 색 최소 개수, diff: 두 색 차이 최소, skip21: 픽 3개가 2:1이면 쉼, pure: 반대 색이 하나라도 있으면 쉼."""
    rule = rule or DEFAULT_RULE
    r = sum(1 for v in colors if v == 1)
    b = sum(1 for v in colors if v == -1)
    if rule.get('all_same', True) and len(colors) >= 5 and (r == len(colors) or b == len(colors)):
        return 0   # 고정 규칙: 5개가 전부 같은 색이면 쉼 (메뉴 > 규칙에서 끌 수 있음)
    if rule.get('skip21') and r + b == 3 and r and b:
        return 0
    if r == b:
        return 0
    hi, lo = (r, b) if r > b else (b, r)
    if hi < rule['same'] or hi - lo < rule['diff'] or (rule.get('pure') and lo):
        return 0
    return 1 if r > b else -1


def rule_text(rule):
    rule = rule or DEFAULT_RULE
    all_same = rule.get('all_same', True)
    if {k: v for k, v in rule.items() if k != 'all_same'} == DEFAULT_RULE and all_same:
        return '다수결 · 3개 중 2:1·동점·5개 모두 같으면 쉼'
    parts = []
    if rule['same'] > 1:
        parts.append(f"같은 색 {rule['same']}개 이상")
    if rule.get('pure'):
        parts.append('반대 색 없을 때만')
    elif rule['diff'] > 1:
        parts.append(f"{rule['diff']}개 이상 차이")
    if rule.get('skip21'):
        parts.append('3개 중 2:1이면 쉼')
    if all_same:
        parts.append('5개 모두 같으면 쉼')
    return ' · '.join(parts) or '다수결 · 동점만 쉼'


COLD_STREAK = 2   # 고정 규칙: 자기 픽 기준 2연패 중인 조합은 종합에서 뺀다 (이기면 다시 넣음) — 3→2로 바꿈


def streak_masks(colsets, acts, n=COLD_STREAK, reset_at=None):
    """회차마다 '그 직전까지 자기 픽으로 n연패 이상'인 조합 번호 집합, 그리고 다음 회차용 집합.
    reset_at: 이 번호의 회차부터 연패를 0에서 다시 센다 (len(acts)면 다음 회차용만 0)."""
    lose = [0] * len(colsets)
    out = []
    for i, t in enumerate(acts):
        if reset_at is not None and i == reset_at:
            lose = [0] * len(colsets)
        out.append({j for j, l in enumerate(lose) if l >= n})
        for j, cs in enumerate(colsets):
            v = cs[i]
            if v:
                lose[j] = 0 if v == t else lose[j] + 1
    if reset_at is not None and reset_at >= len(acts):
        lose = [0] * len(colsets)
    return out, {j for j, l in enumerate(lose) if l >= n}


def _mix_with(colsets, acts, rule):
    masks, _now = streak_masks(colsets, acts)
    bets = []
    for i, t in enumerate(acts):
        c = mix_pick([0 if j in masks[i] else cs[i] for j, cs in enumerate(colsets)], rule)
        if c:
            bets.append(c == t)
    n, l4, mx = _bet_stats(bets)
    return (mx, l4, -n)


def choose_mix_rule(colsets, acts):
    """6개 조합은 그대로 두고, 종합이 최근 100판에서 5연패 이상이면 종합 규칙을 다시 연구.
    최근 100판에 5연패가 없는(최대 4) 규칙 중, 1000판에서 가장 많이 거는 것(같으면 4연패 적은 것).
    그런 규칙이 없으면 최근 100판 연패가 가장 짧은 것."""
    rc = [cs[-RECENT:] for cs in colsets]
    ra = acts[-RECENT:]
    base = _mix_with(colsets, acts, DEFAULT_RULE)
    if _mix_with(rc, ra, DEFAULT_RULE)[0] <= MIX_MAX_OK:
        return DEFAULT_RULE, base
    tried = []
    for same in range(1, 6):
        for diff in range(1, 5):
            for skip21 in (True,):   # 3개 중 2:1이면 쉼 = 고정 규칙 (풀지 않음)
                for pure in (False, True):
                    rule = {'same': same, 'diff': diff, 'skip21': skip21, 'pure': pure}
                    st = _mix_with(colsets, acts, rule)
                    if -st[2] < MIX_MIN_BETS:   # 픽이 너무 드문 규칙은 안 씀 → 대신 조합을 바꿔 끼운다
                        continue
                    tried.append((rule, st, _mix_with(rc, ra, rule)))
    ok = [t for t in tried if t[2][0] <= MIX_MAX_OK]
    if ok:
        best = min(ok, key=lambda t: (t[1][2], t[1][1]))
    elif tried:
        best = min(tried, key=lambda t: (t[2][0], t[2][1], t[1]))
    else:
        return DEFAULT_RULE, base
    return best[0], best[1]


def _recent_key(colsets, acts):
    """기본 종합 규칙으로 (최근 100판 최대 연패, 최근 100판 4연패+, 1000판 최대 연패, 1000판 4연패+, -건 판)."""
    r = _mix_with([cs[-RECENT:] for cs in colsets], acts[-RECENT:], DEFAULT_RULE)
    w = _mix_with(colsets, acts, DEFAULT_RULE)
    return (r[0], r[1], w[0], w[1], w[2])


def _choose_set(pool, acts, start=None):
    """종합 규칙만으로 최근 100판 5연패를 못 없애면: 상위 6개에서 한 자리씩 다른 후보(상위 40개)로
    바꿔 끼워 보며, 기본 종합 규칙으로 최근 100판 최대 연패가 4 이하가 되는 6개를 찾는다(가장 적게 바꾸는 쪽)."""
    chosen = list(range(min(TOP_N, len(pool))))
    if start:   # 한 흐름으로 고른 묶음에서 출발 (가장 적게 바꾸는 쪽으로)
        ids = {id(p): i for i, p in enumerate(pool)}
        chosen = [ids[id(p)] for p in start if id(p) in ids] or chosen
    best = _recent_key([pool[i][-1] for i in chosen], acts)
    for _round in range(10):
        if best[0] <= MIX_MAX_OK:
            break
        improved = False
        for slot in range(len(chosen)):
            for cand in range(len(pool)):
                if cand in chosen:
                    continue
                trial = chosen[:slot] + [cand] + chosen[slot + 1:]
                st = _recent_key([pool[i][-1] for i in trial], acts)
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


def select_set(src_keys, src_rows, acts, mode='normal'):
    """최근 1000판으로 채굴기 묶음을 새로 고른다 (캐시·저장 없음). pick_today 와 [사용자 요청 2026-12-23] 예비 채굴기가 같이 쓴다.
    → (picked, rule, swapped, mix_before, mix_after)"""
    rows = src_rows[-WINDOW:]
    # 연패·퐁당 모드: 실제 결과를 뒤집어서 고른다 (뒤집어 잘 맞는 조합 = 원래 픽은 연패가 많은 조합)
    ac = [-t for t in acts[-WINDOW:]] if mode in ('lose', 'pong') else acts[-WINDOW:]
    cols = [[row[i] for row in rows] for i in range(len(src_keys))]
    try:   # 메뉴 > 규칙의 '퐁당 분석기 퐁당 기준'
        from services.prediction import rules as _rules
        _pk = _rules.num('c_pong_k')
    except Exception:
        _pk = PONG_K
    mask = pong_mask(acts[-WINDOW:], _pk) if mode == 'pong' else None
    if mask is not None:
        pool = _search(cols, ac, mask=mask, min_bets=PONG_MIN_BETS, min_recent=PONG_MIN_RECENT)
        # 퐁당 판만 남긴 색 열로 바꿔 둔다 (아래 최근 성적 계산용)
        pool = [p[:-1] + (tuple(v if m else 0 for v, m in zip(p[-1], mask)),) for p in pool]
    else:
        pool = _search(cols, ac)
    top6 = pool[:TOP_N]
    try:   # [사용자 규칙] 화살표 기준이면 정상 분석기는 한 흐름으로 움직이는 것끼리
        from services.prediction import rules as _rules1
        if mode == 'normal' and _rules1.on('c_one_flow') and _rules1.on('r_arrow'):
            top6 = one_flow_pick(pool)
    except Exception as e:
        print(f'[daily_combo] 한 흐름 고르기 오류: {e}')
    mix_before = _mix_stats([p[-1] for p in top6], ac) if top6 else None
    rule, mix_after = choose_mix_rule([p[-1] for p in top6], ac) if top6 else (DEFAULT_RULE, None)
    swapped = False
    if mode == 'pong':
        rule = DEFAULT_RULE   # 퐁당 분석기는 리시버로 쓰므로 종합 규칙 연구·자리 바꾸기 안 함
    elif top6 and _mix_with([p[-1][-RECENT:] for p in top6], ac[-RECENT:], rule)[0] > MIX_MAX_OK:
        # 규칙(2:1 쉼 고정)만으로 안 되면 조합을 바꿔 끼운다
        top6, _st = _choose_set(pool, ac, start=top6)
        rule, mix_after = choose_mix_rule([p[-1] for p in top6], ac)
        swapped = True
    _remember_pool(pool, top6, mode, swapped)
    picked = []
    for _key, comb, n, l4, mx, wins, _cols in top6:
        rb = [v == t for v, t in zip(_cols[-RECENT:], ac[-RECENT:]) if v]
        rn, _rl4, rmx = _bet_stats(rb)
        picked.append({'sources': [src_keys[i] for i in comb], 'idx': list(comb),
                       'bets': n, 'ge4': l4, 'max_lose': mx, 'wins': wins,
                       'recent_bets': rn, 'recent_wins': sum(rb), 'recent_max': rmx})
    return picked, rule, swapped, mix_before, mix_after


LAST_POOL = {}   # [사용자 질문 2026-12-28 "4연패 분석기는 없는 건가"] 마지막 고르기의 후보 상위를 남겨 /api/daily-pool 로 본다


def _remember_pool(pool, top6, mode, swapped):
    try:
        chosen = {id(p) for p in top6}
        rows = []
        for i, p in enumerate(pool[:60]):
            key, comb, n, l4, mx, wins, _c = p
            rows.append({'rank': i + 1, 'idx': list(comb), 'max_lose': mx, 'ge4': l4, 'ge4_pct': round(l4 * 100.0 / max(1, n), 1),
                         'bets': n, 'rate': round(wins * 100.0 / max(1, n), 1), 'recent_max': key[2] if MODE == 'flow' else None,
                         'chosen': id(p) in chosen})
        LAST_POOL.clear()
        LAST_POOL.update({'at': time.time(), 'mode': mode, 'swapped': swapped, 'pool_n': len(pool),
                          'n_max4': sum(1 for p in pool if p[4] <= 4), 'n_max4_ge4ok': sum(1 for p in pool if p[4] <= 4 and p[3] * 100.0 / max(1, p[2]) <= (GE4_PCT_FIRST or 100)),
                          'rows': rows})
    except Exception as e:
        print(f'[daily_combo] 후보 기록 오류: {e}')


def _auto_swap_on():
    try:
        from services.prediction import rules as _r
        return bool(_r.on('c_timed_swap') or _r.on('r_flip_swap'))
    except Exception:
        return False


def pick_today(src_keys, src_rows, acts, now=None, since=None):
    """src_rows: 회차별 소스 색 튜플(1/-1/0), acts: 회차별 실제(1/-1). 오늘 고른 조합 정보(캐시)."""
    day = (now or datetime.now(KST)).strftime('%Y-%m-%d')
    _rp, _kind = current_repick()
    sig = (_rp, _kind) + tuple(k for k in src_keys if not k.startswith('x_'))
    # [2026-12-31 사용자 "만들어"] 자정에 날짜가 바뀌면 무조건 새로 고르던 옛 규칙: 부스트 중이어도, 방금(3분 전) 교체했어도 또 바뀌고
    #   기록에도 안 남았다(5일 내내 매일 00:00). 자동 교체(30분·사망)가 켜져 있으면 교체는 그쪽 조건으로만 하고 자정엔 그대로 둔다.
    if _cache['day'] != day and _cache['sig'] == sig and _cache['picked'] is not None and _auto_swap_on():
        _cache['day'] = day
        _save_pick()
    if _cache['day'] == day and _cache['sig'] == sig and _cache['picked'] is not None:
        cached = _cache['picked']
        if cached and len(cached) > TOP_N:
            # 개수를 줄였으면 순위 위쪽 것만 남긴다 (조합은 그대로)
            head = dict(cached[0])
            cached = [head] + cached[1:TOP_N]
            _cache['picked'] = cached
            _save_pick()
        if cached and cached[0].get('since_gid') is None and since:
            cached[0]['since_gid'] = since   # 예전에 저장된 것엔 시작 회차가 없어 지금으로 채운다
            _save_pick()
        if cached and REPLACE[0] not in (cached[0].get('replaced') or []):
            _replace_slots(cached, REPLACE[1], src_keys, src_rows, acts, since)
            cached[0]['replaced'] = (cached[0].get('replaced') or []) + [REPLACE[0]]
            _save_pick()
        return cached
    mode = _kind if _kind in ('lose', 'pong') else 'normal'
    picked, rule, swapped, mix_before, mix_after = select_set(src_keys, src_rows, acts, mode)
    if picked:
        picked[0]['since_gid'] = since   # 이 회차부터는 화면에 떴던 픽으로 채점, 그 전은 이 6개로 다시 계산한 과거
        picked[0]['mode'] = mode
        picked[0]['mix_rule'] = rule
        picked[0]['swapped'] = swapped
        picked[0]['replaced'] = [REPLACE[0]]   # 새로 고른 묶음엔 예전 '한 자리 교체'를 다시 하지 않는다
        if mix_before and mix_after:
            picked[0]['mix_check'] = {'before_max': mix_before[0], 'before_ge4': mix_before[1],
                                      'before_bets': -mix_before[2], 'after_max': mix_after[0],
                                      'after_ge4': mix_after[1], 'after_bets': -mix_after[2]}
    _cache.update(day=day, sig=sig, picked=picked)
    _save_pick()
    return picked


# 2장 줄 반복 구간(직전 완성된 줄 2개 이상이 연달아 2장, 지금 줄 2장 이하)에선
# 그 구간에서 꾸준히 약했던 '꼴찌≤39'가 든 조합을 종합에서 뺀다
REGIME_DROP = {'cold'}


def two_two(acts, i, k=2):
    """acts[:i](1/-1) 기준으로 지금이 2장 줄 반복 구간인지."""
    seq = acts[max(0, i - 40):i]
    if len(seq) < 2:
        return False
    runs, cur = [], 1
    for a, b in zip(seq, seq[1:]):
        if a == b:
            cur += 1
        else:
            runs.append(cur)
            cur = 1
    runs = runs[1:]   # 맨 앞 줄은 잘렸을 수 있어 뺌
    return cur <= 2 and len(runs) >= k and all(x == 2 for x in runs[-k:])


def _replace_slots(picked, slots, src_keys, src_rows, acts, since):
    """정한 자리만 지금 최근 1000판 후보 중 아직 안 쓰는(결과도 겹치지 않는) 다음 조합으로 바꾼다."""
    rows = src_rows[-WINDOW:]
    lose = bool(picked) and picked[0].get('mode') in ('lose', 'pong')
    ac = [-t for t in acts[-WINDOW:]] if lose else acts[-WINDOW:]
    cols = [[row[i] for row in rows] for i in range(len(src_keys))]
    pool = _search(cols, ac)
    used_idx = {tuple(pk['idx']) for pk in picked}
    used_cols = {tuple(_colors(cols, pk['idx'])) for pk in picked}
    for slot in slots:
        if slot >= len(picked):
            continue
        for _key, comb, n, l4, mx, wins, ccols in pool:
            if tuple(comb) in used_idx or ccols in used_cols:
                continue
            rb = [v == t for v, t in zip(ccols[-RECENT:], ac[-RECENT:]) if v]
            rn, _rl4, rmx = _bet_stats(rb)
            new = {'sources': [src_keys[i] for i in comb], 'idx': list(comb),
                   'bets': n, 'ge4': l4, 'max_lose': mx, 'wins': wins,
                   'recent_bets': rn, 'recent_wins': sum(rb), 'recent_max': rmx, 'own_since': since}
            if slot == 0:   # 첫 칸엔 공통 정보가 붙어 있어 그대로 옮긴다
                for key in ('since_gid', 'mix_rule', 'swapped', 'mix_check', 'replaced', 'mode'):
                    if key in picked[0]:
                        new[key] = picked[0][key]
            picked[slot] = new
            used_idx.add(tuple(comb))
            used_cols.add(ccols)
            break


def combo_color(row, idx):
    """한 회차 소스 튜플에서 조합 색(1/-1) 또는 0."""
    first = row[idx[0]]
    if not first:
        return 0
    for i in idx[1:]:
        if row[i] != first:
            return 0
    return first
