from services.prediction import line_guard, rules


def test_line_now():
    assert line_guard.line_now('') == (0, None)
    assert line_guard.line_now('RBBBB') == (4, 'BLACK')
    assert line_guard.line_now('BRRR') == (3, 'RED')


def test_against_rests_only_opposite_on_long_line():
    assert line_guard.against('RED', 'RBBBB', 4)[0] is True
    assert line_guard.against('BLACK', 'RBBBB', 4)[0] is False   # 줄 따라가는 쪽은 그대로
    assert line_guard.against('RED', 'RRBBB', 4)[0] is False     # 3장은 줄 아님(기준 4)
    assert line_guard.against(None, 'BBBBB', 4)[0] is False
    assert line_guard.against('RED', 'BBBBBR', 4)[0] is False    # 줄 끝나면 바로 다시 픽


def test_rule_defaults():
    assert rules.SPEC['c_line_guard'][0] is True
    assert rules.NUM_SPEC['line_guard_k'][0] == 4
