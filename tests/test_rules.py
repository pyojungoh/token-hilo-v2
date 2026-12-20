"""메뉴 > 규칙: 기본값은 지금까지 동작 그대로, 끄면 그 규칙만 빠진다."""
from services.prediction import rules
from services.prediction.daily_combo import DEFAULT_RULE, mix_pick, rule_text


def _fresh(tmp_path, monkeypatch):
    monkeypatch.setattr(rules, 'FILE', str(tmp_path / 'r.json'))
    monkeypatch.setattr(rules, '_st', {})


def test_defaults_are_all_on(tmp_path, monkeypatch):
    _fresh(tmp_path, monkeypatch)
    assert all(rules.get().values())
    assert len(rules.public()) == len(rules.SPEC)


def test_set_and_reset(tmp_path, monkeypatch):
    _fresh(tmp_path, monkeypatch)
    ch = rules.set_rules({'n_skip21': False, 'bogus': False, 'r_bet21': 'no'})
    assert ch == [('n_skip21', False)]
    assert rules.on('n_skip21') is False and rules.on('r_bet21') is True
    rules.set_rules({'r_bet21': False})
    assert rules.reset('normal') == [('n_skip21', True)]
    assert rules.on('r_bet21') is False          # 다른 섹션은 그대로
    rules.reset()
    assert all(rules.get().values())


def test_mix_pick_default_unchanged():
    five_red = [1, 1, 1, 1, 1]
    assert mix_pick(five_red, DEFAULT_RULE) == 0
    assert mix_pick(five_red, dict(DEFAULT_RULE, all_same=True)) == 0
    assert mix_pick(five_red, dict(DEFAULT_RULE, all_same=False)) == 1
    two_one = [1, 1, -1, 0, 0]
    assert mix_pick(two_one, DEFAULT_RULE) == 0
    assert mix_pick(two_one, dict(DEFAULT_RULE, skip21=False, all_same=True)) == 1
    assert rule_text(dict(DEFAULT_RULE, all_same=True)) == rule_text(DEFAULT_RULE)
    assert '5개 모두' not in rule_text(dict(DEFAULT_RULE, all_same=False))
