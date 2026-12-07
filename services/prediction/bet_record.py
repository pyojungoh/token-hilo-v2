"""실제로 친 회차만의 최근 성적: 쉰 회차는 빼고, 친 회차에 조커가 나오면 패로 센다."""
from services.prediction.stats import streaks


def bet_outcomes(resolved):
    """회차 오름차순 → [{'gameID', 'mark': 'W'|'L'|'J'}] (J = 조커로 패)."""
    out = []
    for r in resolved:
        if not r.get('pick') or r.get('skip'):
            continue
        if r['actual'] == 'JOKER':
            out.append({'gameID': r['gameID'], 'mark': 'J'})
        elif r.get('hit') is not None:
            out.append({'gameID': r['gameID'], 'mark': 'W' if r['hit'] else 'L'})
    return out


def bet_record(resolved, n):
    rows = bet_outcomes(resolved)[-n:]
    hits = [x['mark'] == 'W' for x in rows]
    wins = sum(hits)
    return {
        'n': n, 'total': len(rows), 'wins': wins, 'losses': len(rows) - wins,
        'jokers': sum(1 for x in rows if x['mark'] == 'J'),
        'rate': round(wins / len(rows), 4) if rows else None,
        **streaks(hits),
        'marks': [x['mark'] for x in reversed(rows)],
    }
