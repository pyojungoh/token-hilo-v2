"""실시간 흐름 감지. 매 판, 대상 회차 직전 카드만 본다.
그림: 끝난 줄 4개 안에 같은 높이(2 이상)가 두 번 있으면 모양 위주. 예: 3-2-2-2.
규칙: 그 그림이 최근 줄에서 이미 두 번 더 나왔으면, 이어짐/꺾임 규칙을 만들 차례.
연속줄: 지금 줄이 3개 이상이고 직전 3구간 중 2개도 3개 이상.
색을 바꾸는 것은 그림의 이어짐/꺾임이 표본 2개 이상, 60% 이상일 때뿐이다."""
from collections import Counter

from config import (
    REGIME_RULE_PAST, REGIME_RUN_LEN, REGIME_RUN_NEED, REGIME_RUN_OF, REGIME_SEARCH, REGIME_TAIL,
    REGIME_USE_N, REGIME_USE_RATE,
)
from services.analysis.segments import runs

KO = {'RED': '빨강', 'BLACK': '검정'}
_PLAIN = {'name': '보통', 'why': '', 'text': '', 'past': 0, 'color': None, 'lead': None}


def _text(lens):
    return '-'.join(str(x) for x in lens)


def _motif(lens):
    """2 이상인 높이가 두 번 이상이면 그림이 만들어지는 중이다. 1만 반복되는 퐁당은 아니다."""
    return any(n >= 2 for n in Counter(x for x in lens if x >= 2).values())


def _opposite(color):
    return 'BLACK' if color == 'RED' else 'RED'


def _seen(lens, key):
    """꼬리 앞에 같은 그림이 몇 번 있는지. 꼬리 자신은 세지 않는다."""
    k = len(key)
    tail_at = len(lens) - k
    n = 0
    for end in range(k, tail_at + 1):
        if lens[end - k:end] == list(key):
            n += 1
    return n


def _follow(done, lens, key, cur_len):
    """같은 그림 직후 구간이 지금 길이보다 길었으면 이어짐, 딱 그 길이면 꺾임."""
    k = len(key)
    longer = stop = 0
    for j in range(k, len(lens)):
        if lens[j - k:j] != list(key):
            continue
        nxt = done[j]['length']
        if nxt < cur_len:
            continue
        if nxt > cur_len:
            longer += 1
        else:
            stop += 1
    return longer, stop


def sense(flow):
    """색 흐름 [(회차, 색)] → {name, why, text, past, color, lead}.
    name 은 그림 · 규칙 · 연속줄 · 보통. color 가 있으면 그 색을 픽에 쓴다."""
    rs = runs(flow or [])
    if len(rs) < REGIME_RUN_OF + 1:
        return dict(_PLAIN)
    done, cur = rs[:-1], rs[-1]
    lens = [r['length'] for r in done][-REGIME_SEARCH:]
    done = done[-REGIME_SEARCH:]
    tail = lens[-REGIME_TAIL:]
    key = tuple(tail)
    past = _seen(lens, key)
    longer, stop = _follow(done, lens, key, cur['length'])
    run_mode = (cur['length'] >= REGIME_RUN_LEN
                and sum(1 for x in lens[-REGIME_RUN_OF:] if x >= REGIME_RUN_LEN) >= REGIME_RUN_NEED)
    motif = _motif(tail)
    shaped = motif or (past >= 1 and any(x >= 2 for x in tail))
    if run_mode:
        name, lead = '연속줄', 'color'
    elif shaped and past >= REGIME_RULE_PAST:
        name, lead = '규칙', 'shape'
    elif shaped:
        name, lead = '그림', 'shape'
    else:
        return dict(_PLAIN)

    color = None
    n = longer + stop
    if name in ('그림', '규칙') and n >= REGIME_USE_N and max(longer, stop) / n >= REGIME_USE_RATE:
        color = cur['value'] if longer > stop else _opposite(cur['value'])
    why = _why(name, _text(tail), past, cur, longer, stop, color)
    return {'name': name, 'why': why, 'text': _text(tail), 'past': past, 'color': color, 'lead': lead}


def _why(name, text, past, cur, longer, stop, color):
    now = f"지금 {KO.get(cur['value'], cur['value'])} {cur['length']}개째"
    if name == '연속줄':
        return f'연속줄. 직전 {REGIME_RUN_OF}구간 중 {REGIME_RUN_NEED}개 이상이 {REGIME_RUN_LEN}개 이상. {now}'
    head = f'그림 {text}'
    if name == '규칙':
        body = f'{head} 이 앞서 {past}번 나왔다. 이 그림 뒤 규칙을 만들 차례. {now}. 이어짐 {longer} vs 꺾임 {stop}'
    elif past:
        body = f'{head} 이 반복되는 중 (앞서 {past}번). 모양 위주. {now}. 이어짐 {longer} vs 꺾임 {stop}'
    else:
        body = f'{head} 이 만들어지는 중. 모양 위주. 같은 그림이 한 번 더 나오면 규칙을 만든다. {now}'
    if color:
        body += f' → {KO[color]}'
    return body
