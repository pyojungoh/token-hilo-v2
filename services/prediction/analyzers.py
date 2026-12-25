"""분석기별 다음 카드 색 예측. 각 분석기는 ctx → (색 'RED'|'BLACK'|None, 이유 문자열).
정/꺽으로 예측하는 분석기는 15회 전 카드 색으로 바꾼다 (정 = 같은 색, 꺽 = 반대 색).
None = 이번 회차는 판단 보류 (투표에서 빠짐)."""
from config import PATTERN_MAX_CONTEXT, PATTERN_MIN_SUPPORT, PREDICT_MIN_SAMPLES
from services.analysis.patterns.miner import predict as miner_predict
from services.analysis.post_pong import post_pong
from services.analysis.run_heights import run_heights
from services.analysis.run_impact import run_impact
from services.analysis.segments import runs
from services.prediction.context import COLOR_TEXT, Context, flip_match, opposite  # noqa: F401  (Context 재노출)
from services.prediction.context import match_vote as _match_vote
from services.prediction.situation_pick import vote as situation_vote
from services.prediction.shape_analyzers import (
    group_color, group_match, picture_color, shape_both, shape_color, shape_match, turn_picture_color,
)
from services.prediction.research_analyzer import ai_research
from services.prediction.trend_analyzers import balance_color, line_momentum, rotation_color, rotation_match

SHORT = {'RED': 'R', 'BLACK': 'B'}
FROM_SHORT = {'R': 'RED', 'B': 'BLACK'}


def color_pattern(ctx):
    syms = [SHORT[v] for _, v in ctx.color_flow]
    p = miner_predict(syms, PATTERN_MAX_CONTEXT, PATTERN_MIN_SUPPORT)
    if not p:
        return None, '같은 문맥 표본 부족'
    return FROM_SHORT[p['pick']], f"끝 {''.join(p['context'])} → {p['pick']} {round(p['conf'] * 100)}% ({p['support']}번)"


def match_pattern(ctx):
    syms = [v for _, v in ctx.match_flow]
    p = miner_predict(syms, PATTERN_MAX_CONTEXT, PATTERN_MIN_SUPPORT)
    if not p:
        return None, '같은 문맥 표본 부족'
    return _match_vote(ctx, p['pick'], f"끝 {''.join(p['context'])} {round(p['conf'] * 100)}%")


def _continue_or_stop(flow):
    """현재 줄(길이 L)이 이어질지: 과거 완료 줄 중 길이 L 이상인 것에서 L보다 길었던 수 vs 딱 L에서 끝난 수."""
    rs = runs(flow)
    if not rs:
        return None, None, None
    cur = rs[-1]
    longer = sum(1 for r in rs[:-1] if r['length'] > cur['length'])
    ended = sum(1 for r in rs[:-1] if r['length'] == cur['length'])
    return cur, longer, ended


def _run_vote(flow, min_samples):
    cur, longer, ended = _continue_or_stop(flow)
    if cur is None or longer + ended < min_samples or longer == ended:
        return None, cur, longer, ended
    return longer > ended, cur, longer, ended


def color_run(ctx):
    keep, cur, longer, ended = _run_vote(ctx.color_flow, PREDICT_MIN_SAMPLES)
    if keep is None:
        return None, '이어짐/끊김 표본 부족 또는 반반'
    why = f"{COLOR_TEXT[cur['value']]} {cur['length']}개째: 더 길어짐 {longer} vs 끝남 {ended}"
    return (cur['value'] if keep else opposite(cur['value'])), why


def match_run(ctx):
    keep, cur, longer, ended = _run_vote(ctx.match_flow, PREDICT_MIN_SAMPLES)
    if keep is None:
        return None, '이어짐/끊김 표본 부족 또는 반반'
    m = cur['value'] if keep else flip_match(cur['value'])
    return _match_vote(ctx, m, f"{cur['value']} {cur['length']}개째: 더 길어짐 {longer} vs 끝남 {ended}")


def height_phase(ctx):
    h = run_heights(ctx.color_flow)
    if not h or not h['phase']:
        return None, '구간 부족'
    cur = h['current']['value']
    if h['phase']['kind'] == 'high':
        return cur, f"줄 나오는 구간(줄 비율 {round(h['phase']['line_ratio'] * 100)}%) → 같은 색 이어짐"
    return opposite(cur), f"낮게 가는 구간(줄 비율 {round(h['phase']['line_ratio'] * 100)}%) → 색 바뀜"


def chunk_shape(ctx):
    """덩어리·퐁당 모양 따라가기: 퐁당 중이면 계속 바뀜, 줄이면 직전 줄 높이까지 이어짐."""
    rs = runs(ctx.color_flow)
    if len(rs) < 2:
        return None, '구간 부족'
    cur, prev = rs[-1], rs[-2]
    c = cur['value']
    if cur['length'] == 1 and prev['length'] == 1:
        return opposite(c), '퐁당 진행 중 → 색 바뀜'
    if cur['length'] < prev['length']:
        return c, f"지금 {cur['length']}개 < 직전 줄 {prev['length']}개 → 같은 색 이어짐"
    return opposite(c), f"지금 {cur['length']}개 ≥ 직전 줄 {prev['length']}개 → 색 바뀜"


def run_impact_vote(ctx):
    a = run_impact(ctx.cards)
    if not a:
        return None, '색 줄 없음'
    cur = a['current']
    basis, n = ('prefix', a['next']['prefix']) if a['next']['prefix']['samples'] >= PREDICT_MIN_SAMPLES \
        else ('length', a['next']['length'])
    m = n['match']
    if not m or (len(m) > 1 and m[0]['count'] == m[1]['count']):
        return None, '다음 정/꺽 표본 부족 또는 반반'
    head = f"{COLOR_TEXT[cur['color']]} {cur['length']}개째{' ' + cur['pattern'] if basis == 'prefix' else ''}"
    return _match_vote(ctx, m[0]['key'], f"{head} 다음 {m[0]['key']} {round(m[0]['ratio'] * 100)}%")


def post_pong_color(ctx):
    a = post_pong(ctx.color_flow, PREDICT_MIN_SAMPLES)
    if not a or not a['pick']:
        return None, a['why'] if a else '구간 부족'
    c = a['current']['value']
    return (c if a['pick'] == 'same' else opposite(c)), f"{a['current']['label']}: {a['why']}"


def post_pong_match(ctx):
    a = post_pong(ctx.match_flow, PREDICT_MIN_SAMPLES)
    if not a or not a['pick']:
        return None, a['why'] if a else '구간 부족'
    cur = a['current']['value']
    m = cur if a['pick'] == 'same' else flip_match(cur)
    return _match_vote(ctx, m, f"{cur} {a['current']['label']}: {a['why']}")


ANALYZERS = (
    ('color_pattern', '색 패턴', color_pattern),
    ('match_pattern', '정/꺽 패턴', match_pattern),
    ('color_run', '색 줄 이어짐', color_run),
    ('match_run', '정/꺽 줄 이어짐', match_run),
    ('height_phase', '줄 높이 국면', height_phase),
    ('chunk_shape', '덩어리·퐁당 모양', chunk_shape),
    ('run_impact', '색 줄→정/꺽 영향', run_impact_vote),
    ('post_pong_color', '퐁당 다음 줄 (색)', post_pong_color),
    ('post_pong_match', '퐁당 다음 줄 (정/꺽)', post_pong_match),
    ('shape_color', '줄 높이 모양 (색)', shape_color),
    ('shape_match', '줄 높이 모양 (정/꺽)', shape_match),
    ('shape_both', '모양 교집합 (색∩정/꺽)', shape_both),
    ('group_color', '줄·덩어리 흐름 (색)', group_color),
    ('group_match', '줄·덩어리 흐름 (정/꺽)', group_match),
    ('picture_color', '그림 반복', picture_color),
    ('turn_picture', '전환 그림 (덩어리↔퐁당)', turn_picture_color),
    ('balance_color', '15장 색 밸런스', balance_color),
    ('line_momentum', '최근 줄/퐁당 추세', line_momentum),
    ('rotation_color', '흐름 로테이션 (색)', rotation_color),
    ('rotation_match', '흐름 로테이션 (정/꺽)', rotation_match),
    ('ai_research', 'AI 연구 규칙', ai_research),
    ('situation', '상황 분석', situation_vote),
)
LABELS = {name: label for name, label, _ in ANALYZERS}


def run_all(ctx, names=None):
    """names 를 주면 그 분석기만 실행."""
    out = []
    for name, label, fn in ANALYZERS:
        if names is not None and name not in names:
            continue
        try:
            color, why = fn(ctx)
        except Exception as e:      # 분석기 하나가 실패해도 나머지 투표는 진행
            color, why = None, f'오류: {e}'
        out.append({'name': name, 'label': label, 'color': color, 'why': why})
    return out
