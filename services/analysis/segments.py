"""줄·덩어리·퐁당 구간 나누기.
- 같은 값이 2개 이상 이어지면 줄. 줄 하나만 있으면 '1줄', 줄이 2개 이상 연달아 이어지면 'N덩어리'(줄마다 길이 기록).
- 값이 1개씩 바뀌면 퐁당. 연달아 나온 1개짜리 개수가 'N퐁당'.
예: 블랙3·레드1·블랙3 → 1줄, 1퐁당, 1줄 / 레드2 블랙2·레드1 블랙1·레드2 블랙2 → 2덩어리, 2퐁당, 2덩어리."""


def runs(flow):
    """[(회차, 값)] (오름차순) → 같은 값 연속 구간 목록."""
    out = []
    for gid, val in flow:
        if out and out[-1]['value'] == val:
            out[-1]['length'] += 1
            out[-1]['end'] = gid
        else:
            out.append({'value': val, 'length': 1, 'start': gid, 'end': gid})
    return out


def _label(seg):
    if seg['kind'] == 'pong':
        return f"{seg['count']}퐁당"
    if seg['kind'] == 'line':
        return '1줄'
    return f"{seg['count']}덩어리"


def segments(flow):
    """[(회차, 값)] (오름차순) → 구간 목록 (오름차순).
    각 구간: kind('line'|'chunk'|'pong'), count, lengths(줄 길이들), values(각 묶음의 값), start, end, label, open(마지막 구간 = 아직 진행 중)."""
    groups = []
    for r in runs(flow):
        is_line = r['length'] >= 2
        if groups and groups[-1]['_line'] == is_line:
            g = groups[-1]
            g['runs'].append(r)
            g['end'] = r['end']
        else:
            groups.append({'_line': is_line, 'runs': [r], 'start': r['start'], 'end': r['end']})

    out = []
    for g in groups:
        n = len(g['runs'])
        kind = ('line' if n == 1 else 'chunk') if g['_line'] else 'pong'
        seg = {
            'kind': kind,
            'count': n,
            'lengths': [r['length'] for r in g['runs']],
            'values': [r['value'] for r in g['runs']],
            'start': g['start'],
            'end': g['end'],
            'open': False,
        }
        seg['label'] = _label(seg)
        out.append(seg)
    if out:
        out[-1]['open'] = True
    return out
