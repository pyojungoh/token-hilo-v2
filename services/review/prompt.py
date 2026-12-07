"""연패 복기 질문 만들기 + 답 해석. AI 에게 연패 구간의 모양·예측 방향·실제 결과와 같은 모양의 과거 통계를 주고
왜 틀렸는지, 같은 모양이 다시 나오면 어떻게 할지, 검증해 볼 규칙을 받는다 (규칙은 서버가 연구와 같은 기준으로 검증)."""
from config import REVIEW_ANALYZE_STREAK
from services.research.prompt import RULE_FORMAT, _json
from services.review.memory import DIR_TEXT
from services.review.incidents import PICK_TEXT

MAX_RULES = 3


def _round_line(x):
    s = x['shape'] or {}
    return (f"- {x['gameID']}회차: {x['label']} | 지금 구간 {s.get('cur_run', '-')}개 | 끝난 구간 길이(최신 먼저) "
            f"{s.get('prev_runs', '-')} | 구간 모양 {s.get('run_types', '-')} | 최근 정꺽(J=정 K=꺽, 최신 먼저) {s.get('match_last', '-')}"
            f" | 예측 {PICK_TEXT.get(x['pick_dir'], '-')} → 실제 {DIR_TEXT.get(x['act_dir'], '-')} | 방식 {x['method'] or '-'}")


def _stats_line(key, same_flip, labels):
    same, flip = same_flip
    n = same + flip
    return f"- {labels.get(key, key)}: 과거 {n}회 중 이어짐 {same} · 꺾임 {flip}" + (f" ({same / n:.0%} 이어짐)" if n else '')


def build_prompt(inc, stats, color_runs, match_cols):
    labels = {x['shape']['key']: x['label'] for x in inc['rounds'] if x['shape']}
    kinds = '\n'.join(f"- {k['kind']}: {k['n']}회" for k in inc['kinds'])
    nearby = '\n'.join(_round_line(x) for x in inc.get('nearby') or []) or '없음'
    return f"""너는 토큰 하이로우 카드 게임 예측의 연패 원인 분석가다. 메인 픽이 {inc['length']}연패했다 ({REVIEW_ANALYZE_STREAK}연패 이상이면 복기).
레드/블랙 색 자체는 보지 말고 같은 색이 이어지는 모양(줄·퐁당·덩어리)과 정/꺽 흐름만 봐라.
연패 직전 근처에서 갑자기 반복된 규칙을 집어라. 2가 이어지는 그림, 줄 규칙, 퐁당 규칙, 모양 규칙, 정/꺽 규칙 중 무엇이 켜졌는지 보고, 그 상황에 맞는 대응을 나눠 내라.
예전에 떨어졌던 규칙이라도 이 구간에서 다시 맞을 수 있다.
용어: 구간 = 같은 색 연속. 줄 = 2개 이상 구간, 퐁당 = 1개짜리 구간이 번갈아 나옴. 유지 = 직전 카드와 같은 색 예측, 꺾음 = 반대 색 예측.
정 = 15회 전 카드와 같은 색, 꺽 = 다른 색. 도구는 쓰지 말고 아래 데이터로만 생각해.

## 연패 직전 근처 모양 (연패 시작 전, 오래된 것 → 최근)
{nearby}

## 연패 구간 ({inc['from']}~{inc['to']}회차, 틀린 회차만)
{chr(10).join(_round_line(x) for x in inc['rounds'])}

## 틀린 유형
{kinds}

## 같은 모양(상황 + 최근 정꺽 2개)의 과거 기록 (이 연패 전까지)
{chr(10).join(_stats_line(k, v, labels) for k, v in stats.items())}

## 연패 끝 무렵 흐름 (왼쪽 = 최신)
색 구간 길이: {color_runs}
정/꺽 그래프 열 (정3 = 정이 3개 연속): {match_cols}

{RULE_FORMAT}

## 할 일
1) 왜 연속으로 틀렸는지 모양과 정/꺽 흐름으로 설명해라 (예: 줄이 이어지는데 계속 꺾음을 예측했다 등).
2) 이 모양이 다시 나오면 흐름대로 가려면 어떻게 해야 하는지 교훈을 써라.
3) 이 교훈을 검증할 규칙을 최대 {MAX_RULES}개 내라. 줄·퐁당·모양 반복 중 서로 다른 종류로 나눠라. 서버가 과거 기록 학습·검증 구간으로 채점해 통과해야만 예측에 쓴다. 예전에 떨어진 조건도 통과하면 다시 쓴다.
   너무 좁은 조건은 적용 횟수가 모자라 떨어진다.

반드시 아래 JSON 하나로만 답해:
{{"why": "한국어 원인 설명 3문장 이내",
 "lesson": "같은 모양이 다시 나올 때 할 일 2문장 이내",
 "rules": [{{"name": "짧은 이름", "idea": "한 문장", "when": {{"state": ["line_2"], "match_last": "JK"}}, "predict": "same"}}]}}"""


def parse(text):
    """→ (원인, 교훈, 규칙 원본 목록). 해석 실패 시 ValueError."""
    data = _json(text)
    rules = data.get('rules') or []
    if not isinstance(rules, list):
        raise ValueError('rules 가 목록이 아님')
    return str(data.get('why') or '')[:600], str(data.get('lesson') or '')[:400], rules[:MAX_RULES]
