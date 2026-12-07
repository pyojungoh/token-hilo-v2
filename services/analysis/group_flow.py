"""줄·덩어리 흐름 예측.
묶음 = 퐁당 사이에 이어진 줄들. 줄 1개면 '줄', 2개 이상이면 '덩어리'. 묶음 사이에는 항상 퐁당이 있다.
과거 묶음 순서(예: 덩어리 줄 덩어리 줄)에서 직전 m개 묶음과 같은 순서였던 곳의 다음 묶음 줄 수를 모아,
지금 묶음(완료된 줄 k개)이 줄을 하나 더 만들지(같은 값) / 여기서 끝나고 퐁당이 될지(바뀜)를 정한다.
판단 시점은 줄이 막 끝나고 1개째인 카드일 때. 그 외 상황은 다른 분석기 몫이라 보류."""
from config import GROUP_CONTEXT_MAX, GROUP_RECENT
from services.analysis.shapes import split_shapes


def kind_of(count):
    return '줄' if count == 1 else '덩어리'


def _examples(counts, m):
    """직전 m개 묶음 종류가 지금(끝 m개)과 같았던 위치들의 다음 묶음 줄 수."""
    kinds = [kind_of(c) for c in counts]
    ctx = kinds[-m:] if m else []
    out = []
    for j in range(m, len(counts)):
        if kinds[j - m:j] == ctx:
            out.append(counts[j])
    return out


def _streak(kinds):
    if not kinds:
        return None
    n = 1
    for k in reversed(kinds[:-1]):
        if k != kinds[-1]:
            break
        n += 1
    alt = 1
    for a, b in zip(reversed(kinds[:-1]), reversed(kinds[1:])):
        if a == b:
            break
        alt += 1
    return {'kind': kinds[-1], 'same': n, 'alternating': alt if alt >= 3 else 0}


def group_predict(flow, min_samples):
    closed, heights, cur, _ = split_shapes(flow)
    if cur is None:
        return None
    counts = [len(c['heights']) for c in closed]
    kinds = [kind_of(c) for c in counts]
    k = len(heights)
    base = {
        'recent': [{'kind': kind_of(len(c['heights'])), 'heights': c['heights'], 'start': c['start'], 'end': c['end']}
                   for c in reversed(closed[-GROUP_RECENT:])],
        'streak': _streak(kinds),
        'current': {'value': cur['value'], 'length': cur['length'], 'lines': k,
                    'decision': bool(heights) and cur['length'] == 1},
        'groups': len(closed),
    }
    # 다음(지금) 묶음이 줄일지 덩어리일지: 직전 순서가 같은 곳들의 분포 (화면 참고용, k 와 무관)
    outlook = None
    for m in range(min(GROUP_CONTEXT_MAX, len(kinds)), -1, -1):
        ex = _examples(counts, m)
        if len(ex) >= min_samples:
            outlook = {'context': kinds[-m:] if m else [], 'samples': len(ex),
                       'line': sum(1 for c in ex if c == 1), 'chunk': sum(1 for c in ex if c >= 2)}
            break
    base['outlook'] = outlook

    if not base['current']['decision']:
        why = '줄이 막 끝난 1개째가 아님 (줄 길이·퐁당은 다른 분석기 몫)' if heights or cur['length'] >= 2 else '퐁당 중'
        return {**base, 'pick': None, 'why': why, 'match': None}

    for m in range(min(GROUP_CONTEXT_MAX, len(kinds)), -1, -1):
        ex = [c for c in _examples(counts, m) if c >= k]
        more = sum(1 for c in ex if c > k)
        stop = sum(1 for c in ex if c == k)
        if more + stop >= min_samples:
            ctx = kinds[-m:] if m else []
            ctx_text = ' '.join(ctx) if ctx else '전체'
            head = f"직전 묶음 [{ctx_text}] 다음, 줄 {k}개 뒤: 줄 더 {more} vs 퐁당 {stop}"
            pick = None if more == stop else ('same' if more > stop else 'flip')
            return {**base, 'pick': pick, 'why': head if pick else head + ' → 반반 보류',
                    'match': {'context': ctx, 'more': more, 'stop': stop, 'samples': more + stop}}
    return {**base, 'pick': None, 'why': '같은 묶음 순서 표본 부족', 'match': None}
