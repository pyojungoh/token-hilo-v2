"""최근 성적: 통계는 쉰 회차 제외, OX 칸에는 쉼도 넣고 테두리로 구분한다. 조커 = 패."""
from services.prediction.stats import streaks


def _mark(r):
    if r.get('actual') == 'JOKER':
        return 'J'
    if r.get('hit') is not None:
        return 'W' if r['hit'] else 'L'
    return None


def bet_outcomes(resolved):
    """회차 오름차순 → 참여만 [{'gameID', 'mark'}] (통계용)."""
    out = []
    for r in resolved:
        if not r.get('pick') or r.get('skip'):
            continue
        m = _mark(r)
        if m:
            out.append({'gameID': r['gameID'], 'mark': m})
    return out


def board_outcomes(resolved):
    """회차 오름차순 → 쉼 포함 [{'gameID', 'mark', 'skip', 'pick'}] (OX 칸용)."""
    out = []
    for r in resolved:
        if not r.get('pick'):
            continue
        m = _mark(r)
        if not m:
            continue
        out.append({
            'gameID': r['gameID'], 'mark': m,
            'skip': bool(r.get('skip')), 'pick': r.get('pick'),
        })
    return out


def bet_record(resolved, n):
    played = bet_outcomes(resolved)[-n:]
    board = board_outcomes(resolved)[-n:]
    hits = [x['mark'] == 'W' for x in played]
    wins = sum(hits)
    return {
        'n': n, 'total': len(played), 'wins': wins, 'losses': len(played) - wins,
        'jokers': sum(1 for x in played if x['mark'] == 'J'),
        'rate': round(wins / len(played), 4) if played else None,
        **streaks(hits),
        # 화면 칸: 왼쪽 = 최신. 쉼도 넣고 skip 표시.
        'marks': [
            {'mark': x['mark'], 'skip': x['skip'], 'pick': x.get('pick')}
            for x in reversed(board)
        ],
        'board_total': len(board),
        'board_skips': sum(1 for x in board if x['skip']),
    }
