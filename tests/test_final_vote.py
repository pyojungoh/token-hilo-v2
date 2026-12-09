"""실행: python -m pytest tests/test_final_vote.py -q"""
from services.prediction.final_vote import decide


def test_high_rate_source_wins():
    # A는 60판 전부 맞춤(RED), B는 60판 전부 틀림
    past = [{
        'actual': 'RED',
        'proposals': [
            {'name': 'A', 'pick': 'RED'},
            {'name': 'B', 'pick': 'BLACK'},
        ],
    } for _ in range(60)]
    proposals = [
        {'name': 'A', 'pick': 'RED', 'why': ''},
        {'name': 'B', 'pick': 'BLACK', 'why': ''},
    ]
    got = decide(proposals, past, fallback_pick='BLACK')
    assert got['pick'] == 'RED'
    assert got['weights']['A'] > 0
    assert got['weights']['B'] == 0


def test_low_sample_weight_zero():
    past = [{
        'actual': 'RED',
        'proposals': [{'name': 'A', 'pick': 'RED'}],
    } for _ in range(10)]
    proposals = [{'name': 'A', 'pick': 'RED', 'why': ''}]
    got = decide(proposals, past, fallback_pick='BLACK')
    assert got['weights'].get('A', 0) == 0
    assert got['pick'] == 'BLACK'


def test_empty_proposals_fallback():
    got = decide([], [], fallback_pick='RED')
    assert got['pick'] == 'RED'
    assert got['method'] == 'switch'
