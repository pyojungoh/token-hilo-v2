from services.prediction import flip_tune as ft


def test_stat_and_bets():
    rows = [(0.40, 'RED', 'BLACK', 'BLACK'), (0.40, 'RED', 'BLACK', 'BLACK'), (0.60, 'RED', 'BLACK', 'RED')]
    assert ft._bets(rows, 0.45, 0.52) == [True, True, True]      # 40% → 리시버, 60% → 정상
    assert ft._bets(rows, 0.30, 0.52) == [False, False, True]    # 안 켜짐
    st = ft._stat([False] * 5 + [True])
    assert st['max'] == 5 and st['l5'] > 0 and st['bets'] == 6


def test_analyze_not_enough():
    assert ft.analyze({'gids': [1], 'acts': 'R'}, 0.45, 0.52)['ok'] is False
