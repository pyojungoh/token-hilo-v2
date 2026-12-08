"""AI 연구 질문 만들기 + 답 해석 (2단계). AI 에게는 학습 구간(오래된 부분)만 보여주고 최근 검증 구간은 숨긴다.
1단계(probe): 자료를 보고 세어 볼 조건을 요청 → 서버가 학습 구간에서만 센다.
2단계(final): 센 결과를 보고 최종 규칙을 확정 → 서버가 검증 구간으로 채점."""
import json
import re

from config import RESEARCH_MAX_PROBES, RESEARCH_MAX_RULES, RESEARCH_MIN_TEST_N, RESEARCH_MIN_TEST_RATE
from services.research.rules import describe


def _table_text(rows):
    return ', '.join(f"{r['key']}: {r['rate']:.0%} ({r['n']})" for r in rows) or '표본 부족'


def _journal_text(sessions):
    lines = []
    for s in sessions:
        for h in s.get('hypotheses', []):
            if h.get('rule'):
                t, v = h['result']['train'], h['result']['test']
                lines.append(f"- [{'통과' if h['result']['passed'] else '탈락'}] {describe(h['rule'])} | "
                             f"학습 {t['rate'] or 0:.0%}({t['n']}) 검증 {v['rate'] or 0:.0%}({v['n']}) | {h['result']['verdict']}")
            else:
                lines.append(f"- [형식 오류] {h.get('error')}")
    return '\n'.join(lines[-15:]) or '없음 (첫 연구)'


def _active_text(active):
    return '\n'.join(f"- {describe(r)} | 검증 {r['test']['rate']:.0%}({r['test']['n']}) | 실전 {r.get('live', {}).get('hits', 0)}/"
                     f"{r.get('live', {}).get('n', 0)}" for r in active) or '없음'


def _rate(s):
    return f"{s['rate']:.0%} ({s['hits']}/{s['n']})" if s['n'] else '0회'


def probe_text(probes):
    """서버가 센 결과 → 2단계 질문용 문장."""
    lines = []
    for p in probes:
        if p.get('error'):
            lines.append(f"- {p['name']}: 형식 오류 — {p['error']}")
            continue
        when = json.dumps(p['rule']['when'], ensure_ascii=False)
        lines.append(f"- {p['name']}: {p['desc']} | when={when} predict={p['rule']['predict']} | 학습 전체 {_rate(p['all'])} · 앞쪽 절반 {_rate(p['early'])} · 뒤쪽 절반 {_rate(p['late'])}")
    return '\n'.join(lines) or '없음'


def _context(summary, journal, active, analyzer_rates_text, brief=''):
    s = summary
    return f"""너는 토큰 하이로우 카드 게임의 흐름 모양 연구원이다. 목표: 갑자기 반복되는 모양(2가 이어지는 그림, 줄, 퐁당, 덩어리, 정/꺽)을 빨리 잡고
다음 카드가 직전 카드 색과 '이어질지(same)' '꺾일지(flip)'를 50%보다 잘 맞히는 조건을 찾는 것.
레드/블랙 색 자체는 보지 말고 같은 색이 이어지는 모양만 봐라.
한 종류만 내지 마라. 줄 규칙, 퐁당 규칙, 모양 반복, 정/꺽 규칙을 나눠 제안해라.
예전에 탈락했거나 실전에서 빠졌던 규칙도 지금 구간에서는 다시 맞을 수 있다. 다시 내도 된다.
지금 채택된 규칙과 조건이 같은 것만 내지 마라.
용어: 구간 = 같은 색 연속. 줄 = 2개 이상 구간, 퐁당 = 1개짜리 구간이 번갈아 나옴, 묶음 = 퐁당 없이 이어진 줄들
(줄 1개면 '줄', 2개 이상이면 '덩어리'). 줄 끝나고 1개째에서 '이어짐'이면 줄 다음 또 줄(덩어리로 커짐), '꺾임'이면 줄 다음 퐁당.
도구는 쓰지 말고 아래 데이터로만 생각해. 네가 낸 최종 규칙은 서버가 네가 못 본 최근 기록으로 검증한다.
검증 구간에서 {RESEARCH_MIN_TEST_N}회 이상 적용되고 적중률 {RESEARCH_MIN_TEST_RATE:.0%} 이상이어야 채택된다.
표본이 작은 우연한 편향(과적합)은 검증에서 떨어진다. 너무 좁은 조건은 적용 횟수가 모자라 떨어진다.
{f"""
## 오케스트라 지시
{brief}
""" if brief else ''}
## 학습 구간 데이터 ({s['n']}회)
구간 길이 흐름 (왼쪽이 가장 최근, 숫자 = 같은 색 연속 개수, 1이 이어지면 퐁당): {s['runs']}
전체 '이어짐' 비율: {s['same_rate']:.1%}

모양 조건별 '이어짐' 비율 — 형식 '조건: 이어짐 비율 (횟수)'
- 지금 구간 길이: {_table_text(s['by_cur_run'])}
- 퐁당 연속 길이: {_table_text(s['by_pong_len'])}
- 직전 3구간 모양(L=줄 P=1개, 최신 먼저)|지금: {_table_text(s['by_types_cur'])}
- 줄 끝나고 1개째 (이어짐 = 또 줄 / 꺾임 = 퐁당): {_table_text(s['after_line'])}
- 줄 끝나고 1개째, 그 전 묶음 크기별: {_table_text(s['after_line_groups'])}
- 묶음 안 줄 진행 중 (이어짐 = 줄이 더 길어짐): {_table_text(s['in_chunk'])}
- 직전 두 묶음 줄 수(최신 먼저)|지금: {_table_text(s['by_groups2'])}
- 직전 두 흐름 조각(최신←이전)|지금: {_table_text(s['by_phases2'])}
- 최근 4장 모양(X=마지막 색 Y=반대, 최신 먼저): {_table_text(s['by_last_rel4'])}
- 최근 정/꺽 3개(J=정 K=꺽, 최신 먼저)별 '다음이 정' 비율: {_table_text(s['by_match3'])}

분석기별 최근 승률: {analyzer_rates_text}

## 지금까지 연구 기록 (최근)
{_journal_text(journal)}

## 지금 채택된 규칙
{_active_text(active)}

{RULE_FORMAT}"""


RULE_FORMAT = """## 조건 형식
조건은 모두 만족해야 적용. 쓸 수 있는 조건 (색 자체를 보는 조건은 없음):
- 범위 [최소, 최대] (null=제한 없음): cur_run(지금 구간 길이), pong_len(퐁당 연속, 줄 중이면 0),
  chunk_lines(지금 묶음 줄 수: 줄 진행 중이면 그 줄 포함, 줄 끝나고 1개째면 끝난 줄 수), match_run(지금 정/꺽 구간 길이)
- 앞부분 일치 문자열: run_types (끝난 구간 모양, 최신 먼저, L=줄 P=1개, 예 "LLP"),
  last_rel (최근 카드, 최신 먼저, X=마지막 색 Y=반대, 예 "XXY"), match_last (최근 정/꺽, J/K, 예 "JJK")
- 앞부분 일치 목록 (null=아무거나, 값은 숫자 또는 [최소,최대]): prev_runs (끝난 구간 길이, 최신 먼저),
  groups (끝난 묶음 줄 수, 최신 먼저, 1=줄 2+=덩어리), phases (끝난 흐름 조각, 최신 먼저:
  P_long 긴 퐁당 4+, P_short 짧은 퐁당, L_short 짧은 줄 2~3, L_long 긴 줄 4+)
- 목록 중 하나: state (pong, line_end, line_2, line_3p)
통계표의 '3+' 같은 값은 숫자 3이 아니라 [3, null] 로 써야 같은 조건이 된다.
predict: same(직전 카드와 같은 색 = 이어짐), flip(반대 = 꺾임), jung(15회 전 카드와 같은 색), kkeok(15회 전과 반대)"""


def build_probe_prompt(summary, journal, active, analyzer_rates_text, brief=''):
    return _context(summary, journal, active, analyzer_rates_text, brief) + f"""

## 이번 할 일 (1단계: 데이터 확인 요청)
통계표에 없는 조합이나 더 확인하고 싶은 조건을 최대 {RESEARCH_MAX_PROBES}개 골라라. 서버가 학습 구간에서
그 조건의 적용 횟수와 적중률을 세고, 학습 구간 앞쪽 절반·뒤쪽 절반으로 나눠서도 알려준다 (양쪽 다 높아야 우연이 아닐 가능성이 큼).
줄·퐁당·덩어리·정/꺽을 종류별로 나눠 확인해 봐라. 예전에 탈락한 조건도 다시 세어 봐도 된다.

반드시 아래 JSON 하나로만 답해:
{{"thinking": "무엇을 확인하려는지 한국어 2문장 이내",
 "probes": [{{"name": "짧은 이름", "when": {{"cur_run": [1, 1], "run_types": "LL"}}, "predict": "flip"}}]}}"""


def build_final_prompt(summary, journal, active, analyzer_rates_text, probes, brief='', urgent=False):
    seat_bits = ''
    if urgent or (brief and '긴급:' in brief):
        seat_bits = """
4) 연패 긴급이면 strategy(한국어 한두 문장)와 seats 도 반드시 넣어라.
   seats 예: {"color":"color_pattern","match":"match_run","balance":"balance_color","shape":"picture_color","research":"ai_research"}
   오케스트라 지시에 있는 30칸 그래프·지금 흐름 숫자(줄·퐁당·평균 줄·덩어리·줄↔퐁당 간격)·지금 규칙을 보고 자리를 갈아 앉아라.
   줄 우세면 줄·덩어리 쪽 분석기, 퐁당 우세면 퐁당·줄 끝 쪽 분석기를 고르라. 서버가 숫자·최근 성적으로 한 번 더 걸러 낸다.
"""
    seat_json = (
        ',\n "strategy": "연패를 끊으려는 전략 한두 문장",\n'
        ' "seats": {"color": "id", "match": "id", "balance": "id", "shape": "id", "research": "id"}'
        if (urgent or (brief and '긴급:' in brief)) else ''
    )
    return _context(summary, journal, active, analyzer_rates_text, brief) + f"""

## 네가 확인을 요청한 조건의 학습 구간 결과
{probe_text(probes)}

## 이번 할 일 (2단계: 최종 규칙)
1) 위 확인 결과와 데이터를 보고 줄·퐁당·덩어리 모양에 대해 알게 된 것을 짧게 정리하고
2) 최종 규칙 최대 {RESEARCH_MAX_RULES}개를 내라. 확인 결과에서 앞쪽·뒤쪽 절반 모두 기준 근처이고 적용 횟수가 넉넉한 것을 우선해라.
   확인 결과가 좋은 조건을 쓸 때는 1단계에서 보낸 when 을 글자 그대로 복사해라 (조건을 조금만 바꿔도 다른 조건이라 결과가 달라진다).
   지금 채택된 규칙과 같은 조건은 내지 마라. 예전에 떨어진 조건은 다시 내도 된다.
3) 50%를 넘는 근거가 약하면 솔직히 그렇다고 쓰고 그래도 가장 유망한 것을 내라.{seat_bits}
반드시 아래 JSON 하나로만 답해 (설명 문장은 JSON 안에):
{{"observation": "한국어 관찰 요약 (3문장 이내)",
 "plain": "이 게임을 처음 보는 사람도 알아듣게 쉬운 한국어 2문장. L·P·J·K 같은 기호, same/flip 같은 영어, 퍼센트 남발 없이 '같은 색이 두 번 나온 다음에는 ~' 처럼",
 "next_idea": "다음에 시험해 볼 방향 한 문장",
 "rules": [{{"name": "짧은 이름", "idea": "왜 통할 거라 보는지 한 문장", "when": {{"cur_run": [1, 1], "run_types": "LL", "chunk_lines": [2, null]}}, "predict": "flip"}}]{seat_json}}}"""


def _json(text):
    if not text:
        raise ValueError('빈 답')
    t = re.sub(r'```(?:json)?', '', text)
    start, end = t.find('{'), t.rfind('}')
    if start < 0 or end <= start:
        raise ValueError('JSON 없음')
    return json.loads(t[start:end + 1])


def parse_probes(text):
    """→ (생각, 조건 원본 목록)."""
    data = _json(text)
    probes = data.get('probes') or []
    if not isinstance(probes, list):
        raise ValueError('probes 가 목록이 아님')
    return str(data.get('thinking') or '')[:400], probes[:RESEARCH_MAX_PROBES]


def parse_plain(text):
    """쉬운 말 요약 (없으면 빈 문자열)."""
    try:
        return str(_json(text).get('plain') or '')[:400]
    except ValueError:
        return ''


def parse(text):
    """→ (관찰, 다음 방향, 규칙 원본 목록, 전략, seats원본). 해석 실패 시 ValueError."""
    data = _json(text)
    rules = data.get('rules') or []
    if not isinstance(rules, list):
        raise ValueError('rules 가 목록이 아님')
    seats = data.get('seats') if isinstance(data.get('seats'), dict) else {}
    strategy = str(data.get('strategy') or data.get('reason') or '')[:400]
    return (str(data.get('observation') or '')[:600], str(data.get('next_idea') or '')[:300],
            rules[:RESEARCH_MAX_RULES], strategy, seats)
