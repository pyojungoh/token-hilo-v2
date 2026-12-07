"""실행: python -m pytest tests/test_situation_pick.py"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from services.prediction.context import Context  # noqa: E402
from services.prediction.situation_pick import situation_pick, vote  # noqa: E402


def _votes(**colors):
    return [{'name': name, 'color': color} for name, color in colors.items()]


def test_pong_uses_agreed_color():
    votes = _votes(height_phase='RED', run_impact='RED', match_run='BLACK')
    s = situation_pick(votes, 'pong', 'BLACK')
    assert s['pick'] == 'RED' and s['replaced'] and not s['same']
    assert '퐁당' in s['why']


def test_pong_keeps_main_when_they_differ():
    votes = _votes(height_phase='RED', run_impact='BLACK')
    s = situation_pick(votes, 'pong', 'BLACK')
    assert s['pick'] == 'BLACK' and not s['replaced'] and s['same']


def test_late_vote_does_not_count_as_agreement():
    votes = [{'name': 'height_phase', 'color': 'RED'},
             {'name': 'run_impact', 'color': 'RED', 'late': True}]
    s = situation_pick(votes, 'pong', 'BLACK')
    assert s['pick'] == 'BLACK' and not s['replaced']


def test_line_3p_prefers_rotation_color():
    votes = _votes(rotation_color='RED', chunk_shape='BLACK')
    s = situation_pick(votes, 'line_3p', 'BLACK')
    assert s['pick'] == 'RED' and s['rule'] == 'rotation_color'


def test_line_3p_uses_chunk_when_rotation_abstains():
    votes = _votes(chunk_shape='BLACK', rotation_color=None)
    s = situation_pick(votes, 'line_3p', 'RED')
    assert s['pick'] == 'BLACK' and s['rule'] == 'chunk_shape'


def test_line_2_uses_match_run():
    s = situation_pick(_votes(match_run='RED'), 'line_2', 'BLACK')
    assert s['pick'] == 'RED' and s['rule'] == 'match_run'


def test_line_2_keeps_main_when_match_run_abstains():
    s = situation_pick(_votes(match_run=None), 'line_2', 'RED')
    assert s['pick'] == 'RED' and not s['replaced']


def test_vote_abstains_after_a_line_ends():
    cards = [{'gameID': i + 1, 'color': c} for i, c in enumerate(['RED', 'RED', 'BLACK'])]
    color, why = vote(Context(99, cards, {'color': 'RED'}))
    assert color is None and '보류' in why


def test_vote_is_registered_with_the_other_analyzers():
    from services.prediction.analyzers import ANALYZERS
    names = [name for name, _, _ in ANALYZERS]
    assert names[-1] == 'situation'


def test_line_end_keeps_main():
    votes = _votes(height_phase='RED', run_impact='RED', match_run='BLACK', rotation_color='BLACK')
    s = situation_pick(votes, 'line_end', 'BLACK')
    assert s['pick'] == 'BLACK' and s['why'] == '메인 픽 유지'


if __name__ == '__main__':
    for name, fn in list(globals().items()):
        if name.startswith('test_'):
            fn()
            print('통과', name)
