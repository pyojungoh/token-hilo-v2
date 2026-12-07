"""AI 에게 줄 학습 구간 요약 (색 구분 없이 모양만): 구간 길이 흐름 + 모양 조건별 '이어짐(같은 색)' 비율.
AI 가 직접 세면 틀리기 쉬워서 서버가 센다. '이어짐' = 다음 카드가 직전 카드와 같은 색."""
from collections import defaultdict


def _table(rows, key_fn, outcome_fn=None, min_n=8):
    outcome_fn = outcome_fn or _same
    agg = defaultdict(lambda: [0, 0])
    for r in rows:
        k = key_fn(r['f'])
        if k is None:
            continue
        a = agg[k]
        a[0] += 1
        a[1] += outcome_fn(r)
    return [{'key': k, 'n': n, 'rate': round(h / n, 3)} for k, (n, h) in sorted(agg.items(), key=lambda x: str(x[0]))
            if n >= min_n]


def _same(r):
    return r['actual'] == r['f']['cur_color']


def _run_flow(train_rows, limit):
    """학습 구간 실제 색 → 구간 길이 (최신 먼저)."""
    lengths = []
    prev = None
    for r in train_rows:
        if r['actual'] == prev:
            lengths[-1] += 1
        else:
            lengths.append(1)
        prev = r['actual']
    return ' '.join(str(n) for n in reversed(lengths[-limit:]))


def _cap(x, m):
    return f'{m}+' if x >= m else str(x)


def _cur(f):
    return f"줄{_cap(f['cur_run'], 4)}개째" if f['cur_run'] >= 2 else '1개째'


def summarize(train_rows, runs_len=120):
    if not train_rows:
        return None
    after_line = lambda f: f['cur_run'] == 1 and f['run_types'][:1] == 'L'  # noqa: E731
    return {
        'n': len(train_rows),
        'runs': _run_flow(train_rows, runs_len),
        'same_rate': round(sum(_same(r) for r in train_rows) / len(train_rows), 3),
        'by_cur_run': _table(train_rows, lambda f: _cap(f['cur_run'], 6)),
        'by_pong_len': _table(train_rows, lambda f: _cap(f['pong_len'], 6) if f['pong_len'] else None),
        'by_types_cur': _table(train_rows, lambda f: f"{f['run_types'][:3]}|{_cur(f)}"),
        'after_line': _table(train_rows, lambda f: f"묶음 {_cap(f['chunk_lines'], 3)}줄 끝 (직전 줄 {_cap(f['prev_runs'][0], 4)}개)"
                             if after_line(f) else None),
        'after_line_groups': _table(train_rows, lambda f: f"묶음 {_cap(f['chunk_lines'], 3)}줄 끝, 그 전 묶음 "
                                    f"{_cap(f['groups'][0], 3) if f['groups'] else '-'}줄" if after_line(f) else None),
        'in_chunk': _table(train_rows, lambda f: f"묶음 {_cap(f['chunk_lines'], 3)}번째 줄 {_cap(f['cur_run'], 4)}개째"
                           if f['cur_run'] >= 2 else None),
        'by_groups2': _table(train_rows, lambda f: f"{'-'.join(_cap(g, 3) for g in f['groups'][:2])}|{_cur(f)}"
                             if len(f['groups']) >= 2 else None),
        'by_phases2': _table(train_rows, lambda f: '←'.join(f['phases'][:2]) + f'|{_cur(f)}' if f['phases'] else None),
        'by_last_rel4': _table(train_rows, lambda f: f['last_rel'][:4]),
        'by_match3': _table(train_rows, lambda f: f['match_last'][:3] or None,
                            lambda r: r['compare'] is not None and r['actual'] == r['compare']),
    }
