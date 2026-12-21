from services.prediction import flow_report, rules


def _cur(**kw):
    c = {'mode': 'lose', 'bets': 36, 'wins': 22, 'max30': 2, 'max': 2, 'dead': 0, 'rounds': 75, 'avg_rounds': 160}
    c.update(kw)
    return c


def test_keep_when_healthy():
    keep, why = flow_report.keep_current(_cur())
    assert keep and '22승' in why


def test_swap_when_bad_or_old():
    assert flow_report.keep_current(_cur(max30=4))[0] is False
    assert flow_report.keep_current(_cur(dead=1))[0] is False
    assert flow_report.keep_current(_cur(rounds=250))[0] is False      # 평균 160판의 1.5배 넘음
    assert flow_report.keep_current(None)[0] is False


def test_recommend_weights_recent60():
    blk = lambda nl4, rl4: {'normal': {'rate': 0.5, 'lose4': nl4, 'max_lose': 4}, 'recv': {'rate': 0.5, 'lose4': rl4, 'max_lose': 4}}
    rep = {'blocks': [blk(1, 1), blk(1, 1)], 'last30': {}, 'recent60': blk(0, 2)}
    assert flow_report.recommend(rep)['kind'] == 'normal'      # 최근 60판 리시버 4연패+ 2번 → 정상
    rep['recent60'] = blk(2, 0)
    assert flow_report.recommend(rep)['kind'] == 'lose'


def test_rule_defaults():
    assert rules.SPEC['c_timed_keep'][0] is True
    assert rules.NUM_SPEC['timed_keep_max'][0] == 3
