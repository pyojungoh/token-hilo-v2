"""회차 직전 카드 모양 요약 (연패 복기·흐름 기억용). 색 자체가 아니라 줄·퐁당 모양과 정/꺽 흐름만 본다.
key = 지금 상황 | 최근 정/꺽 2개 → 같은 key 끼리 '다음이 이어졌나/꺾였나'를 센다."""
from config import RESEARCH_FEATURE_CARDS
from services.prediction.situation import STATES
from services.research.features import features

MATCH_TEXT = {'J': '정', 'K': '꺽'}


def shape_of(cards_before):
    f = features(cards_before[-RESEARCH_FEATURE_CARDS:])
    if f is None:
        return None
    return {
        'key': f"{f['state']}|{f['match_last'][:2]}",
        'state': f['state'], 'cur_run': f['cur_run'], 'pong_len': f['pong_len'],
        'run_types': f['run_types'][:6], 'prev_runs': f['prev_runs'][:6],
        'match_last': f['match_last'][:6], 'match_run': f['match_run'],
    }


def label(shape):
    if not shape:
        return '-'
    m = ''.join(MATCH_TEXT[c] for c in shape['match_last'][:2])
    return f"{STATES.get(shape['state'], shape['state'])} · 정꺽 {m}"


def direction(color, last_color):
    """직전 카드 색 기준: 같은 색 = same(이어짐), 반대 = flip(꺾임)."""
    if color not in ('RED', 'BLACK') or last_color not in ('RED', 'BLACK'):
        return None
    return 'same' if color == last_color else 'flip'
