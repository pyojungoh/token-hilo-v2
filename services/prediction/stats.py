"""적중 기록 → 승률·연승/연패. outcomes: 회차 오름차순 True(적중)/False(실패) 목록 (조커·보류는 미리 뺀다)."""


def streaks(outcomes):
    cur_kind, cur_len = None, 0
    max_win = max_lose = run = 0
    prev = None
    for o in outcomes:
        run = run + 1 if o == prev else 1
        prev = o
        if o:
            max_win = max(max_win, run)
        else:
            max_lose = max(max_lose, run)
    if outcomes:
        cur_kind = 'win' if outcomes[-1] else 'lose'
        cur_len = run
    return {'current': {'kind': cur_kind, 'length': cur_len}, 'max_win': max_win, 'max_lose': max_lose}


def _rate(outcomes):
    return round(sum(outcomes) / len(outcomes), 4) if outcomes else None


def summarize(outcomes, recent_n):
    recent = outcomes[-recent_n:]
    return {
        'total': len(outcomes),
        'wins': sum(outcomes),
        'losses': len(outcomes) - sum(outcomes),
        'rate': _rate(outcomes),
        'recent_n': len(recent),
        'recent_rate': _rate(recent),
        **streaks(outcomes),
    }
