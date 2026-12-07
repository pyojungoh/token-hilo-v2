"""15장 끝의 규칙.
최근에서 15번째·14번째(더 오래되면 13번째)가 같은 색으로 2장 또는 3장 남아 있고,
최근 카드가 줄이면, 같은 과거 장면에서 다음 정/꺽이 무엇이었는지 본다.
꺽꺽·정정·꺽정·정꺽 가운데 가까운 기록이 한쪽으로 몰리면 그 첫 글자에 맞는 색을 고른다.
정 = 15번째 카드와 같은 색, 꺽 = 그 반대."""
from config import BALANCE_DECAY, BALANCE_DECAY_SPAN, TAIL_MIN_N, TAIL_SHARE
from services.prediction.context import opposite

KO = {'RED': '빨강', 'BLACK': '검정'}
PAIRS = ('꺽꺽', '정정', '꺽정', '정꺽')


def _color(by, gid):
    card = by.get(gid)
    if not card or card.get('color') not in ('RED', 'BLACK'):
        return None
    return card['color']


def _tail(by, newest_id):
    """15번째부터 최근 쪽으로 같은 색이 몇 장인지. → (장수, 색)."""
    color = None
    n = 0
    for pos in range(15, 0, -1):
        col = _color(by, newest_id - (pos - 1))
        if col is None:
            break
        if color is None:
            color = col
        elif col != color:
            break
        n += 1
    return n, color


def _open_run(by, newest_id):
    color = _color(by, newest_id)
    if not color:
        return 0, None
    n = 0
    gid = newest_id
    while n < 20:
        if _color(by, gid) != color:
            break
        n += 1
        gid -= 1
    return n, color


def _sym(by, gid):
    cur = _color(by, gid)
    prev = _color(by, gid - 15)
    if not cur or not prev:
        return None
    return '정' if cur == prev else '꺽'


def judge(cards):
    """cards 는 예측 대상 직전까지, 오래된 → 최신. 규칙이 없으면 None."""
    seq = [c for c in cards if isinstance(c.get('gameID'), int)]
    if len(seq) < 20:
        return None
    by = {c['gameID']: c for c in seq}
    events = []
    for i in range(1, len(seq)):
        prev = seq[i - 1]
        tail_n, tail_c = _tail(by, prev['gameID'])
        run_n, run_c = _open_run(by, prev['gameID'])
        if tail_n not in (2, 3) or run_n < 2 or not tail_c or not run_c:
            continue
        sym = _sym(by, seq[i]['gameID'])
        nxt = _sym(by, seq[i + 1]['gameID']) if i + 1 < len(seq) else None
        pair = (sym + nxt) if sym and nxt else None
        if pair not in PAIRS:
            continue
        events.append({
            'end': i, 'tail': tail_n, 'rel': 'same' if run_c == tail_c else 'opp', 'pair': pair, 'sym': sym,
        })
    newest = seq[-1]
    tail_n, tail_c = _tail(by, newest['gameID'])
    run_n, run_c = _open_run(by, newest['gameID'])
    if tail_n not in (2, 3) or run_n < 2 or tail_c not in ('RED', 'BLACK') or run_c not in ('RED', 'BLACK'):
        return None
    rel = 'same' if run_c == tail_c else 'opp'
    same = [e for e in events if e['tail'] == tail_n and e['rel'] == rel]
    scores, den = {}, 0.0
    end = len(seq)
    for e in same:
        weight = BALANCE_DECAY ** (max(0, end - e['end']) / BALANCE_DECAY_SPAN)
        scores[e['pair']] = scores.get(e['pair'], 0.0) + weight
        den += weight
    if len(same) < TAIL_MIN_N or den <= 0:
        return None
    pair = max(scores, key=scores.get)
    share = scores[pair] / den
    if share < TAIL_SHARE:
        return None
    sym = pair[0]
    pick = tail_c if sym == '정' else opposite(tail_c)
    side = '같은 색' if rel == 'same' else '반대 색'
    return {
        'pick': pick,
        'pair': pair,
        'n': len(same),
        'rate': round(share, 2),
        'tail': tail_n,
        'reason': (f'15장 끝 같은색 {tail_n}장({KO[tail_c]}), 최근 {KO[run_c]} {run_n}장째({side}). '
                   f'비슷한 과거 {len(same)}번은 가까울수록 크게 보면 {pair} {round(share * 100)}%. 다음 {sym}'),
    }
