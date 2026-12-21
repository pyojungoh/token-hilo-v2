from services.prediction import option_reco


def _cur(**kw):
    base = {'r_flip': True, 'r_flip_shake': False, 'r_flip_line': False, 'r_flip_swap': False,
            'chop_rest': False, 'sentry': False, 'flip': (50, 65)}
    base.update(kw)
    return base


def test_only_changes_listed():
    info = {'chop': True, 'n_lose4': 3, 'r_lose4': 4, 'shake': 3, 'shake_k': 3, 'long_pct': 20,
            'flip_best': (40, 58, '더 나음')}
    keys = {c['key']: c['to'] for c in option_reco.plan(_cur(), info)}
    assert keys == {'chop_rest': True, 'r_flip_shake': True, 'r_flip_line': True, 'r_flip_swap': True, 'flip': [40, 58]}
    # 이미 그렇게 돼 있으면 안 나옴
    done = _cur(chop_rest=True, r_flip_shake=True, r_flip_line=True, r_flip_swap=True, flip=(40, 58))
    assert option_reco.plan(done, info) == []


def test_calm_turns_off_chop_and_sentry_off_with_flip():
    info = {'chop': False, 'n_lose4': 1, 'r_lose4': 0, 'shake': 0, 'shake_k': 3, 'long_pct': 5}
    keys = {c['key']: c['to'] for c in option_reco.plan(_cur(chop_rest=True, r_flip_shake=True, r_flip_swap=True, sentry=True), info)}
    assert keys == {'chop_rest': False, 'r_flip_shake': False, 'sentry': False}


def test_no_flip_options_when_flip_off():
    info = {'chop': False, 'n_lose4': 2, 'r_lose4': 2, 'shake': 5, 'long_pct': 40, 'flip_best': (40, 58, 'x')}
    assert option_reco.plan(_cur(r_flip=False), info) == []
