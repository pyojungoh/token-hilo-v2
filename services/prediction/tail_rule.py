"""15장 끝의 규칙.
최근에서 15번째·14번째(더 오래되면 13번째)가 같은 색으로 2장 또는 3장 남아 있고,
최근 카드가 줄이면, 같은 과거 장면에서 다음 정/꺽이 무엇이었는지 본다.
꺽꺽·정정·꺽정·정꺽 가운데 가까운 기록이 한쪽으로 몰리면 그 첫 글자에 맞는 색을 고른다.
정 = 15번째 카드와 같은 색, 꺽 = 그 반대.

긴 줄(끝 같은색 4장 이상)은 색을 바꾸지 않는다. 대신 그 줄이 과거에 몇 장에서
끊겼는지 모아 둔다. 결과가 줄을 계속 주는 장면을 다음에 반영할 때 쓴다.
"""
from collections import Counter, defaultdict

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
    while n < 40:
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


def _long_breaks(seq, by):
    """끝이 긴 줄(T>=4)로 보였던 연속줄이 결국 몇 장에서 끊겼는지. 끝난 줄만."""
    hist = defaultdict(list)
    built_len = 0
    built_color = None
    seen_t = set()
    for card in seq:
        color = card.get('color')
        if color not in ('RED', 'BLACK'):
            continue
        gid = card['gameID']
        if built_color == color:
            built_len += 1
        else:
            if built_color and built_len >= 4 and seen_t:
                for t in seen_t:
                    if t >= 4:
                        hist[t].append(built_len)
            built_color = color
            built_len = 1
            seen_t = set()
        t_n, t_c = _tail(by, gid)
        if t_n >= 4 and t_c == color:
            seen_t.add(t_n)
    return hist


def _long_info(newest, by, hist, run_n, run_c, tail_n, tail_c):
    """긴 끝 장면의 끊김 기록. 픽은 없다."""
    if tail_n < 4 or not tail_c or run_n < 2 or not run_c:
        return None
    past = list(hist.get(tail_n, []))
    if len(past) < 3:
        for k in (tail_n - 1, tail_n + 1, tail_n - 2, tail_n + 2):
            past.extend(hist.get(k, []))
        past = past[-40:]
    if len(past) < 3:
        why = (f'15장 끝 같은색 {tail_n}장({KO[tail_c]}), 최근 {KO[run_c]} {run_n}장째. '
               f'긴 줄 끊김 기록이 아직 부족')
        return {'tail': tail_n, 'run': run_n, 'break_at': None, 'n': 0, 'why': why}
    typ = sorted(past)[len(past) // 2]
    counts = Counter(past[-24:] if len(past) >= 24 else past)
    mode = max(counts, key=lambda k: (counts[k], -abs(k - typ)))
    same = '같은 색' if run_c == tail_c else '반대 색'
    why = (f'15장 끝 같은색 {tail_n}장({KO[tail_c]}), 최근 {KO[run_c]} {run_n}장째({same}). '
           f'이런 끝이 보였던 긴 줄은 보통 {typ}장에서 끊김(자주 {mode}장, 표본 {len(past)}). '
           f'색은 아직 바꾸지 않음')
    return {'tail': tail_n, 'run': run_n, 'break_at': typ, 'mode': mode, 'n': len(past), 'why': why}


def judge(cards):
    """cards 는 예측 대상 직전까지, 오래된 → 최신.
    2·3장 끝이면 pick. 긴 줄이면 long 기록만. 둘 다 없으면 None."""
    seq = [c for c in cards if isinstance(c.get('gameID'), int)]
    if len(seq) < 20:
        return None
    by = {c['gameID']: c for c in seq}
    hist = _long_breaks(seq, by)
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
    long = _long_info(newest['gameID'], by, hist, run_n, run_c, tail_n, tail_c)

    pick_info = None
    if tail_n in (2, 3) and run_n >= 2 and tail_c in ('RED', 'BLACK') and run_c in ('RED', 'BLACK'):
        rel = 'same' if run_c == tail_c else 'opp'
        same = [e for e in events if e['tail'] == tail_n and e['rel'] == rel]
        scores, den = {}, 0.0
        end = len(seq)
        for e in same:
            weight = BALANCE_DECAY ** (max(0, end - e['end']) / BALANCE_DECAY_SPAN)
            scores[e['pair']] = scores.get(e['pair'], 0.0) + weight
            den += weight
        if len(same) >= TAIL_MIN_N and den > 0:
            pair = max(scores, key=scores.get)
            share = scores[pair] / den
            if share >= TAIL_SHARE:
                sym = pair[0]
                pick = tail_c if sym == '정' else opposite(tail_c)
                side = '같은 색' if rel == 'same' else '반대 색'
                pick_info = {
                    'pick': pick,
                    'pair': pair,
                    'n': len(same),
                    'rate': round(share, 2),
                    'tail': tail_n,
                    'reason': (f'15장 끝 같은색 {tail_n}장({KO[tail_c]}), 최근 {KO[run_c]} {run_n}장째({side}). '
                               f'비슷한 과거 {len(same)}번은 가까울수록 크게 보면 {pair} {round(share * 100)}%. 다음 {sym}'),
                }

    if pick_info:
        if long:
            pick_info['long'] = long
        return pick_info
    if long:
        return {'pick': None, 'tail': tail_n, 'long': long, 'reason': long['why']}
    return None
