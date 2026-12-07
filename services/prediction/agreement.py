"""분석기 교집합: 두 분석기가 같은 색을 냈던 회차만 모아 그때의 승률을 본다.
각자 승률보다 둘이 겹칠 때 승률이 높으면 그 조합이 '교집합 패턴'."""
from itertools import combinations

from config import AGREE_MIN_SAMPLES, AGREE_TOP


def agreement(records, analyzers):
    """records: 판정 끝난(실제 레드/블랙) 레코드, analyzers: [(이름, 라벨, fn)]."""
    names = [n for n, _, _ in analyzers]
    labels = {n: l for n, l, _ in analyzers}
    single = {n: [] for n in names}
    pairs = {p: [] for p in combinations(names, 2)}
    for r in records:
        votes = {v['name']: v['color'] for v in r['votes'] if v['color']}
        for n, c in votes.items():
            if n in single:
                single[n].append(c == r['actual'])
        for a, b in pairs:
            if a in votes and votes.get(b) == votes[a]:
                pairs[(a, b)].append(votes[a] == r['actual'])

    def rate(xs):
        return sum(xs) / len(xs) if xs else None

    rows = []
    for (a, b), xs in pairs.items():
        if len(xs) < AGREE_MIN_SAMPLES:
            continue
        ra, rb = rate(single[a]), rate(single[b])
        best = max(x for x in (ra, rb) if x is not None)
        rows.append({
            'a': a, 'b': b, 'a_label': labels[a], 'b_label': labels[b],
            'total': len(xs), 'wins': sum(xs), 'rate': round(rate(xs), 4),
            'a_rate': ra and round(ra, 4), 'b_rate': rb and round(rb, 4),
            'lift': round(rate(xs) - best, 4),
        })
    rows.sort(key=lambda x: (x['rate'], x['total']), reverse=True)
    return {'pairs': rows[:AGREE_TOP], 'min_samples': AGREE_MIN_SAMPLES}
