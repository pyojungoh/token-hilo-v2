"""퐁당 다음 줄 분석.
퐁당(1개짜리가 연달아 나온 구간)이 끝나고 처음 나오는 줄(2개 이상)이 2개에서 꺾이는지, 3개 이상 줄을 만드는지 본다.
- 퐁당 중(지금 1개, 직전도 1개): 과거 퐁당이 n개째에서 줄로 넘어갔는지 / 퐁당이 계속됐는지 → 같은 색(줄 시작) / 바뀜
- 퐁당 뒤 줄 진행 중(길이 L): 과거 퐁당 뒤 줄이 L보다 길었는지 / 딱 L에서 꺾였는지 → 같은 색 / 바뀜
- 그 외(줄 뒤 상황)는 이 분석 대상이 아니라 보류."""
from config import POST_PONG_RECENT
from services.analysis.segments import runs


def _len_key(n):
    return '2' if n == 2 else ('3' if n == 3 else '4+')


def _history(done):
    """완료 구간 → (퐁당 뒤 줄 목록, 줄로 끝난 퐁당 묶음 길이 목록, 끝에 이어지는 1개짜리 수)."""
    lines, groups, singles = [], [], 0
    for r in done:
        if r['length'] == 1:
            singles += 1
            continue
        if singles:
            groups.append(singles)
            lines.append({'length': r['length'], 'pong': singles, 'value': r['value'],
                          'start': r['start'], 'end': r['end']})
        singles = 0
    return lines, groups, singles


def _decide(a, b, label_a, label_b, min_samples):
    """a = 같은 값 이어짐 근거 수, b = 바뀜 근거 수."""
    if a + b < min_samples or a == b:
        return None, f'{label_a} {a} vs {label_b} {b} → 판단 보류'
    return ('same' if a > b else 'flip'), f'{label_a} {a} vs {label_b} {b}'


def post_pong(flow, min_samples):
    rs = runs(flow)
    if len(rs) < 2:
        return None
    done, cur = rs[:-1], rs[-1]
    lines, groups, trailing = _history(done)
    lengths = [x['length'] for x in lines]

    if trailing and cur['length'] == 1:
        m = trailing
        keep_pong = sum(1 for g in groups if g >= m + 1)
        to_line = sum(1 for g in groups if g == m)
        pick, why = _decide(to_line, keep_pong, f'퐁당 {m}개 뒤 줄 나옴', '퐁당 계속', min_samples)
        state = {'kind': 'in_pong', 'pong': m, 'label': f'퐁당 {m}개 뒤 1개째 (줄이 될지 퐁당이 이어질지)'}
    elif trailing:
        n = cur['length']
        longer = sum(1 for x in lengths if x > n)
        stop = sum(1 for x in lengths if x == n)
        pick, why = _decide(longer, stop, f'{n}개보다 길어짐', f'{n}개에서 꺾임', min_samples)
        state = {'kind': 'post_pong_line', 'pong': trailing, 'line': n,
                 'label': f'퐁당 {trailing}개 뒤 줄 {n}개째'}
    else:
        pick, why = None, '퐁당 뒤 상황 아님'
        state = {'kind': 'other', 'label': '줄 뒤 (퐁당 뒤 아님)'}

    recent = list(reversed(lines[-POST_PONG_RECENT:]))
    repeat = 0
    if recent:
        first = recent[0]['length'] == 2
        for x in recent:
            if (x['length'] == 2) != first:
                break
            repeat += 1
    dist = {k: sum(1 for x in lengths if _len_key(x) == k) for k in ('2', '3', '4+')}
    hazard = [{'pong': n, 'to_line': sum(1 for g in groups if g == n), 'keep': sum(1 for g in groups if g > n)}
              for n in range(1, min(max(groups, default=0), 5) + 1)]
    return {
        'current': {'value': cur['value'], 'length': cur['length'], **state},
        'pick': pick,
        'why': why,
        'samples': len(lines),
        'dist': dist,
        'break2_ratio': round(dist['2'] / len(lines), 3) if lines else None,
        'recent': recent,
        'recent_repeat': repeat,
        'pong_hazard': hazard,
    }


def post_pong_symbols(flow):
    """패턴 검증용 기호 줄: 완료된 퐁당 뒤 줄마다 '2'(2개에서 꺾임) / '3+'(줄 만듦), 회차 = 그 줄이 끝난 회차."""
    lines, _, _ = _history(runs(flow)[:-1])
    return [(x['end'], '2' if x['length'] == 2 else '3+') for x in lines]
