"""15장 색 밸런스. 기준 색은 없다.
- 15장 안에서 어느 색이 많고, 어느 색이 줄어드는지 본다.
- 7:8, 8:7처럼 가운데에 머무는 동안은 그 자체를 흐름으로 본다.
  비슷한 길이의 가운데가 다음에 어느 색으로 갔는지, 가까운 기록일수록 크게 센다.
  회차가 쌓일수록 그 표본이 늘어 판단이 바뀐다.
- 많은 쪽이 장줄로 이어지는 동안은 그 색이 계속 나올 쪽으로 본다.
  최근 장줄 길이에 닿으면 밸런스가 되돌아오는 쪽으로 미리 본다.
조커는 개수와 줄에서 건너뛴다. colors 는 오래된 → 최신."""
from collections import deque

from config import (
    BALANCE_DECAY, BALANCE_DECAY_SPAN, BALANCE_LONG, BALANCE_MIDDLE_GAP, BALANCE_PHASE_DIFF, BALANCE_PIVOT,
    BALANCE_SERIES, BALANCE_TREND_BACK, BALANCE_TREND_MIN, BALANCE_TURN_MIN_N, BALANCE_WINDOW,
)

KO = {'RED': '빨강', 'BLACK': '검정'}
MODE_LABEL = {'keep': '기울기 유지', 'turn': '밸런스 되돌아옴', 'lead': '많은 쪽 유지',
              'middle': '가운데 유지', 'middle_break': '가운데에서 이탈'}


def _other(color):
    return 'BLACK' if color == 'RED' else 'RED'


def _card_weight(age):
    """age 0 = 가장 최근. 7번째 카드(age 6)는 최근 카드의 절반, 그보다 오래된 카드는 더 작다."""
    return BALANCE_DECAY ** (age / max(1, BALANCE_PIVOT - 1))


def _weighted(window):
    """window 는 오래된 → 최신. 조커는 빼며, 최근 색이 7번째 카드보다 무겁다."""
    red = black = 0.0
    n = len(window)
    for i, color in enumerate(window):
        weight = _card_weight(n - 1 - i)
        if color == 'RED':
            red += weight
        elif color == 'BLACK':
            black += weight
    return red, black


def _weighted_lead(red, black):
    total = red + black
    if total <= 0:
        return None
    gap = BALANCE_PHASE_DIFF / BALANCE_WINDOW
    if (red - black) / total >= gap:
        return 'RED'
    if (black - red) / total >= gap:
        return 'BLACK'
    return None


def _weighted_fade(red, black, prev_red, prev_black):
    prev = prev_red + prev_black
    if prev <= 0:
        return None, None
    scale = BALANCE_TREND_MIN / BALANCE_WINDOW
    dred, dblack = (red - prev_red) / prev, (black - prev_black) / prev
    if dred <= -scale and dred < dblack:
        return 'RED', 'BLACK'
    if dblack <= -scale and dblack < dred:
        return 'BLACK', 'RED'
    return None, None


def _lead(red, black):
    diff = red - black
    if diff >= BALANCE_PHASE_DIFF:
        return 'RED'
    if -diff >= BALANCE_PHASE_DIFF:
        return 'BLACK'
    return None


def _fade_grow(red, black, prev_red, prev_black):
    dred, dblack = red - prev_red, black - prev_black
    if dred <= -BALANCE_TREND_MIN and dred < dblack:
        return 'RED', 'BLACK'
    if dblack <= -BALANCE_TREND_MIN and dblack < dred:
        return 'BLACK', 'RED'
    return None, None


def _typical(finished, end):
    """끝난 장줄 길이의 가중 평균. 방금 끝난 줄일수록 무겁다."""
    num = den = 0.0
    for run in finished:
        age = max(0, end - run['end'])
        weight = BALANCE_DECAY ** (age / BALANCE_DECAY_SPAN)
        num += run['length'] * weight
        den += weight
    if not den:
        return None
    return num / den


def _middle(red, black):
    total = red + black
    return total >= 12 and abs(red - black) <= BALANCE_MIDDLE_GAP


def _slight(red, black):
    if red > black:
        return 'RED'
    if black > red:
        return 'BLACK'
    return None


def _bucket(length):
    if length <= 3:
        return 0
    if length <= 7:
        return 1
    return 2


def _weigh(rows, end, value_of):
    """rows 의 value 를 가까운 것일수록 크게 평균·득표. → (가중평균 또는 None, 득표 dict, 개수)."""
    scores, den, n = {}, 0.0, 0
    for row in rows:
        weight = BALANCE_DECAY ** (max(0, end - row['end']) / BALANCE_DECAY_SPAN)
        val = value_of(row)
        scores[val] = scores.get(val, 0.0) + weight
        den += weight
        n += 1
    return den, scores, n


def _lean(scores, den, n):
    if n < BALANCE_TURN_MIN_N or den <= 0:
        return None, None
    color = max(scores, key=scores.get)
    share = scores[color] / den
    if color not in ('RED', 'BLACK') or share < 0.54 or scores.get('RED') == scores.get('BLACK'):
        return None, None
    return color, round(share, 2)


def _memory(events, end, length, slight):
    """같은 가운데 길이대·같은 8장 쪽에서 다음에 나온 색. 가까울수록 크다."""
    same = [e for e in events if _bucket(e['length']) == _bucket(length) and e['slight'] == slight]
    den, scores, n = _weigh(same, end, lambda e: e['next'])
    color, share = _lean(scores, den, n)
    if not color:
        return None
    return {'pick': color, 'n': n, 'rate': share,
            'label': f'비슷한 가운데 {n}번, 가까울수록 크게 보면 {KO[color]} {round(share * 100)}%'}


def _judge(red, black, prev_red, prev_black, run_color, run_len, finished, end, mid_len=0, spells=(), memory=None,
          w_red=None, w_black=None, prev_w_red=None, prev_w_black=None):
    if w_red is None:
        fade, grow = _fade_grow(red, black, prev_red, prev_black)
        lead = _lead(red, black)
        lean = ''
    else:
        fade, grow = _weighted_fade(w_red, w_black, prev_w_red, prev_w_black)
        lead = _weighted_lead(w_red, w_black)
        total = (w_red or 0) + (w_black or 0)
        side = 'RED' if (w_red or 0) >= (w_black or 0) else 'BLACK'
        share = round(max(w_red or 0, w_black or 0) / total * 100) if total else 0
        lean = f' 7번째 카드는 최근 카드의 절반만 쳐 최근 색 기준 {KO[side]} {share}%.'
    mid_typical = None
    typical = _typical(finished, end)
    n = len(finished)
    due = (run_color in ('RED', 'BLACK') and run_len >= BALANCE_LONG and n >= BALANCE_TURN_MIN_N
           and typical is not None and run_len + 1 >= typical and run_color in (lead, grow))
    counts = f'빨강 {red} · 검정 {black}'
    usual = (f'최근 장줄 {n}개는 보통 {typical:.1f}장에서 색이 바뀌었다 (가까울수록 크게)'
             if typical is not None else '비교할 장줄이 아직 적다')
    if due:
        pick, mode = _other(run_color), 'turn'
        why = f'{KO[run_color]} 줄 {run_len}장째. {usual}. {counts}.{lean} → 밸런스가 {KO[pick]} 쪽으로 되돌아올 쪽으로 본다'
    elif _middle(red, black):
        slight = _slight(red, black)
        den, scores, n_spells = _weigh(spells, end, lambda s: s['color'])
        mid_typical = None
        if spells and den:
            num = sum(spell['length'] * (BALANCE_DECAY ** (max(0, end - spell['end']) / BALANCE_DECAY_SPAN))
                      for spell in spells)
            mid_typical = num / den
        late = mid_typical is not None and n_spells >= BALANCE_TURN_MIN_N and mid_len + 1 >= mid_typical
        learned = memory['pick'] if memory else None
        break_color, _share = _lean(scores, den, n_spells)
        usual = (f'가운데는 보통 {mid_typical:.1f}장 유지되다 이탈 (가까운 기록일수록 크게, {n_spells}번)'
                 if mid_typical is not None else '비교할 가운데 구간이 아직 적다')
        if late:
            pick = learned or break_color or slight
            mode = 'middle_break'
            side = KO[pick] if pick else '어느 쪽'
            why = f'가운데 {red}:{black}이 {mid_len}장째. {usual}. {side}으로 벗어나는 쪽으로 본다'
        elif learned:
            pick, mode = learned, 'middle'
            why = f'가운데 {red}:{black}이 {mid_len}장째. {memory["label"]}. {usual}'
        elif slight:
            pick, mode = slight, 'middle'
            why = f'가운데 {red}:{black}이 {mid_len}장째 유지. {usual}. 아직 이탈 전이니 {KO[slight]} 8장 쪽 흐름'
        else:
            pick, mode = None, 'middle'
            why = f'가운데 {red}:{black}이 {mid_len}장째. {usual}. 어느 쪽으로 기우는지 아직 없다'
    elif grow and (grow == lead or fade):
        pick, mode = grow, 'keep'
        shrink = f'{KO[fade]}이 줄고 ' if fade else ''
        if run_color == grow:
            line = f' {KO[grow]} 줄 {run_len}장째.'
        elif run_color:
            line = f' 방금 {KO[run_color]} {run_len}장이 나왔지만 15장 기울기는 아직 {KO[grow]}이다.'
        else:
            line = ''
        why = f'15장 개수는 {counts}.{lean} {shrink}{line} {usual} → 최근 색인 {KO[pick]}이 더 이어질 쪽으로 본다'
    elif lead:
        pick, mode = lead, 'lead'
        why = f'15장 개수는 {counts}.{lean} 줄어드는 색은 없고, 최근 쪽에 많은 {KO[lead]}이 유지될 쪽으로 본다'
    else:
        pick, mode = None, 'none'
        why = f'{counts}. 한쪽으로 기울거나 줄어드는 색이 없어 보류'
    return {'red': red, 'black': black, 'lead': lead, 'fade': fade, 'grow': grow,
            'run_color': run_color, 'run_len': run_len, 'typical': None if typical is None else round(typical, 2),
            'line_n': n, 'due': due, 'middle': _middle(red, black),
            'middle_len': mid_len if _middle(red, black) else 0,
            'middle_typical': round(mid_typical, 2) if _middle(red, black) and mid_typical is not None else None,
            'memory': memory, 'mode': mode, 'pick': pick, 'why': why}


def _walk(colors):
    """한 번 훑어 현재 판단, 과거 적중, 밸런스 흐름, 최근 장줄을 만든다."""
    window, red, black = deque(), 0, 0
    snaps = []
    run_color, run_len = None, 0
    finished, spells, events = [], [], []
    mid_len = 0
    rule = [0, 0]
    modes = {k: [0, 0] for k in MODE_LABEL}
    by_lead = {}
    for i, color in enumerate(colors):
        if i >= BALANCE_WINDOW + BALANCE_TREND_BACK and color in ('RED', 'BLACK'):
            cur_r, cur_b, cur_wr, cur_wb = snaps[-1]
            prev_r, prev_b, prev_wr, prev_wb = snaps[-1 - BALANCE_TREND_BACK]
            st = _judge(cur_r, cur_b, prev_r, prev_b, run_color, run_len, finished, i, mid_len, spells,
                        w_red=cur_wr, w_black=cur_wb, prev_w_red=prev_wr, prev_w_black=prev_wb)
            if _middle(cur_r, cur_b):
                events.append({'length': mid_len, 'slight': _slight(cur_r, cur_b), 'next': color, 'end': i})
            if st['pick']:
                rule[1] += 1
                rule[0] += st['pick'] == color
                if st['mode'] in modes:
                    modes[st['mode']][1] += 1
                    modes[st['mode']][0] += st['pick'] == color
            if st['lead']:
                cell = by_lead.setdefault(max(cur_r, cur_b), [0, 0])
                cell[1] += 1
                cell[0] += color == st['lead']
        window.append(color)
        if color == 'RED':
            red += 1
        elif color == 'BLACK':
            black += 1
        if len(window) > BALANCE_WINDOW:
            old = window.popleft()
            if old == 'RED':
                red -= 1
            elif old == 'BLACK':
                black -= 1
        if len(window) >= BALANCE_WINDOW:
            wr, wb = _weighted(window)
            snaps.append((red, black, wr, wb))
        else:
            snaps.append(None)
        if len(window) >= BALANCE_WINDOW:
            if _middle(red, black):
                mid_len += 1
            else:
                if mid_len and color in ('RED', 'BLACK'):
                    spells.append({'length': mid_len, 'color': color, 'end': i + 1})
                mid_len = 0
        if color not in ('RED', 'BLACK'):
            continue
        if color == run_color:
            run_len += 1
        else:
            if run_color and run_len >= BALANCE_LONG:
                finished.append({'color': run_color, 'length': run_len, 'end': i})
            run_color, run_len = color, 1
    current = None
    if len(colors) >= BALANCE_WINDOW + BALANCE_TREND_BACK and snaps[-1]:
        cur_r, cur_b, cur_wr, cur_wb = snaps[-1]
        prev_r, prev_b, prev_wr, prev_wb = snaps[-1 - BALANCE_TREND_BACK]
        memory = _memory(events, len(colors), mid_len, _slight(cur_r, cur_b)) if _middle(cur_r, cur_b) else None
        current = _judge(cur_r, cur_b, prev_r, prev_b, run_color, run_len, finished, len(colors),
                         mid_len, spells, memory, cur_wr, cur_wb, prev_wr, prev_wb)
        current['w_red'] = round(cur_wr, 2)
        current['w_black'] = round(cur_wb, 2)
        current['leaving'] = colors[-BALANCE_WINDOW]
        current['lines'] = [{'color': r['color'], 'length': r['length']} for r in reversed(finished[-8:])]
        current['middles'] = [{'color': s['color'], 'length': s['length']} for s in reversed(spells[-8:])]
    full = [s for s in snaps if s]
    series = [{'red': r, 'black': b} for r, b, _wr, _wb in reversed(full[-BALANCE_SERIES:])]
    return current, rule, modes, by_lead, series


def _rate(hits, n):
    return round(hits / n, 4) if n else None


def state_at(colors, end):
    """colors[:end] 까지 본 밸런스 판단. 기록이 모자라면 None."""
    current, *_ = _walk(colors[:end])
    return current


def balance(cards_asc):
    colors = [c.get('color') for c in cards_asc]
    current, rule, modes, by_lead, series = _walk(colors)
    if not current:
        return None
    if current['middle']:
        lead_label = f"가운데 {current['middle_len']}장째"
    else:
        lead_label = f"{KO[current['lead']]}이 많음" if current['lead'] else '균형'
    fade_label = f"{KO[current['fade']]}이 줄어드는 중" if current['fade'] else '줄어드는 색 없음'
    verify = {
        'rule': {'n': rule[1], 'hits': rule[0], 'rate': _rate(rule[0], rule[1])},
        'by_mode': [{'key': k, 'label': MODE_LABEL[k], 'n': n, 'rate': _rate(h, n)}
                    for k, (h, n) in modes.items()],
        'by_lead': [{'key': k, 'label': f'많은 쪽 {k}장', 'n': n, 'rate': _rate(h, n)}
                    for k, (h, n) in sorted(by_lead.items())],
    }
    return {**current, 'window': BALANCE_WINDOW, 'trend_back': BALANCE_TREND_BACK,
            'phase_label': lead_label, 'dir_label': fade_label, 'series': series,
            'verify': verify, 'cards': len(colors)}
