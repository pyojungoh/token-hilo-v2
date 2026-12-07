"""감독 질문: 다음 색을 묻지 않고, 지금 맡겨야 할 분석기 이름만 받는다."""
import json
import re

from config import LLM_FLOW_LEN, SUPERVISOR_TOP
from services.prediction.orchestra import SEATS
from services.prediction.situation import STATES

SHORT = {'RED': 'R', 'BLACK': 'B'}


def build_prompt(rec, colors_desc, labels, table, lessons='', balance_why=''):
    """자리마다 분석기 하나를 앉히는 지휘 질문. 예전 이름과 같은 함수다."""
    return build_conductor_prompt(rec, colors_desc, labels, table, lessons, balance_why)


def build_conductor_prompt(rec, colors_desc, labels, table, lessons='', balance_why=''):
    """table: [{name, wins, n, rate}] 최근 성적. 대상 회차 직전 정보만.
    lessons 는 지난 자리 질문이 맞았는지다. 회차가 쌓이면 이 문단이 길어진다."""
    flow = ''.join(SHORT.get(c, 'J') for c in colors_desc[:LLM_FLOW_LEN])
    by_rate = {r['name']: r for r in table}
    lines = []
    for v in rec['votes']:
        stat = by_rate.get(v['name'])
        rate = f"{stat['wins']}/{stat['n']} ({round(stat['rate'] * 100)}%)" if stat else '최근 투표 없음'
        lines.append(f"- {v['name']} ({labels.get(v['name'], v['name'])}): 이번 {v['color'] or '보류'}, 최근 {rate}")
    final = rec.get('final') or {}
    memory = lessons or '아직 결과가 확인된 지휘가 없다. 이번 자리 배정이 맞으면 다음 질문에 이유와 함께 남는다.'
    burst_n = rec.get('bursts') or 0
    burst = (f"\n최근 30판에 3연패가 {burst_n}번 났다. 지금 자리 배치를 유지하지 말고 다른 분석기로 바꿔라."
             if burst_n >= 2 else '')
    sensed = rec.get('regime') or {}
    if sensed.get('name') in ('그림', '규칙'):
        burst += f"\n실시간 감지: {sensed.get('why')} 모양 자리에는 picture_color 를 우선해라."
    elif sensed.get('name') == '연속줄':
        burst += f"\n실시간 감지: {sensed.get('why')} 색 줄 자리에는 color_run 을 우선해라."
    rhythm = rec.get('rhythm') or {}
    if rhythm.get('why'):
        burst += f"\n오늘 패턴: {rhythm.get('why')}"
    balance = balance_why or '15장 밸런스 기록이 아직 부족하다'
    seats = '\n'.join(f"- {key} ({title}): {', '.join(pool)}" for key, title, pool in SEATS)
    return f"""너는 토큰 하이로우 예측의 지휘다. 다음 카드 색을 직접 고르지 마라.
색 줄, 정/꺽, 15장, 모양, 연구 자리에 분석기를 하나씩만 앉혀라. 빈 자리는 빼라.
최근 50회 성적을 최근 100회보다 크게 보고, 어제보다 오늘 흐름에 맞는 분석기를 앉아라.
모델 가중치는 바뀌지 않는다. 네 기억은 아래 '지난 지휘'다. 맞았던 자리 배정을 우선하고, 틀렸던 배정은 반복하지 마라.
도구는 쓰지 마라. 이름(id)은 표에 있는 영문만 써라.

자리:
{seats}

최근 카드 (왼쪽이 최신, R=빨강 B=검정 J=조커): {flow}
상황: {STATES.get(rec.get('state'), '-')}
지금 자동 전환 픽: {final.get('pick')} ({final.get('method')})
15장 밸런스: {balance}

지난 지휘 (위쪽이 최근):
{memory}{burst}

분석기 (id, 이번 투표, 최근 적중):
{chr(10).join(lines)}

반드시 아래 JSON 한 줄로만 답해:
{{"seats": {{"color": "id", "match": "id", "balance": "id", "shape": "id", "research": "id"}}, "reason": "한국어 한 문장"}}"""


def build_flow_prompt(brief, colors_desc, lessons):
    """가운데·장줄 흐름을 AI 에게. 쌓인 비율을 직감보다 앞에 둔다."""
    flow = ''.join(SHORT.get(c, 'J') for c in colors_desc[:LLM_FLOW_LEN])
    memory = (brief.get('memory') or {}).get('label') or '비슷한 가운데 표본이 아직 적다'
    mids = ' · '.join(f"{m['length']}장 뒤 {m['color']}" for m in (brief.get('middles') or [])[:6]) or '없음'
    return f"""너는 토큰 하이로우 15장 밸런스 흐름을 읽는 사람이다. 색을 맞히는 공식이 아니라 흐름을 읽어라.
7:8 이나 8:7 로 가운데에 오래 머물 수 있다. 그때는 유지인지, 어느 색으로 벗어나는지 최근 기록을 봐라.
한쪽으로 기운 장줄이면, 그 줄이 최근 장줄 길이에 닿았는지를 봐라.
회차가 쌓인 비율이 네 느낌보다 우선이다. 표본이 적거나 반반이면 HOLD.
도구는 쓰지 마라.

최근 카드 (왼쪽이 최신, R=빨강 B=검정 J=조커): {flow}
지금 계산: {brief.get('why')}
가운데 {brief.get('middle_len')}장째, 보통 {brief.get('middle_typical')}장
비슷한 구간: {memory}
최근 가운데 이탈 (왼쪽이 최근): {mids}
네 지난 판단: {lessons}

반드시 JSON 한 줄:
{{"pick": "RED" 또는 "BLACK" 또는 "HOLD", "reason": "한국어 한 문장"}}"""


def parse_flow(text):
    """→ (색 또는 None, 이유). HOLD 와 빈 답은 색 없음."""
    if not text:
        return None, '빈 답'
    reason = text.strip()[:200]
    m = re.search(r'\{.*?\}', text, re.S)
    if m:
        try:
            data = json.loads(m.group(0))
            reason = str(data.get('reason', ''))[:200]
            pick = str(data.get('pick', '')).upper()
            if pick == 'HOLD':
                return None, reason
            if pick in ('RED', 'BLACK'):
                return pick, reason
        except (ValueError, AttributeError):
            pass
    return None, reason


def parse_answer(text, allowed):
    """→ (분석기 id 목록, 이유). 표에 없는 이름은 버린다."""
    if not text:
        return [], '빈 답'
    raw = []
    reason = text.strip()[:200]
    m = re.search(r'\{.*?\}', text, re.S)
    if m:
        try:
            data = json.loads(m.group(0))
            raw = data.get('analyzers') or []
            reason = str(data.get('reason', ''))[:200]
        except (ValueError, AttributeError):
            raw = []
    if isinstance(raw, str):
        raw = [raw]
    names = []
    for name in raw:
        key = str(name).strip()
        if key in allowed and key not in names:
            names.append(key)
    if not names:
        for key in allowed:
            if re.search(rf'\b{re.escape(key)}\b', text):
                names.append(key)
    return names[:SUPERVISOR_TOP], reason


def parse_seats(text, allowed):
    """→ ({자리: 분석기 id}, 이유). 표에 없는 이름과 모르는 자리는 버린다."""
    valid = {key for key, _, _ in SEATS}
    if not text:
        return {}, '빈 답'
    reason = text.strip()[:200]
    raw = {}
    m = re.search(r'\{.*\}', text, re.S)
    if m:
        try:
            data = json.loads(m.group(0))
            raw = data.get('seats') or {}
            reason = str(data.get('reason', ''))[:200]
        except (ValueError, AttributeError):
            raw = {}
    if not isinstance(raw, dict):
        raw = {}
    seats = {}
    for key, name in raw.items():
        seat, agent = str(key).strip(), str(name).strip()
        if seat in valid and agent in allowed and agent not in seats.values():
            seats[seat] = agent
    return seats, reason
