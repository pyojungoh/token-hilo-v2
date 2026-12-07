"""최근 N판 패턴 보고서: 분석별 기호 줄마다 빈도·주기·규칙·지금 상황 예측·검증 결과를 모은다."""
from config import (
    PATTERN_WINDOW, PATTERN_TEST_ROUNDS, PATTERN_MAX_CONTEXT, PATTERN_MIN_SUPPORT, PATTERN_MIN_CONF,
    PATTERN_RULE_LIMIT, PATTERN_MAX_PERIOD, PATTERN_LENGTH_CAP, PATTERN_MIN_TESTS, PATTERN_EDGE,
)
from services.analysis.patterns.backtest import backtest
from services.analysis.patterns.miner import frequencies, periodicity, predict, rules
from services.analysis.patterns.sequences import SEQUENCES, build_sequences


def _verdict(bt):
    """검증 적중률이 기준보다 PATTERN_EDGE 이상 높고 시험 수가 충분하면 '패턴 있음'."""
    if not bt['tested'] or bt['tested'] < PATTERN_MIN_TESTS:
        return {'kind': 'few', 'label': '표본 부족'}
    edge = bt['rate'] - bt['baseline_rate']
    if edge >= PATTERN_EDGE:
        return {'kind': 'strong', 'label': '패턴 있음', 'edge': round(edge, 3)}
    if edge > 0:
        return {'kind': 'weak', 'label': '약한 패턴', 'edge': round(edge, 3)}
    return {'kind': 'none', 'label': '일정한 패턴 없음', 'edge': round(edge, 3)}


def _analyze(seq, latest_gid):
    syms = [s for g, s in seq if g > latest_gid - PATTERN_WINDOW]
    period = periodicity(syms, PATTERN_MAX_PERIOD)
    bt = backtest(seq, latest_gid, PATTERN_WINDOW, PATTERN_TEST_ROUNDS, PATTERN_MAX_CONTEXT, PATTERN_MIN_SUPPORT)
    return {
        'n': len(syms),
        'recent': syms[-30:],
        'freq': frequencies(syms),
        'period': period,
        'period_best': max(period, key=lambda x: abs(x['diff'])) if period else None,
        'rules': rules(syms, PATTERN_MAX_CONTEXT, PATTERN_MIN_SUPPORT, PATTERN_MIN_CONF, PATTERN_RULE_LIMIT),
        'now': predict(syms, PATTERN_MAX_CONTEXT, PATTERN_MIN_SUPPORT),
        'backtest': bt,
        'verdict': _verdict(bt),
    }


def pattern_report(cards_asc):
    """cards_asc: 최근 (PATTERN_WINDOW + PATTERN_TEST_ROUNDS) 회차 오름차순."""
    if not cards_asc:
        return None
    latest = cards_asc[-1]['gameID']
    seqs = build_sequences(cards_asc, PATTERN_LENGTH_CAP)
    items = [{'name': name, 'label': label, **_analyze(seqs[name], latest)} for name, label in SEQUENCES]
    return {
        'window': PATTERN_WINDOW,
        'test_rounds': PATTERN_TEST_ROUNDS,
        'latest_round': latest,
        'items': items,
    }
