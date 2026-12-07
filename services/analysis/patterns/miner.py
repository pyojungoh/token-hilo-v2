"""기호 줄에서 일정한 패턴 찾기 (어떤 흐름이든 같은 방식).
- 규칙: 직전 k개 기호(문맥) → 다음 기호 분포. 표본이 충분하고 한쪽으로 쏠린 것만 규칙으로 본다.
- 주기: p칸 전 기호와 같은 비율. 우연히 같을 확률(기호 비율 제곱합)보다 얼마나 높은지/낮은지.
- 예측: 지금 끝의 문맥과 같은 과거 문맥들에서 다음 기호가 가장 쏠렸던 k를 고른다."""
from collections import Counter, defaultdict


def context_counts(syms, k):
    table = defaultdict(Counter)
    for i in range(k, len(syms)):
        table[tuple(syms[i - k:i])][syms[i]] += 1
    return table


def _best(counter):
    total = sum(counter.values())
    pick, n = counter.most_common(1)[0]
    return pick, n / total, total


def rules(syms, max_k, min_support, min_conf, limit):
    out = []
    for k in range(1, max_k + 1):
        for ctx, counter in context_counts(syms, k).items():
            pick, conf, support = _best(counter)
            if support >= min_support and conf >= min_conf:
                out.append({'k': k, 'context': list(ctx), 'next': pick, 'conf': round(conf, 3),
                            'support': support, 'counts': dict(counter)})
    out.sort(key=lambda r: (r['conf'], r['support'], -r['k']), reverse=True)
    return out[:limit]


def predict(syms, max_k, min_support):
    """지금 끝 문맥 기준 다음 기호. 표본 min_support 이상인 k 중 가장 쏠린 것 (같으면 짧은 문맥)."""
    best = None
    for k in range(1, max_k + 1):
        if len(syms) <= k:
            break
        ctx = tuple(syms[-k:])
        counter = context_counts(syms, k).get(ctx)
        if not counter:
            continue
        pick, conf, support = _best(counter)
        if support < min_support:
            continue
        if best is None or conf > best['conf']:
            best = {'k': k, 'context': list(ctx), 'pick': pick, 'conf': round(conf, 3),
                    'support': support, 'counts': dict(counter)}
    return best


def periodicity(syms, max_p):
    """p칸 전과 같은 비율. diff = 같은 비율 - 우연 기대값 (+면 p주기 반복, -면 p칸마다 뒤집힘)."""
    n = len(syms)
    if n < 4:
        return []
    freq = Counter(syms)
    chance = sum((c / n) ** 2 for c in freq.values())
    out = []
    for p in range(1, max_p + 1):
        pairs = n - p
        if pairs < 3:
            break
        same = sum(1 for i in range(p, n) if syms[i] == syms[i - p])
        agree = same / pairs
        out.append({'p': p, 'agree': round(agree, 3), 'chance': round(chance, 3),
                    'diff': round(agree - chance, 3), 'pairs': pairs})
    return out


def frequencies(syms):
    n = len(syms)
    return [{'key': k, 'count': c, 'ratio': round(c / n, 3)} for k, c in Counter(syms).most_common()] if n else []
