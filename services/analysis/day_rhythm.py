"""낮게 가다가 장줄이 나오고, 장줄이 이어지다 다시 낮아지는 리듬.
오늘 낮게→장줄이 한 번이라도 있으면 오늘 길이를 쓰고, 없으면 과거 길이를 쓴다.
낮게가 그 길이에 가까워진 뒤 줄이 2개로 붙으면 그 색을 따라간다.
장줄이 오늘(또는 과거) 길이에 닿으면 다시 낮아질 수 있다고 보고 색을 바꾼다.
cards 는 대상 회차 직전까지, 오래된 → 최신."""
from datetime import datetime, timedelta, timezone

from config import (
    DEFAULT_ROUND_SEC, KST_OFFSET_HOURS, RHYTHM_DUE, RHYTHM_LONG, RHYTHM_LOW_MAX, RHYTHM_MIN_LOW,
)
from services.analysis.flows import color_flow
from services.analysis.segments import runs

KST = timezone(timedelta(hours=KST_OFFSET_HOURS))
KO = {'RED': '빨강', 'BLACK': '검정'}
_PLAIN = {'name': '보통', 'why': '', 'color': None, 'low_runs': 0, 'source': ''}


def _median(nums):
    if not nums:
        return None
    ordered = sorted(nums)
    return ordered[len(ordered) // 2]


def _episodes(done):
    """끝난 줄 → 낮게 / 장줄 묶음. 장줄 안의 3개 줄은 장줄 쪽에 붙인다."""
    out = []
    for r in done:
        if r['length'] >= RHYTHM_LONG:
            kind = 'line'
        elif out and out[-1]['kind'] == 'line' and r['length'] >= 3:
            kind = 'line'
        else:
            kind = 'low'
        if out and out[-1]['kind'] == kind:
            out[-1]['runs'].append(r)
        else:
            out.append({'kind': kind, 'runs': [r]})
    return out


def _stats(episodes):
    """낮게 다음에 장줄이 온 경우만. → (낮게 구간 수들, 장줄 길이들, 한 번에 이어진 장줄 개수들)."""
    lows, lengths, bursts = [], [], []
    for i, ep in enumerate(episodes):
        nxt = episodes[i + 1] if i + 1 < len(episodes) else None
        if ep['kind'] == 'low' and nxt and nxt['kind'] == 'line':
            lows.append(len(ep['runs']))
        if ep['kind'] == 'line' and nxt and nxt['kind'] == 'low':
            longs = [r['length'] for r in ep['runs'] if r['length'] >= RHYTHM_LONG]
            if longs:
                lengths.extend(longs)
                bursts.append(len(longs))
    return lows, lengths, bursts


def _split_today(cards, now):
    """(오늘 끝난 줄, 오늘 이전 끝난 줄, 진행 중 줄)."""
    flow = color_flow(cards or [])
    rs = runs(flow)
    if len(rs) < 2:
        return [], [], None
    by_gid = {c['gameID']: c for c in cards}
    last_gid = cards[-1]['gameID']
    today = datetime.fromtimestamp(now, KST).date()

    def is_today(gid):
        card = by_gid.get(gid)
        ts = card.get('at') if card and card.get('at') else now - (last_gid - gid) * DEFAULT_ROUND_SEC
        return datetime.fromtimestamp(ts, KST).date() == today

    done, cur = rs[:-1], rs[-1]
    today_done = [r for r in done if is_today(r['end'])]
    past_done = [r for r in done if not is_today(r['end'])]
    return today_done, past_done, cur


def _choose(today, past):
    if today:
        return _median(today), '오늘', len(today)
    if past:
        return _median(past), '과거', len(past)
    return None, '', 0


def _opposite(color):
    return 'BLACK' if color == 'RED' else 'RED'


def read_rhythm(cards, now):
    """→ {name, why, color, low_runs, source}. color 가 있으면 그 색으로 친다."""
    today_done, past_done, cur = _split_today(cards, now)
    if cur is None:
        return dict(_PLAIN)
    today_eps, past_eps = _episodes(today_done), _episodes(past_done)
    t_low, t_len, t_burst = _stats(today_eps)
    p_low, p_len, p_burst = _stats(past_eps)
    typical_low, src_low, n_low = _choose(t_low, p_low)
    typical_long, src_long, n_long = _choose(t_len, p_len)
    typical_burst, _, _ = _choose(t_burst, p_burst)
    if typical_low is None and typical_long is None:
        return dict(_PLAIN)

    # 오늘 줄이 있으면 오늘만으로 지금 묶음을 본다. 어제 낮게에 오늘 장줄을 붙이지 않는다.
    live = _episodes(today_done) if today_done else _episodes(past_done)
    last = live[-1] if live else None
    low_runs = len(last['runs']) if last and last['kind'] == 'low' else 0
    burst_done = 0
    if last and last['kind'] == 'line':
        burst_done = sum(1 for r in last['runs'] if r['length'] >= RHYTHM_LONG)

    in_line = False
    entered_low = False
    if cur['length'] >= RHYTHM_LONG or (last and last['kind'] == 'line' and cur['length'] >= 3):
        in_line = True
    elif last and last['kind'] == 'line' and cur['length'] <= RHYTHM_LOW_MAX:
        if typical_burst and burst_done >= typical_burst:
            entered_low = True
            low_runs = 1
        elif cur['length'] >= 2:
            in_line = True
    elif cur['length'] <= RHYTHM_LOW_MAX:
        low_runs += 1

    due = None
    if typical_low:
        due = max(RHYTHM_MIN_LOW, round(typical_low * RHYTHM_DUE))

    color = None
    mode = None
    if in_line and typical_long and cur['length'] >= typical_long:
        color, mode = _opposite(cur['value']), 'drop'
    elif in_line and cur['length'] >= 2 and typical_long and cur['length'] < typical_long:
        color, mode = cur['value'], 'ride'
    elif (not in_line) and due and low_runs >= due and cur['length'] >= 2:
        color, mode = cur['value'], 'start'
    elif entered_low:
        color, mode = _opposite(cur['value']), 'low'

    name = '장줄' if in_line else '낮게' if (low_runs or entered_low) else '보통'
    why = _why(name, mode, cur, low_runs, burst_done, typical_low, typical_long, typical_burst,
               src_low or src_long, n_low or n_long, color)
    return {'name': name, 'why': why, 'color': color, 'low_runs': low_runs,
            'source': src_low or src_long}


def _why(name, mode, cur, low_runs, burst_done, typical_low, typical_long, typical_burst, source, n, color):
    now = f"지금 {KO.get(cur['value'], '')} {cur['length']}개째"
    base = f'{source} {n}번'
    if mode == 'start':
        text = f'낮게 {low_runs}구간. {base} 낮게는 보통 {typical_low:.0f}구간 뒤 장줄. {now}라 줄을 따라감'
    elif mode == 'drop':
        text = f'장줄 {cur["length"]}개째. {base} 장줄은 보통 {typical_long:.0f}장에서 낮아짐. {now}'
    elif mode == 'ride':
        text = f'장줄 진행. {base} 장줄은 보통 {typical_long:.0f}장까지 이어짐. {now}라 따라감'
    elif mode == 'low':
        text = (f'장줄이 {burst_done}번 나온 뒤. {base} 장줄은 보통 {typical_burst:.0f}번 뒤 낮아짐. '
                f'{now}라 낮게로 봄')
    elif name == '낮게' and typical_low:
        text = f'낮게 {low_runs}구간. {base} 낮게는 보통 {typical_low:.0f}구간 뒤 장줄이 나올 수 있음. {now}'
    elif name == '장줄' and typical_long:
        text = f'장줄 진행. {base} 장줄은 보통 {typical_long:.0f}장. {now}'
    else:
        return ''
    if color:
        text += f' → {KO[color]}'
    return text
