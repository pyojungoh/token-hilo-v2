"""모양 분석기: 줄 높이 모양(색·정/꺽), 두 모양의 교집합, 줄·덩어리 흐름(색·정/꺽), 그림 반복."""
from config import (
    GROUP_MIN_SAMPLES, GROUP_WINDOW, PICTURE_CAP, PICTURE_K_MAX, PICTURE_K_MIN, PICTURE_MIN_N, PICTURE_MIN_RATE,
    PICTURE_WINDOW, SHAPE_MIN_SAMPLES, TURN_CAP, TURN_HISTORY, TURN_K, TURN_MIN_N, TURN_MIN_RATE, TURN_WINDOW,
)
from services.analysis.turn_picture import predict as turn_predict
from services.analysis.group_flow import group_predict
from services.analysis.pictures import predict as picture_predict
from services.analysis.shapes import shape_predict
from services.prediction.context import flip_match, match_vote, opposite


def _color_shape(ctx):
    a = shape_predict(ctx.history_flows()[0], SHAPE_MIN_SAMPLES)
    if not a or not a['pick']:
        return None, a['why'] if a else '구간 부족'
    c = a['current']['value']
    return (c if a['pick'] == 'same' else opposite(c)), a['why']


def _match_shape(ctx):
    a = shape_predict(ctx.history_flows()[1], SHAPE_MIN_SAMPLES)
    if not a or not a['pick']:
        return None, a['why'] if a else '구간 부족'
    cur = a['current']['value']
    m = cur if a['pick'] == 'same' else flip_match(cur)
    return match_vote(ctx, m, f"{cur} {a['current']['length']}개째, {a['why']}")


def shape_color(ctx):
    return _color_shape(ctx)


def shape_match(ctx):
    return _match_shape(ctx)


def group_color(ctx):
    a = group_predict(ctx.recent_flows(GROUP_WINDOW)[0], GROUP_MIN_SAMPLES)
    if not a or not a['pick']:
        return None, a['why'] if a else '구간 부족'
    c = a['current']['value']
    return (c if a['pick'] == 'same' else opposite(c)), a['why']


def group_match(ctx):
    a = group_predict(ctx.recent_flows(GROUP_WINDOW)[1], GROUP_MIN_SAMPLES)
    if not a or not a['pick']:
        return None, a['why'] if a else '구간 부족'
    cur = a['current']['value']
    m = cur if a['pick'] == 'same' else flip_match(cur)
    return match_vote(ctx, m, a['why'])


def picture_color(ctx):
    flow = ctx.recent_flows(PICTURE_WINDOW)[0]
    a = picture_predict(flow, PICTURE_K_MAX, PICTURE_K_MIN, PICTURE_CAP, PICTURE_MIN_N, PICTURE_MIN_RATE)
    if not a['pick']:
        return None, a['why']
    c = flow[-1][1]
    return (c if a['pick'] == 'same' else opposite(c)), a['why']


def shape_both(ctx):
    c1, why1 = _color_shape(ctx)
    c2, why2 = _match_shape(ctx)
    if c1 is None or c2 is None:
        return None, f"한쪽 보류 (색: {'보류' if c1 is None else c1}, 정/꺽: {'보류' if c2 is None else c2})"
    if c1 != c2:
        return None, '색 모양과 정/꺽 모양이 다른 색 → 보류'
    return c1, '색 모양과 정/꺽 모양이 같은 색'


def turn_picture_color(ctx):
    """[사용자 요청 2026-12-25] 전환 그림 (덩어리↔퐁당): 끝난 줄 2개 + 지금 줄 길이 그림이 최근에 어느 쪽으로 쏠렸는지."""
    flow = ctx.long_flow(TURN_HISTORY)
    a = turn_predict(flow, TURN_K, TURN_CAP, TURN_WINDOW, TURN_MIN_N, TURN_MIN_RATE)
    if not a['pick']:
        return None, a['why']
    c = flow[-1][1]
    return (c if a['pick'] == 'same' else opposite(c)), a['why']
