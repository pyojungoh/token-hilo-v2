"""[사용자 요청 2026-12-22] 복사 분석기 (감시용 · 실제 배팅에는 안 씀).
'복사' = 같은 모양이 되풀이되는 흐름.
  - same  : 직전 두 줄이 같은 길이(2장 이상) → 이번 줄도 그 길이까지 간다고 봄 (예: 3장 줄, 3장 줄 → 이번도 3장)
  - chunk : 직전 두 줄 덩어리가 그 앞 두 줄 덩어리와 같은 모양 → 이번 줄도 두 줄 전 줄 길이까지 간다고 봄 (예: 2·1·2·1)
매판 픽과 결과를 회차 기록(pattern_rounds)에 남기고, 날마다 적중률을 센다.
백테스트(4일): same 914번 52.7% (날마다 47~55%) · chunk 약 50% → 며칠 지켜본 뒤 분석기 후보에 넣을지 결정."""
from datetime import datetime, timedelta, timezone

KST = timezone(timedelta(hours=9))


def _runs(acts):
    """'RRBBB..'(오래된 → 최신) → 끝난 줄 길이 목록, 지금 줄 색, 지금 줄 길이."""
    runs, cur, c = [], None, 0
    for a in acts or '':
        if a not in ('R', 'B'):
            continue
        if a == cur:
            c += 1
        else:
            if cur is not None:
                runs.append(c)
            cur, c = a, 1
    return runs, cur, c


def read(acts):
    """→ {'kind': 'same'|'chunk'|None, 'L': 목표 줄 길이, 'k': 같은 모양 반복 수, 'pick': 'RED'|'BLACK'|None, 'why': 설명}."""
    runs, cur, c = _runs(acts)
    out = {'kind': None, 'L': None, 'k': 0, 'pick': None, 'why': ''}
    if cur is None or len(runs) < 4:
        return out
    name = {'R': 'RED', 'B': 'BLACK'}
    other = {'R': 'BLACK', 'B': 'RED'}
    L = runs[-1]
    if L >= 2 and runs[-2] == L and c <= L:
        k = 2
        while k < len(runs) and runs[-k - 1] == L:
            k += 1
        pick = name[cur] if c < L else other[cur]
        out.update(kind='same', L=L, k=k, pick=pick,
                   why=f"복사 중 · {L}장 줄 ×{k} → 이번 줄도 {L}장 ({'이어감' if c < L else '끊김'})")
        return out
    if len(runs) >= 4 and runs[-2:] == runs[-4:-2] and not (runs[-1] == 1 and runs[-2] == 1):
        T = runs[-2]
        if c <= T:
            pick = name[cur] if c < T else other[cur]
            shape = '·'.join(str(x) for x in runs[-2:])
            out.update(kind='chunk', L=T, k=2, pick=pick,
                       why=f"복사 중 · {shape} 덩어리 ×2 → 이번 줄 {T}장 ({'이어감' if c < T else '끊김'})")
    return out


def stats(rows):
    """회차 기록 → 날짜별·종류별 적중. rows: pattern_rounds 줄 ({'t','actual','copy':{...}})."""
    days = {}
    for r in rows or []:
        cw = r.get('copy') or {}
        a = r.get('actual')
        if not cw.get('pick') or a not in ('RED', 'BLACK'):
            continue
        d = datetime.fromtimestamp(r.get('t') or 0, KST).strftime('%Y-%m-%d')
        for key in ('all', cw.get('kind') or '?', f"{cw.get('kind')}{min(int(cw.get('L') or 0), 5)}"):
            s = days.setdefault(d, {}).setdefault(key, {'n': 0, 'w': 0, 'max_lose': 0, '_run': 0})
            s['n'] += 1
            if cw['pick'] == a:
                s['w'] += 1
                s['_run'] = 0
            else:
                s['_run'] += 1
                s['max_lose'] = max(s['max_lose'], s['_run'])
    out = {}
    for d, kinds in sorted(days.items()):
        out[d] = {k: {'n': v['n'], 'w': v['w'], 'rate': round(v['w'] / v['n'] * 100, 1) if v['n'] else None,
                      'max_lose': v['max_lose']} for k, v in sorted(kinds.items())}
    return out
