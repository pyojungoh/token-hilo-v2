"""실시간 화면용 분석: 구간(줄·덩어리·퐁당), 줄 높이, 색 줄 → 정/꺽 영향, 퐁당 다음 줄, 최근 N판 패턴."""
from config import (
    ANALYSIS_WINDOW, BALANCE_VERIFY_WINDOW, PATTERN_TEST_ROUNDS, PATTERN_WINDOW, POST_PONG_WINDOW, PREDICT_MIN_SAMPLES, RUN_IMPACT_WINDOW,
    SHAPE_MIN_SAMPLES, SHAPE_WINDOW, GROUP_MIN_SAMPLES, GROUP_WINDOW, PICTURE_CAP, PICTURE_EXAMPLES, PICTURE_K_MAX,
    PICTURE_K_MIN, PICTURE_LIB_K, PICTURE_LIB_TOP, PICTURE_MIN_N, PICTURE_MIN_RATE, PICTURE_WINDOW,
)
from services.analysis import pictures
from services.analysis.balance import balance
from services.analysis.group_flow import group_predict
from services.analysis.momentum import momentum
from services.analysis.rotation import rotation
from services.analysis.shapes import shape_predict
from services.analysis.flows import color_flow, match_flow
from services.analysis.patterns.report import pattern_report
from services.analysis.post_pong import post_pong
from services.analysis.run_heights import run_heights
from services.analysis.run_impact import run_impact
from services.analysis.segments import segments


def _latest_first(flow):
    segs = segments(flow)
    if segs:
        segs[0]['cut'] = True   # 분석 범위 시작에서 잘렸을 수 있는 구간
    return list(reversed(segs))


def _flows(cards_desc):
    cards_asc = list(reversed(cards_desc[:ANALYSIS_WINDOW]))
    return {'color': color_flow(cards_asc), 'match': match_flow(cards_asc)}, len(cards_asc)


def live_segments(cards_desc):
    """cards_desc: 최신순 카드 목록 (정/꺽 포함)."""
    flows, window = _flows(cards_desc)
    return {name: _latest_first(f) for name, f in flows.items()} | {'window': window}


def live_shapes(cards_desc):
    cards_asc = list(reversed(cards_desc[:SHAPE_WINDOW]))
    return {
        'color': shape_predict(color_flow(cards_asc), SHAPE_MIN_SAMPLES),
        'match': shape_predict(match_flow(cards_asc), SHAPE_MIN_SAMPLES),
        'window': len(cards_asc),
    }


def live_pictures(cards_desc):
    flow = color_flow(list(reversed(cards_desc[:PICTURE_WINDOW])))
    return {
        **pictures.detail(flow, PICTURE_K_MAX, PICTURE_K_MIN, PICTURE_CAP, PICTURE_MIN_N, PICTURE_MIN_RATE,
                          PICTURE_EXAMPLES),
        'library': pictures.library(flow, PICTURE_LIB_K, PICTURE_CAP, PICTURE_LIB_TOP),
        'window': len(flow), 'cap': PICTURE_CAP, 'lib_k': PICTURE_LIB_K,
        'min_n': PICTURE_MIN_N, 'min_rate': PICTURE_MIN_RATE,
    }


def live_groups(cards_desc):
    cards_asc = list(reversed(cards_desc[:GROUP_WINDOW]))
    return {
        'color': group_predict(color_flow(cards_asc), GROUP_MIN_SAMPLES),
        'match': group_predict(match_flow(cards_asc), GROUP_MIN_SAMPLES),
        'window': len(cards_asc),
    }


def live_post_pong(cards_desc):
    cards_asc = list(reversed(cards_desc[:POST_PONG_WINDOW]))
    return {
        'color': post_pong(color_flow(cards_asc), PREDICT_MIN_SAMPLES),
        'match': post_pong(match_flow(cards_asc), PREDICT_MIN_SAMPLES),
        'window': len(cards_asc),
    }


def live_patterns(cards_desc):
    return pattern_report(list(reversed(cards_desc[:PATTERN_WINDOW + PATTERN_TEST_ROUNDS])))


def live_run_impact(cards_desc):
    return run_impact(list(reversed(cards_desc[:RUN_IMPACT_WINDOW])))


def live_rotation(cards_desc):
    cards_asc = list(reversed(cards_desc[:SHAPE_WINDOW]))
    return {'color': rotation(color_flow(cards_asc)), 'match': rotation(match_flow(cards_asc)),
            'window': len(cards_asc)}


def live_balance(cards_desc):
    cards_asc = list(reversed(cards_desc[:BALANCE_VERIFY_WINDOW]))
    b = balance(cards_asc)
    if b:
        b['momentum'] = momentum(color_flow(cards_asc))
    return b


def live_heights(cards_desc):
    flows, window = _flows(cards_desc)
    return {name: run_heights(f) for name, f in flows.items()} | {'window': window}
