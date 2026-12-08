"""연패 긴급 연구용 짧은 지시문.
최근 30칸 색·정/꺽 그래프(왼쪽=최신, 최근일수록 무겁게), 지금 켜진 규칙, 지휘 자리를 넣고
전략과 분석기 교체를 요청한다."""
from config import COMPARE_OFFSET, STREAK_RESEARCH_AT, STREAK_RESEARCH_GRAPH
from services.analysis.flows import color_flow
from services.analysis.segments import segments
from services.prediction.orchestra import SEATS, load_roster
from services.research.flow_snapshot import snapshot as flow_snapshot, text as flow_snap_text
from services.research.registry import registry
from services.research.rules import describe

KO_COLOR = {'RED': 'R', 'BLACK': 'B'}
SEAT_TITLE = {key: title for key, title, _ in SEATS}
ALLOWED = {name for _, _, pool in SEATS for name in pool}


def _color_strip(cards_asc, n):
    flow = color_flow(cards_asc or [])[-n:]
    return ''.join(KO_COLOR.get(color, '?') for _, color in reversed(flow)) or '-'


def _match_sym(card, by_gid):
    m = card.get('match')
    if m is True or m == '정':
        return 'J'
    if m is False or m == '꺽':
        return 'K'
    color = card.get('color')
    prev = by_gid.get((card.get('gameID') or 0) - COMPARE_OFFSET)
    if color in ('RED', 'BLACK') and prev in ('RED', 'BLACK'):
        return 'J' if prev == color else 'K'
    return '?'


def _match_strip(cards_asc, n):
    colored = [c for c in (cards_asc or []) if c.get('color') in ('RED', 'BLACK')]
    by_gid = {c['gameID']: c['color'] for c in colored}
    recent = colored[-n:]
    return ''.join(_match_sym(c, by_gid) for c in reversed(recent)) or '-'


def _length_text(cards_asc, n):
    colors = [c for _, c in color_flow(cards_asc or [])[-n:]]
    runs = []
    for v in colors:
        if runs and runs[-1][0] == v:
            runs[-1][1] += 1
        else:
            runs.append([v, 1])
    return ' '.join(str(k) for _, k in reversed(runs)) or '-'


def _flow_text(cards_asc, n):
    colored = [c for c in (cards_asc or []) if c.get('color') in ('RED', 'BLACK')][-n:]
    segs = segments(color_flow(colored)) if colored else []
    return ' → '.join(
        f"{s['label']}{' (진행)' if s.get('open') else ''}" for s in reversed(segs[-12:])
    ) or '-'


def _rules_text():
    active = registry.active()
    if not active:
        return '없음'
    return '\n'.join(f"- {describe(r)}" for r in active)


def _roster_text():
    roster = load_roster() or {}
    seats = roster.get('seats') or {}
    if not seats:
        return '없음 (아직 지휘 자리 없음)'
    bits = [f"{SEAT_TITLE.get(k, k)}={v}" for k, v in seats.items()]
    reason = roster.get('reason') or ''
    line = ', '.join(bits)
    return f"{line}" + (f" · 이유: {reason}" if reason else '')


def build(cards_asc, streak=None):
    """긴급 연구 brief 전체 문장."""
    n = STREAK_RESEARCH_GRAPH
    n_streak = streak if streak is not None else STREAK_RESEARCH_AT
    color = _color_strip(cards_asc, n)
    match = _match_strip(cards_asc, n)
    lengths = _length_text(cards_asc, n)
    flow = _flow_text(cards_asc, n)
    snap = flow_snap_text(flow_snapshot(cards_asc))
    return (
        f'긴급: {n_streak}연패. 30분·하루 한도 무시. 승률과 무관. 연패를 끊을 전략을 세워라.\n'
        f'## 제일 먼저 볼 것 (왼쪽=가장 최근, 오른쪽=더 과거. 왼쪽일수록 가중치를 크게)\n'
        f'카드 색 {n}칸 (R=빨강 B=검정): {color}\n'
        f'정/꺽 {n}칸 (J=정 K=꺽): {match}\n'
        f'색 구간 길이(왼쪽=최신): {lengths}\n'
        f'흐름: {flow}\n'
        f'## {snap}\n'
        f'## 지금 켜져 있는 연구 규칙\n{_rules_text()}\n'
        f'## 지금 지휘가 앉힌 분석기\n{_roster_text()}\n'
        f'## 해야 할 일\n'
        f'1) 위 30칸 그래프와 지금 흐름 숫자(줄·퐁당·평균 줄·덩어리·간격)를 최근 쪽부터 읽고, '
        f'지금 규칙·자리가 왜 연패를 막지 못했는지 짧게 파악해라.\n'
        f'2) 그 숫자에 맞는 전략을 세우고, 최종 JSON 에 strategy(한국어 한두 문장) 와 '
        f'seats(color/match/balance/shape/research 자리별 분석기 id) 를 반드시 넣어라.\n'
        f'   seats 이름은 지휘 표에 있는 영문 id 만. 빈 자리는 빼도 된다.\n'
        f'   서버가 지금 그림·최근 성적으로 자리를 다시 걸러 내니, 숫자에 안 맞는 자리는 올리지 마라.\n'
        f'3) 규칙(rules)도 내되, 자리 교체가 연패 대응의 핵심이다.\n'
        f'이번 연패에서 연구 한 번. 연구 중에만 쉼. 끝나면 다시 참여.'
    )


def allowed_analyzers():
    return set(ALLOWED)
