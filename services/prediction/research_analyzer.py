"""'AI 연구 규칙' 분석기: 그림자 시험을 통과해 status=='active' 인 규칙만 투표한다.
규칙이 채택된 회차 이후에만 본다. 여러 규칙이 맞으면 검증 적중률이 가장 높은 규칙을 따른다."""
from config import RESEARCH_FEATURE_CARDS
from services.research.features import features
from services.research.registry import registry
from services.research.rules import matches, predict


def ai_research(ctx):
    rules = [r for r in registry.active()
             if r.get('status') == 'active' and ctx.target > r['adopted_gid']]
    if not rules:
        return None, '채택된 AI 규칙 없음'
    f = features(ctx.history_cards[-RESEARCH_FEATURE_CARDS:])
    if f is None:
        return None, '기록 부족'
    picks = [(r, predict(r, f, ctx.compare_color)) for r in rules if matches(r, f)]
    picks = [(r, p) for r, p in picks if p]
    if not picks:
        return None, f'채택 규칙 {len(rules)}개 중 지금 조건에 맞는 것 없음'
    r, p = max(picks, key=lambda x: x[0]['test']['rate'])
    return p, f"{r['name']} (검증 {r['test']['hits']}/{r['test']['n']})"
