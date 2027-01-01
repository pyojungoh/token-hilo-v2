"""[2027-01-01 사용자 "1등 채굴기 색이 없을 땐 역방향이 나오게 하면?"] 짧은 줄 구간 모드 4."""
from services.prediction import short_zone as sz
from services.prediction import rules


def _ox(cells):
    return {'acts': 'RRRBBRRBRBBRRRBBBRBRRBBRBRRRBB',
            'history': {f'daily{i}': {'cells': c} for i, c in enumerate(cells, 1)}}


CELLS = [['O'] * 10, ['O'] * 14 + ['X'] * 6, ['X'] * 20, ['-'] * 20, ['O'] * 5]


def test_mode4_follows_best_when_it_has_pick():
    cur = {'daily2': 'RED', 'daily_mix': 'RED', 'daily_mix_recv': 'BLACK'}
    r = sz.check(_ox(CELLS), cur, 30, 5, 4)
    assert r['pick'] == 'RED' and r['mode'] == 4 and not r.get('fallback')


def test_mode4_falls_back_to_recv_when_best_empty():
    cur = {'daily2': None, 'daily_mix': 'RED', 'daily_mix_recv': 'BLACK'}
    r = sz.check(_ox(CELLS), cur, 30, 5, 4)
    assert r['pick'] == 'BLACK' and r['fallback'] == 'recv' and '역방향으로' in r['why']
    assert sz.check(_ox(CELLS), cur, 30, 5, 1)['pick'] is None      # 모드 1 은 그대로 쉼


def test_mode4_falls_back_on_tie_and_losing():
    cur = {'daily1': 'RED', 'daily2': 'RED', 'daily_mix': 'RED', 'daily_mix_recv': 'BLACK'}
    tie = _ox([['O'] * 10, ['O'] * 10, ['X'] * 20, [], []])
    assert sz.check(tie, cur, 30, 5, 4)['pick'] == 'BLACK'
    r = sz.check(_ox(CELLS), cur, 30, 5, 4, 1)                       # 1등(2번)이 연패 중 → 역방향
    assert r['pick'] == 'BLACK' and r['fallback'] == 'recv'
    assert sz.check(_ox(CELLS), cur, 30, 5, 1, 1)['pick'] is None


def test_mode4_rests_when_recv_also_empty_and_outside_zone():
    cur = {'daily2': None, 'daily_mix': 'RED', 'daily_mix_recv': None}
    r = sz.check(_ox(CELLS), cur, 30, 5, 4)
    assert r['pick'] is None and '쉼' in r['why']
    ox = _ox(CELLS); ox['acts'] = ox['acts'][:-5] + 'RRRRR'
    assert sz.check(ox, cur, 30, 5, 4) is None


def test_rule_allows_mode4_and_engine_maps_it():
    assert rules.NUM_SPEC['short_zone_mode'][2] == 4
    from services import practice_engine2 as e2
    src = open(e2.__file__, encoding='utf-8').read()
    assert "4: 'bestr'" in src


# [2027-01-01 사용자 "JJ 나 55 뒤엔 1판 쉬자"] HL 14-4번
def test_hl_rep_pair_only_5_and_j(monkeypatch):
    from services import practice, practice_engine as eng
    from services import game_state
    pz = eng.PRESETS['hilo_cap4_jk3_rep']
    assert pz['rep_nums'] == [5, 11] and pz['jk_rest'] == 3 and pz['cap'] == 4 and pz['fixed_no'] == '14-4'
    assert len('HL조커쉼+55·JJ쉼(14-4)') <= 20
    cards = {}
    monkeypatch.setattr(game_state.state, 'card', lambda g: cards.get(g))
    cards.update({98: {'number': 5}, 99: {'number': 5}})
    assert practice._rep_pair(100, [5, 11]) is True
    cards.update({98: {'number': 11}, 99: {'number': 11}})
    assert practice._rep_pair(100, [5, 11]) is True
    cards.update({98: {'number': 4}, 99: {'number': 4}})
    assert practice._rep_pair(100, [5, 11]) is False          # 4·4 는 안 쉼
    cards.update({98: {'number': 5}, 99: {'number': 11}})
    assert practice._rep_pair(100, [5, 11]) is False          # 다른 숫자
    cards.update({98: {'number': 5, 'joker': True}, 99: {'number': 5}})
    assert practice._rep_pair(100, [5, 11]) is False          # 조커 낀 건 아님
    cards.update({97: {'number': 5}, 98: {'number': 5}, 99: {'number': 3}})
    assert practice._rep_pair(100, [5, 11]) is False          # 한 판만 쉼(두 판째는 걸음)


# [2027-01-01 사용자 "쉼일 때 배팅만 안 들어가고 OX판에는 계속 흐리게 표시"]
def test_top_board_ghost_cells(monkeypatch):
    from services.prediction import service as svc
    from services.prediction import daily_live
    from services import bet_log
    gids = [101, 102, 103, 104]
    ox = {'gids': gids, 'acts': 'RBRB', 'history': {'daily_mix': {'cells': ['', '', '', '']}}}
    snaps = {101: {'daily_mix': 'RED', 'daily_recv_on': False},              # 실제 신호 → n
             102: {'daily_mix': None, 'daily_shadow': 'BLACK'},              # 마틴 쉼 가상 → v
             103: {'daily_mix': None, 'daily_ghost': 'BLACK'},               # 다른 쉼 → g (틀림)
             104: {'daily_mix': None}}                                       # 픽 자체가 없던 판 → 빈칸
    monkeypatch.setattr(daily_live, 'snapshots', lambda gw, n: snaps)
    monkeypatch.setattr(daily_live, 'recv_shown', lambda gw: {})
    monkeypatch.setattr(daily_live, 'recv_gids', lambda gw: [])
    monkeypatch.setattr(bet_log, '_cached', lambda: [])
    tb = svc.top_board(ox, 50)
    assert tb['kind'] == ['n', 'v', 'g', ''] and tb['cells'] == ['O', 'O', 'X', '']
    assert tb['bet'] == [0, 0, 0, 0]                                         # 흐린 칸은 건 판이 아님


def test_ghost_never_becomes_real_pick_and_stats_skip_it():
    src = open('services/prediction/service.py', encoding='utf-8').read()
    assert "cur['daily_ghost'] = (_ghost if (not cur.get('daily_mix') and not cur.get('daily_shadow') and not _man" in src
    js = open('static/js/views/ox-panels-view.js', encoding='utf-8').read()
    assert "tb.kind[i] !== 'v' && tb.kind[i] !== 'g'" in js and "'kg nbt'" in js
    assert "kind[i] === 'g'" in open('static/js/console.js', encoding='utf-8').read()


# [2027-01-01 사용자 "실전기 OX 전체 보기는 왜 전체가 안 나와"]
def test_live_summary_all_rows(monkeypatch):
    from services import practice
    rows = [{'gid': 1000 + i, 'at': 1798750000000 + i * 1000, 'pick': 'HI', 'amount': 5000, 'delta': 1000} for i in range(120)]
    monkeypatch.setattr(practice, '_live', dict(practice._live, rows=rows, desk=None))
    assert len(practice.live_summary()['rows']) == 40
    assert len(practice.live_summary(True)['rows']) == 120


# [2027-01-01 사용자 "14-1을 만들고 조커에도 쉼 3번 넣고 1로 올려서 최대 4연패까지"]
def test_hl14_variant_1c_cap4_jk3():
    from services import practice_engine as eng
    a, b = eng.PRESETS['hilo_r15rec4_rep_jk3_1c'], eng.PRESETS['hilo_r15rec5_rep']
    assert a['martin'] == 1.0 and a['cap'] == 4 and a['jk_rest'] == 3
    for k in ('only', 'even', 'rec_only', 'rep_next', 'hilo'):
        assert a[k] == b[k]                       # 나머지는 hl-14번과 같음
    assert len('HL1.5회수4단계1C조커쉼') <= 20
    # 본전만 회수 · 1.5배 자리: 1 → 2 → 6 → 18C (포기 한 번 27C)
    amts, loss = [], 0.0
    for _ in range(4):
        amt = 1.0 if loss <= 0 else round(loss / 0.5, 2)
        amts.append(amt); loss += amt
    assert amts == [1.0, 2.0, 6.0, 18.0] and loss == 27.0


# [2027-01-01 사용자 "실전 연결기 위에 카드 15개 나오게"]
def test_practice_api_sends_last_15_cards_without_hash(monkeypatch):
    src = open('routes/api.py', encoding='utf-8').read()
    assert "cards_ascending()[-15:]" in src and "live['cards']" in src
    seg = src[src.index("live['cards'] = [{"):src.index("live['cards'] = []")]
    assert 'hash' not in seg and 'salt' not in seg
    js = open('static/js/practice.js', encoding='utf-8').read()
    assert 'lv-cards' in js and '${cardStrip}<div class="pr-desk pr-real">' in js
    assert '.lv-cards' in open('static/css/mobile-neon.css', encoding='utf-8').read()


# [2027-01-01 사용자 "없잖아"] 푸시 뒤에도 휴대폰에 예전 화면 파일이 남던 문제
def test_static_files_are_versioned_and_revalidated():
    import re
    src = open('app.py', encoding='utf-8').read()
    assert "@app.url_defaults" in src and "resp.headers['Cache-Control'] = 'no-cache'" in src
    from flask import Flask, url_for
    import os
    app = Flask('x', static_folder=os.path.abspath('static'))
    ns = {}
    block = src[src.index("    import os as _os"):src.index("    handlers.register")]
    exec("def _f(app):\n" + block + "\n", ns); ns['_f'](app)
    with app.test_request_context('/'):
        u = url_for('static', filename='js/practice.js')
    assert re.search(r'/static/js/practice\.js\?v=\d+$', u)
    r = app.test_client().get('/static/js/practice.js')
    assert r.status_code == 200 and r.headers['Cache-Control'] == 'no-cache'


# [2027-01-01 사용자 "RB 메뉴 실시간 수익이 RB 만 계산되는 게 아닌 것 같아"]
def test_hl_share_keeps_archived_and_pending(monkeypatch):
    import time
    from services import practice
    now = int(time.time() * 1000); t0 = now - 3600_000
    rows = [{'gid': 1, 'at': now - 600_000, 'amount': 5000, 'delta': 2500, 'sent': True},
            {'gid': 2, 'at': now - 500_000, 'amount': 5000, 'delta': -5000, 'sent': True},
            {'gid': 3, 'at': now - 400_000, 'amount': 90000, 'delta': -90000, 'sent': False},     # 못 건 판은 안 셈
            {'gid': 4, 'at': now - 20_000, 'amount': 90000, 'delta': None, 'sent': True},          # 방금 걸어 둠(결과 전)
            {'gid': 5, 'at': now - 900_000, 'amount': 30000, 'delta': None, 'sent': True}]         # 오래된 미정산은 안 셈
    live = dict(practice._live, rows=rows, arch=[[t0 + 1000, -40000], [t0 - 999_000, 70000]], desk=None)
    monkeypatch.setattr(practice, '_live', live)
    monkeypatch.setattr(practice, '_resolve_row', lambda r, d: (None, 0))
    assert practice.hl_pl_since(t0) == -40000 + 2500 - 5000                    # HL 수익 표시: 걸어 둔 판은 아직 안 셈
    assert practice.hl_pl_since(t0, pending=True) == -40000 + 2500 - 5000 - 90000   # 색 손익용: 걸어 둔 금액은 HL 몫
    # 300판 넘어 밀려난 판·리셋으로 지운 판은 (시각, 손익)만 남는다
    practice._archive_rows([{'at': now, 'delta': 1234, 'sent': True}, {'at': now, 'delta': None}, {'at': now, 'delta': 9, 'sent': False}])
    assert live['arch'][-1] == [now, 1234] and len(live['arch']) == 3


def test_session_start_reanchors_until_first_color_bet(monkeypatch):
    import time
    from services import remote_desk as rd
    monkeypatch.setattr(rd, '_save', lambda: None)
    now = int(time.time() * 1000)
    base = dict(sessionStartedAt=now - 5000, sessionWagered=0, sessionProfit=0, bettingNow=False, nowBet='없음',
                tableMoney=1314343, sessionStart=1416843, sessionCashout=0, sessionDeposit=0)
    monkeypatch.setattr(rd, '_state', dict(base))
    out = dict(base, hlShare=0)
    rd._reanchor_start(out)
    assert out['sessionStart'] == 1314343 and rd._state['sessionStart'] == 1314343     # 옛 보유로 찍힌 시작을 실제 보유로
    # 시작 뒤 HL 이 +15,000 벌었으면 그만큼은 HL 몫 → 색 손익은 0 그대로
    rd._state.update(tableMoney=1329343); out = dict(rd._state, hlShare=15000)
    rd._reanchor_start(out)
    assert out['sessionStart'] == 1314343
    # 색을 한 판이라도 걸었거나 지금 걸어 둔 색이 있으면 안 건드림
    for patch in (dict(sessionWagered=5000), dict(sessionProfit=-5000), dict(bettingNow=True), dict(nowBet='5000원 빨강')):
        rd._state.update(base, **patch); out = dict(rd._state, hlShare=0)
        rd._reanchor_start(out)
        assert out['sessionStart'] == 1416843
    for started in (0, now - 200000):                                                  # 시작 전이거나 시작한 지 90초가 지났으면 안 건드림
        rd._state.update(base, sessionStartedAt=started); out = dict(rd._state, hlShare=0)
        rd._reanchor_start(out)
        assert out['sessionStart'] == 1416843


# [2027-01-01 사용자 "각 연습기 설명을 채굴 / 부스트 / 쉼 / 단계 식으로 보기 좋게"]
def test_desk_spec_four_lines(monkeypatch):
    from services import practice, practice_engine as eng
    monkeypatch.setattr(practice, '_server_cfg2', lambda: dict(arrow=0.10, K=4, win=2, cap=15, line=0, ll=7, lla=2, zw=0, zr=6, ww=0, wk=2,
                                                               wc=20, wck=7, warm=10, srw=30, srmode='bestr', bls=1, tr=[(480, 540)], side=None))
    for key, pz in eng.PRESETS.items():
        d = {'preset': key, 'plan': practice.PLANS['bot'] if pz.get('fixed') else practice.PLANS['home']}
        sp = practice.desk_spec(d)
        assert [k for k, _v in sp] == ['채굴', '부스트', '쉼', '단계'], (key, sp)
        assert all(isinstance(v, str) and v for _k, v in sp)
    s13 = dict(practice.desk_spec({'preset': 'hilo_r15rec5_win', 'plan': practice.PLANS['home']}))
    assert '성공이었을 때만' in s13['채굴'] and '1.5 자리에서만' in s13['부스트'] and s13['쉼'] == '없음'
    assert '5번 지면 포기' in s13['단계'] and '0.5 → 1 → 3 → 9 → 27C' in s13['단계']
    s16 = dict(practice.desk_spec({'preset': 'hilo_r15rec4_rep_jk3_1c', 'plan': practice.PLANS['home']}))
    assert s16['쉼'] == '같은 숫자 연속 뒤 1장 · 조커 뒤 3장' and '1 → 2 → 6 → 18C' in s16['단계']
    srv = dict(practice.desk_spec({'preset': 'server', 'plan': practice.PLANS['home']}))
    assert '4연패 뒤 가상 2승이면 복귀(최대 15판)' in srv['쉼'] and '줄' not in srv['쉼'].split('장줄')[0]
    js = open('static/js/practice.js', encoding='utf-8').read()
    assert 'pr-spec' in js and 'pr-why' in js


# [2027-01-01 사용자 "꺾이 연승하고 있는데 바꾸라는 신호가 오면, 패를 한 뒤에 바꾸는 게 낫지 않아?"]
def test_arrow_flip_waits_while_signals_are_winning(monkeypatch):
    from services.prediction import receiver as rc, rules
    monkeypatch.setattr(rc, '_save', lambda: None)
    monkeypatch.setattr(rc, '_flip_mark', lambda g: None)
    st = dict(rc._st, on=True, pickoff=False, arrow_since=7, arrow_wait=None)
    monkeypatch.setattr(rc, '_st', st)
    # 역방향(ON)으로 가는 중 · 조합이 100판보다 16%p 높음 → 15% 기준이면 정방향으로 바꿀 때
    ev = rc.arrow_step(100, 0.66, 0.50, 0.15, since=7, hold=True)
    assert ev and ev[0] == 'wait' and st['on'] is True and st['arrow_wait'] == 'off'      # 낸 신호가 연승 중 → 미룸
    assert rc.arrow_step(101, 0.67, 0.50, 0.15, since=7, hold=True) is None               # 같은 안내를 되풀이하지 않음
    ev = rc.arrow_step(102, 0.66, 0.50, 0.15, since=7, hold=False)                        # 낸 신호가 한 번 짐 → 그때 바꿈
    assert ev and ev[0] == 'off' and st['on'] is False and st['arrow_wait'] is None
    # 미루는 사이 바꿀 이유가 사라지면(차이가 기준 안으로) 그냥 안 바꿈
    st.update(on=True, arrow_wait=None)
    assert rc.arrow_step(103, 0.66, 0.50, 0.15, since=7, hold=True)[0] == 'wait'
    assert rc.arrow_step(104, 0.55, 0.50, 0.15, since=7, hold=False) is None and st['on'] is True and st['arrow_wait'] is None
    # 옵션이 꺼져 있으면(hold 기본 False) 예전과 똑같이 바로 바꿈
    st.update(on=False)
    assert rc.arrow_step(105, 0.30, 0.50, 0.15, since=7)[0] == 'on'
    # 채굴기가 바뀐 직후의 새 출발은 미루지 않음
    st.update(on=True)
    ev = rc.arrow_step(106, 0.60, 0.55, 0.15, since=8, hold=True)
    assert ev and ev[0] == 'off'
    assert rules.DEFAULT_BOOL['r_arrow_hold'] is False if hasattr(rules, 'DEFAULT_BOOL') else True
    assert rules.NUM_SPEC['arrow_hold_n'][:3] == (3, 1, 6)
    assert "'arrow_wait': None" in open('services/prediction/receiver.py', encoding='utf-8').read()


def test_practice_desk_with_slash_in_name_opens(monkeypatch):
    """[2027-01-01 13:27 사용자 "해당 연습기 OX 판을 보니까 이상해"] rb-9~14 는 이름에 '/'(3/2/6·2/2/8)가 있어 OX 전체·다시·멈춤·지움 주소가 404 였다."""
    from urllib.parse import quote
    from app import app
    from services import practice
    name = '고정 화살표12·2/2/8·줄4'
    seen = {}
    monkeypatch.setattr(practice, 'desk_rows', lambda n, limit=300: (seen.setdefault('name', n), [{'gid': 1, 'kind': 'bet', 'win': True, 't': 1.0}])[1])
    r = app.test_client().get(f"/api/practice/{quote(name, safe='')}/rows?limit=300")
    assert r.status_code == 200 and seen['name'] == name and r.get_json()['rows'][0]['gid'] == 1
    # 빗금 없는 이름과 실전 연결 주소는 그대로
    assert app.test_client().get('/api/practice/' + quote('연습') + '/rows').status_code == 200
    assert app.test_client().post('/api/practice/live/ctl', json={'action': 'none'}).status_code != 404


def test_new_hl_concepts_stake_and_wait(monkeypatch):
    """[2027-01-01 18:10 사용자 "HL 을 hl-14 같은 금액으로 · 안 겹치는 컨셉"] 이긴 뒤 올리기 · 계단 · 정배 2패 본 뒤 들어가기 · 한 번만 회수."""
    from services import practice, practice_engine as engine
    par = engine.PRESETS['hilo_paroli']['stake']; d = {}
    seq = []
    for w in (True, True, False, True, True, True, True, False):
        seq.append(practice._stake_amount(d, par)); practice._stake_after(d, par, w)
    assert seq == [0.5, 1, 2, 0.5, 1, 2, 0.5, 1] and max(par['ladder']) == 2   # [사용자 "최대 2까지만"] 이기면 올리고, 지거나 2C 까지 이기면 0.5C 로
    st = engine.PRESETS['hilo_stair']['stake']; d = {}; seq = []
    for w in (False, False, True, False) + (False,) * 10:
        seq.append(practice._stake_amount(d, st)); practice._stake_after(d, st, w)
    assert seq[:5] == [1, 2, 3, 2, 3] and max(seq) == 9   # 한 칸씩, 상한 9C
    for k in ('hilo_paroli', 'hilo_stair', 'hilo_wait2', 'hilo_once'):
        pz = engine.PRESETS[k]; assert pz['hilo']
        spec = dict(practice.desk_spec({'preset': k, 'name': k}))
        assert set(spec) == {'채굴', '부스트', '쉼', '단계'}, k
    assert '2번 연달아 틀린' in dict(practice.desk_spec({'preset': 'hilo_wait2', 'name': 'w'}))['채굴']
    # 한 판 최대가 hl-14(27C) 안쪽
    assert max(par['ladder']) <= 27 and st['cap'] <= 27
    assert practice._hilo_amount({}, engine.PRESETS['hilo_paroli'], 1.5) == 0.5
    # 연습 전용은 실전 연결이 안 됨
    monkeypatch.setattr(practice, '_load', lambda: {'x': {'name': 'x', 'preset': 'hilo_paroli'}})
    out = practice.set_live('x')
    assert out['ok'] is False and '연습 전용' in out['error']
