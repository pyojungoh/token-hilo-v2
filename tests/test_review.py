"""실행: python -m pytest tests  (또는 python tests/test_review.py)"""
import json
import os
import sys
import tempfile

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from services.review.incidents import build, key_stats  # noqa: E402
from services.review.memory import decide, lesson_items, lose_streak, streak_response, win_gap_cycles  # noqa: E402
from services.review.service import ReviewService  # noqa: E402

SHAPE = {'key': 'line_2|JK', 'state': 'line_2', 'cur_run': 2, 'pong_len': 0, 'run_types': 'LP',
         'prev_runs': [3, 1], 'match_last': 'JKJ', 'match_run': 1}


def _p(hit, key='line_2|JK', d='same', skip=False):
    return {'hit': hit, 'skip': skip, 'shape_key': key, 'act_dir': d}


def test_lose_streak_skips_skipped_rounds():
    past = [_p(True), _p(False), _p(None), _p(False, skip=True), _p(False), _p(False)]
    assert lose_streak(past) == 3   # 판정 없음·쉰 회차는 건너뜀
    assert lose_streak(past + [_p(True)]) == 0


def test_lesson_items_only_long_streaks():
    past = [_p(False)] * 3 + [_p(True)] + [_p(False)] * 4 + [_p(True)]
    assert len(lesson_items(past)) == 4


def test_memory_follows_majority_and_falls_back_to_flow():
    past = [_p(True, d='same')] * 12 + [_p(True, d='flip')] * 4
    r = decide(SHAPE, 'RED', past, 4)
    assert r['basis'] == 'memory' and r['dir'] == 'same' and r['pick'] == 'RED'
    r = decide(SHAPE, 'RED', past[:5], 4)
    assert r['basis'] == 'flow' and r['dir'] == 'same'      # 줄 진행 중 → 유지
    r = decide(dict(SHAPE, cur_run=1, key='pong|JJ'), 'RED', past, 4)
    assert r['basis'] == 'flow' and r['pick'] == 'BLACK'    # 줄 아님 → 꺾임


def test_lessons_weigh_more():
    past = [_p(True, d='same')] * 9 + [_p(True, d='flip')] * 7 + [_p(False, d='flip')] * 4 + [_p(True, key='x')]
    r = decide(SHAPE, 'RED', past, 4)
    assert r['lesson'] == [0, 4] and r['dir'] == 'flip'     # 9:11 + 연패 기억 꺾임 4×2


def _rec(g, hit, skip=False):
    return {'gameID': g, 'pick': 'RED', 'actual': 'RED' if hit else 'BLACK', 'hit': hit, 'skip': skip,
            'last_color': 'BLACK', 'shape': SHAPE, 'final': {'method': 'flip'}, 'method': 'switch'}


def test_build_incidents():
    recs = [_rec(1, True)] + [_rec(g, False) for g in range(2, 7)] + [_rec(7, True)] + [_rec(g, False) for g in (8, 9, 10, 11)]
    incs = build(recs)
    assert [(i['from'], i['length'], i['ongoing']) for i in incs] == [(2, 5, False)]
    r = incs[0]['rounds'][0]
    assert r['pick_dir'] == 'flip' and r['act_dir'] == 'same' and '꺾음 예측 → 실제 이어짐' in r['kind']
    assert key_stats(recs, {'line_2|JK'}, 8)['line_2|JK'] == [5, 2]


def test_streak_response_changes_the_pick_from_five_losses():
    assert streak_response(4, 'RED', {'pick': 'BLACK', 'reason': '기억'}) is None
    research = streak_response(5, 'RED', {'pick': 'BLACK', 'reason': '기억'})
    assert research['pick'] == 'RED' and research['method'] == 'research'
    memory = streak_response(6, None, {'pick': 'BLACK', 'reason': '같은 모양'})
    assert memory['pick'] == 'BLACK' and memory['method'] == 'intervene'
    assert streak_response(5, None, None) is None


def test_longer_streak_asks_again():
    recs = [_rec(1, True)] + [_rec(g, False) for g in range(2, 7)]
    cards = [{'gameID': g, 'color': 'RED', 'match': True} for g in range(1, 8)]
    asked = []

    def ask(prompt):
        asked.append(prompt)
        return json.dumps({'why': '줄', 'lesson': '유지', 'rules': []}), 1

    with tempfile.TemporaryDirectory() as d:
        svc = ReviewService(judge=lambda raws, c: [], ask=ask, available=lambda: (True, ''),
                            path=os.path.join(d, 'r.json'), run_async=False)
        assert svc.refresh(recs, cards) is True
        recs.append(_rec(7, False))
        assert svc.refresh(recs, cards) is True
        assert len(asked) == 2 and '6연패' in asked[1]


def test_service_saves_and_asks_ai_once():
    recs = [_rec(1, True)] + [_rec(g, False) for g in range(2, 7)]
    cards = [{'gameID': g, 'color': 'RED' if g % 3 else 'BLACK', 'match': g % 2 == 0} for g in range(1, 7)]
    asked = []

    def ask(prompt):
        asked.append(prompt)
        return json.dumps({'why': '줄인데 꺾음', 'lesson': '줄이면 유지',
                           'rules': [{'when': {'state': ['line_2']}, 'predict': 'same'}]}), 10

    with tempfile.TemporaryDirectory() as d:
        path = os.path.join(d, 'r.json')
        svc = ReviewService(judge=lambda raws, c: [{'raw': raws[0], 'error': 'x'}], ask=ask,
                            available=lambda: (True, ''), path=path, run_async=False)
        assert svc.refresh(recs, cards) is True
        assert svc.refresh(recs, cards) is False
        rep = svc.report()
        ai = rep['incidents'][0]['ai']
        assert len(asked) == 1 and '5연패' in asked[0] and '연패 직전 근처 모양' in asked[0]
        assert ai['why'] == '줄인데 꺾음' and ai['hypotheses']
        assert ReviewService(path=path, available=lambda: (False, 'x')).report()['total'] == 1


def test_two_losses_then_a_win_counts_three_cycles():
    hits = [False, False, True, False, False, True, False, False, True, False]
    past = [{'hit': h, 'skip': False} for h in hits]
    assert win_gap_cycles(past) == 3
    past[-3]['hit'] = True
    assert win_gap_cycles(past) == 0


if __name__ == '__main__':
    for name, fn in list(globals().items()):
        if name.startswith('test_'):
            fn()
            print('통과', name)
