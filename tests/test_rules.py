"""메뉴 > 규칙: 기본값은 지금까지 동작 그대로, 끄면 그 규칙만 빠진다."""
from services.prediction import rules
from services.prediction.daily_combo import DEFAULT_RULE, mix_pick, rule_text


def _fresh(tmp_path, monkeypatch):
    monkeypatch.setattr(rules, 'FILE', str(tmp_path / 'r.json'))
    monkeypatch.setattr(rules, '_st', {})


def test_defaults_are_all_on(tmp_path, monkeypatch):
    _fresh(tmp_path, monkeypatch)
    assert rules.get() == {k: v[0] for k, v in rules.SPEC.items()}
    assert len(rules.public()) == len(rules.SPEC) + len(rules.NUM_SPEC)


def test_set_and_reset(tmp_path, monkeypatch):
    _fresh(tmp_path, monkeypatch)
    ch = rules.set_rules({'n_skip21': False, 'bogus': False, 'r_bet21': 'no'})
    assert ch == [('n_skip21', False)]
    assert rules.on('n_skip21') is False and rules.on('r_bet21') is True
    rules.set_rules({'r_bet21': False})
    assert rules.reset('normal') == [('n_skip21', True)]
    assert rules.on('r_bet21') is False          # 다른 섹션은 그대로
    rules.reset()
    assert rules.get() == {k: v[0] for k, v in rules.SPEC.items()}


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


def test_num_rules(tmp_path, monkeypatch):
    _fresh(tmp_path, monkeypatch)
    assert rules.num('n_cold_n') == 2 and rules.num('r_pong_k') == 4 and rules.num('c_warmup_n') == 10
    assert rules.num('chop_n') == 15 and rules.num('chop_k') == 4 and rules.num('c_pong_k') == 3
    ch = rules.set_rules({'n_cold_n': 3, 'r_pong_k': 99, 'chop_n': 'x', 'c_warmup_n': True})
    assert ('n_cold_n', 3) in ch and ('r_pong_k', 8) in ch and len(ch) == 2   # 범위 밖은 끝값, 글자·참거짓은 무시
    assert rules.num('r_pong_k') == 8
    assert rules.reset('recv') == [('r_pong_k', 4)]
    assert rules.num('n_cold_n') == 3
    nums = [r for r in rules.public() if r.get('type') == 'num']
    assert len(nums) == len(rules.NUM_SPEC)


def test_streak_mask_n():
    from services.prediction.daily_combo import streak_masks
    cols = [[1, 1, 1]]
    acts = [-1, -1, -1]
    assert streak_masks(cols, acts, n=2)[1] == {0}
    assert streak_masks(cols, acts, n=4)[1] == set()


def test_flip_step(tmp_path, monkeypatch):
    from services.prediction import receiver
    monkeypatch.setattr(receiver, 'FILE', str(tmp_path / 'rc.json'))
    receiver.set_on(False, 1)
    assert receiver.flip_step(10, 0.50, 0.45, 0.52) is None          # 사이: 그대로
    assert receiver.flip_step(11, 0.44, 0.45, 0.52)[0] == 'on'
    assert receiver.flip_step(12, 0.50, 0.45, 0.52) is None          # 켜진 채 사이: 그대로
    assert receiver.flip_step(13, 0.53, 0.45, 0.52)[0] == 'off'
    assert receiver.get()['reset_gid'] == 13
    assert receiver.flip_step(14, None, 0.45, 0.52) is None
    receiver.pop_events()


def test_flip_auto_swap(tmp_path, monkeypatch):
    from services.prediction import auto_swap as service, daily_combo
    _fresh(tmp_path, monkeypatch)
    calls = []
    monkeypatch.setattr(daily_combo, 'request_repick', lambda kind, reco=None: calls.append(kind))
    monkeypatch.setattr(service, '_auto_swap', {'at': 0.0})
    ox = {'daily_retired': ['daily1', 'daily2', 'daily3'], 'gids': [], 'acts': ''}
    rules.set_rules({'r_flip_swap': False})
    service.check(ox, 1)
    assert calls == []                       # 사망 자동 교체 꺼져 있으면 안 함
    rules.set_rules({'r_flip_swap': True})   # 조합전환과 상관없이 (2026-12-21)
    service.check(dict(ox, daily_retired=['daily1', 'daily2']), 1)
    assert calls == []                       # 사망 2개면 안 함
    service.check(ox, 1)
    assert len(calls) == 1
    service.check(ox, 2)
    assert len(calls) == 1                   # 10분 안엔 다시 안 함


def test_prefer_max4_first():
    from services.prediction import daily_combo as dc
    import random
    random.seed(1)
    acts = [random.choice((1, -1)) for _ in range(1000)]
    # 소스 3개: 0번은 정답과 같음(연패 0), 1·2번은 무작위
    cols = [list(acts), [random.choice((1, -1)) for _ in acts], [random.choice((1, -1)) for _ in acts]]
    pool = dc._search(cols, acts, min_bets=1, min_recent=0)
    tiers = [0 if p[4] <= dc.PREFER_MAX else 1 for p in pool]
    assert tiers == sorted(tiers)   # 4회 이하가 항상 앞


def test_arrow_step(tmp_path, monkeypatch):
    from services.prediction import receiver
    monkeypatch.setattr(receiver, 'FILE', str(tmp_path / 'ar.json'))
    for k in ('flip_hist', 'reset_gid', 'pickoff'):
        monkeypatch.setitem(receiver._st, k, [] if k == 'flip_hist' else (False if k == 'pickoff' else receiver._st.get(k)))
    receiver.set_on(False, 1)
    assert receiver.arrow_step(10, 0.47, 0.52, 0.08) is None        # 5%p 차이: 그대로
    assert receiver.arrow_step(11, 0.43, 0.52, 0.08)[0] == 'on'     # 9%p ↘ → ON
    assert receiver.arrow_step(12, 0.55, 0.52, 0.08) is None        # 켜진 채 3%p ↗: 그대로
    assert receiver.arrow_step(13, 0.61, 0.52, 0.08)[0] == 'off'    # 9%p ↗ → OFF
    assert receiver.arrow_step(14, None, 0.52, 0.08) is None


def test_arrow_rule_defaults():
    assert rules.SPEC['r_arrow'][0] is True
    assert rules.NUM_SPEC['arrow_pct'][0] == 5


def test_arrow_reset_on_repick(tmp_path, monkeypatch):
    from services.prediction import receiver
    monkeypatch.setattr(receiver, 'FILE', str(tmp_path / 'ar2.json'))
    for k in ('flip_hist', 'reset_gid', 'pickoff', 'arrow_since'):
        monkeypatch.setitem(receiver._st, k, [] if k == 'flip_hist' else (False if k == 'pickoff' else None))
    receiver.set_on(True, 1)
    receiver._st['arrow_since'] = 100
    # 분석기 바뀜(since 200): 새 조합 화살표 없음 → OFF 로 다시 시작
    assert receiver.arrow_step(201, 0.50, 0.51, 0.05, since=200)[0] == 'off'
    assert receiver.arrow_step(202, 0.50, 0.51, 0.05, since=200) is None
    # 다시 바뀜(since 300): 새 조합 ↘ → ON
    assert receiver.arrow_step(301, 0.40, 0.52, 0.05, since=300)[0] == 'on'
    receiver.pop_events()
