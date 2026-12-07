"""색 줄 → 정/꺽 영향 분석.
같은 색 연속 구간(색 줄) 안의 카드들이 정/꺽으로 어떻게 나왔는지(예: 레드4 → 정꺽정꺽 / 정정꺽꺽 / 정정정정)를
과거 같은 길이의 색 줄과 비교하고, 지금 상황(색 줄 N개째 + 지금까지 정/꺽)에서 다음 카드 정/꺽이 어떻게 나왔는지 센다.
조커는 색 흐름에서 건너뛴다. 정/꺽 미확인 카드는 '?'."""
from collections import Counter

from config import RUN_IMPACT_LENGTH_CAP, RUN_IMPACT_RECENT

MATCH_SYMBOL = {True: '정', False: '꺽'}


def color_runs(cards_asc):
    """회차 오름차순 카드 → 색 줄 목록 [{color, length, pattern, start, end}]."""
    out = []
    for c in cards_asc:
        color = c.get('color')
        if color not in ('RED', 'BLACK'):
            continue
        sym = MATCH_SYMBOL.get(c.get('match'), '?')
        if out and out[-1]['color'] == color:
            r = out[-1]
            r['length'] += 1
            r['pattern'] += sym
            r['end'] = c['gameID']
        else:
            out.append({'color': color, 'length': 1, 'pattern': sym, 'start': c['gameID'], 'end': c['gameID']})
    return out


def pattern_type(pattern):
    """정/꺽 문자열 → 줄형(정정정) / 퐁당형(정꺽정) / 2개씩형(정정꺽꺽) / 혼합 / 단일 / 미확인."""
    if '?' in pattern:
        return '미확인'
    if len(pattern) == 1:
        return '단일'
    if len(set(pattern)) == 1:
        return '줄형'
    if all(a != b for a, b in zip(pattern, pattern[1:])):
        return '퐁당형'
    blocks = []
    for ch in pattern:
        if blocks and blocks[-1][0] == ch:
            blocks[-1][1] += 1
        else:
            blocks.append([ch, 1])
    inner = [n for _, n in blocks[1:-1]]
    if all(n == 2 for n in inner) and blocks[0][1] <= 2 and blocks[-1][1] <= 2:
        return '2개씩형'
    return '혼합'


def _counts(items):
    total = len(items)
    return [{'key': k, 'count': n, 'ratio': round(n / total, 3)} for k, n in Counter(items).most_common()] if total else []


def _length_key(n):
    return min(n, RUN_IMPACT_LENGTH_CAP)


def _same_length(done, length, color):
    """완료된 색 줄 중 같은 길이(상한 이상은 묶음). color=None 이면 색 무관."""
    key = _length_key(length)
    picked = [r for r in done if _length_key(r['length']) == key and (color is None or r['color'] == color)]
    recent = list(reversed(picked[-RUN_IMPACT_RECENT:]))
    repeat = 0
    if recent:
        first = pattern_type(recent[0]['pattern'])
        for r in recent:
            if pattern_type(r['pattern']) != first:
                break
            repeat += 1
    return {
        'length': key,
        'capped': key == RUN_IMPACT_LENGTH_CAP,
        'color': color,
        'samples': len(picked),
        'patterns': _counts([r['pattern'] for r in picked]),
        'types': _counts([pattern_type(r['pattern']) for r in picked]),
        'recent': [{**{k: r[k] for k in ('color', 'length', 'pattern', 'start', 'end')},
                    'type': pattern_type(r['pattern'])} for r in recent],
        'recent_repeat': repeat,
    }


def _next_after(all_runs, done_index, length, prefix):
    """지금과 같은 상황(색 줄 length개째, 그 구간 정/꺽이 prefix)이었던 과거 시점에서 바로 다음 카드의 정/꺽.
    basis 'prefix' = 길이+정/꺽 일치, 'length' = 길이만 일치. 다음 카드가 같은 색(줄 이어짐)인지도 센다."""
    by_prefix, by_length = [], []
    for i in range(done_index):
        r = all_runs[i]
        if r['length'] < length:
            continue
        if r['length'] > length:
            nxt_sym, cont = r['pattern'][length], True
        elif i + 1 < len(all_runs):
            nxt_sym, cont = all_runs[i + 1]['pattern'][0], False
        else:
            continue
        item = (nxt_sym, cont)
        by_length.append(item)
        if r['pattern'][:length] == prefix:
            by_prefix.append(item)

    def summary(items):
        known = [s for s, _ in items if s != '?']
        return {
            'samples': len(items),
            'match': _counts(known),
            'continue_ratio': round(sum(1 for _, c in items if c) / len(items), 3) if items else None,
        }

    return {'prefix': summary(by_prefix), 'length': summary(by_length)}


def _by_length_table(done):
    rows = []
    for n in range(1, RUN_IMPACT_LENGTH_CAP + 1):
        row = {'length': n, 'capped': n == RUN_IMPACT_LENGTH_CAP}
        for color in ('RED', 'BLACK'):
            picked = [r['pattern'] for r in done if _length_key(r['length']) == n and r['color'] == color]
            row[color] = {'samples': len(picked), 'patterns': _counts(picked)[:4],
                          'types': _counts([pattern_type(p) for p in picked])[:3]}
        rows.append(row)
    return rows


def run_impact(cards_asc):
    """회차 오름차순 카드 → 현재 색 줄과 정/꺽 영향 요약 (마지막 색 줄은 진행 중이라 통계에서 뺀다)."""
    all_runs = color_runs(cards_asc)
    if not all_runs:
        return None
    current = all_runs[-1]
    done = all_runs[:-1]
    return {
        'current': {**current, 'type': pattern_type(current['pattern'])},
        'same_color': _same_length(done, current['length'], current['color']),
        'any_color': _same_length(done, current['length'], None),
        'next': _next_after(all_runs, len(all_runs) - 1, current['length'], current['pattern']),
        'by_length': _by_length_table(done),
        'runs_total': len(done),
    }
