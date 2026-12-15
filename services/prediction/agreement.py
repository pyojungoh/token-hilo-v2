"""분석기 교집합: 두 분석기가 같은 색을 냈던 회차만 모아 그때의 승률을 본다.
각자 승률보다 둘이 겹칠 때 승률이 높으면 그 조합이 '교집합 패턴'."""
from itertools import combinations

from config import AGREE_MIN_SAMPLES, AGREE_TOP


def agreement(records, analyzers):
    """records: 판정 끝난(실제 레드/블랙) 레코드, analyzers: [(이름, 라벨, fn)]."""
    names = [n for n, _, _ in analyzers]
    labels = {n: l for n, l, _ in analyzers}
    order = {n: i for i, n in enumerate(names)}
    s_tot = {n: 0 for n in names}
    s_win = {n: 0 for n in names}
    p_tot, p_win = {}, {}
    for r in records:
        actual = r['actual']
        votes = {v['name']: v['color'] for v in r['votes'] if v['color']}
        groups = {}
        for n, c in votes.items():
            if n in order:
                s_tot[n] += 1
                if c == actual:
                    s_win[n] += 1
                groups.setdefault(c, []).append(n)
        # 같은 색을 낸 분석기끼리만 짝 → 이름 순서는 combinations(names, 2) 와 같게
        for c, g in groups.items():
            if len(g) < 2:
                continue
            g.sort(key=order.get)
            won = c == actual
            for a, b in combinations(g, 2):
                key = (a, b)
                p_tot[key] = p_tot.get(key, 0) + 1
                if won:
                    p_win[key] = p_win.get(key, 0) + 1

    def rate(n):
        return s_win[n] / s_tot[n] if s_tot[n] else None

    rows = []
    for a, b in combinations(names, 2):
        total = p_tot.get((a, b), 0)
        if total < AGREE_MIN_SAMPLES:
            continue
        wins = p_win.get((a, b), 0)
        r = wins / total
        ra, rb = rate(a), rate(b)
        best = max(x for x in (ra, rb) if x is not None)
        rows.append({
            'a': a, 'b': b, 'a_label': labels[a], 'b_label': labels[b],
            'total': total, 'wins': wins, 'rate': round(r, 4),
            'a_rate': ra and round(ra, 4), 'b_rate': rb and round(rb, 4),
            'lift': round(r - best, 4),
        })
    rows.sort(key=lambda x: (x['rate'], x['total']), reverse=True)
    return {'pairs': rows[:AGREE_TOP], 'min_samples': AGREE_MIN_SAMPLES}
