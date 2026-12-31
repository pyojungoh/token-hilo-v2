"""[사용자 2026-12-31 20:09 "연습기를 왜 활용 안 해" · "HL 과 RB 를 탭으로, 번호도 rb-1 · hl-1"]
- 고정 설정 데스크: 서버 옵션을 따라가지 않고 정해 둔 조합으로만 계산 (봇 금액표 8단계)
- 번호: 색 데스크 rb-N · HL 데스크 hl-N, 옛 번호는 old_no 로 남김"""
import pytest

from services import practice
from services import practice_engine as engine
from services import practice_engine2 as engine2


@pytest.fixture(autouse=True)
def _tmp(tmp_path, monkeypatch):
    monkeypatch.setattr(practice, 'STATE_FILE', str(tmp_path / 'practice.json'))
    monkeypatch.setattr(practice, 'ROWS_FILE', str(tmp_path / 'practice_rows.jsonl'))
    practice._reset_for_test()
    practice._rows_loaded = True
    practice._rows.clear()
    yield
    practice._reset_for_test()


def test_fixed_presets_registered_and_full_cfg():
    for k in engine2.FIXED:
        assert engine.PRESETS[k].get('fixed') and not engine.PRESETS[k].get('hilo')
        cfg = engine2.fixed_cfg(k)
        for need in ('arrow', 'K', 'win', 'cap', 'line', 'll', 'zw', 'zr', 'srmode', 'tr'):
            assert need in cfg
    assert engine2.fixed_cfg('fx_a13')['arrow'] == 0.13 and engine2.fixed_cfg('fx_a10')['arrow'] == 0.10
    assert engine2.fixed_cfg('fx_a12_k2')['K'] == 2 and engine2.fixed_cfg('fx_a12_k2')['line'] == 4
    assert engine2.fixed_cfg('fx_a13')['line'] == 3   # 바탕은 안 바뀜(복사본)


def test_numbering_rb_and_hl_with_old_numbers():
    desks = practice._load()
    desks.clear()
    for i, (name, preset, no) in enumerate((('연습', 'server', 1), ('화살표12', 'arrow12', 2), ('HL마틴', 'hilo_boost', 9),
                                            ('HL4단계한도', 'hilo_cap4', 14), ('HL본전', 'hilo_cap4_even', '14-1'), ('HL조커', 'hilo_cap4_jk3', '14-3'),
                                            ('HL1.5회수5단계', 'hilo_r15rec5', 17), ('색몰림', 'color_mom', 8))):
        d = practice._new(name, 100, 'home', '', preset); d['no'] = no; d['created'] = 100 + i; desks[name] = d
    practice._number_desks(desks)
    got = {n: (d['no'], d.get('old_no')) for n, d in desks.items()}
    assert got['연습'] == ('rb-1', '1') and got['화살표12'] == ('rb-2', '2') and got['색몰림'] == ('rb-3', '8')
    assert got['HL마틴'] == ('hl-1', '9') and got['HL4단계한도'] == ('hl-2', '14')
    assert got['HL본전'] == ('hl-3', '14-1') and got['HL조커'] == ('hl-4', '14-3') and got['HL1.5회수5단계'] == ('hl-5', '17')
    # 한 번 받은 번호는 그대로 · 새 데스크는 그 종류의 다음 번호
    desks['새HL'] = practice._new('새HL', 100, 'home', '', 'hilo_winm')
    desks['새RB'] = practice._new('새RB', 100, 'home', '', 'sz_rest')
    practice._number_desks(desks)
    assert desks['새HL']['no'] == 'hl-6' and desks['새RB']['no'] == 'rb-4' and desks['연습']['no'] == 'rb-1'
    assert not desks['새HL'].get('old_no')
    # 지워도 번호를 다시 쓰지 않음(가장 큰 번호 + 1)
    desks.pop('화살표12'); desks['또RB'] = practice._new('또RB', 100, 'home', '', 'sz_auto')
    practice._number_desks(desks)
    assert desks['또RB']['no'] == 'rb-5'


def test_summary_kind_order_and_fixed_flag():
    practice.ensure_defaults()
    s = practice.summary()
    kinds = [x['kind'] for x in s]
    assert kinds == sorted(kinds, key=lambda k: 0 if k == 'rb' else 1)   # rb 먼저, hl 다음
    assert all(x['no'].startswith(x['kind'] + '-') for x in s)
    rb = [int(x['no'].split('-')[1]) for x in s if x['kind'] == 'rb']; hl = [int(x['no'].split('-')[1]) for x in s if x['kind'] == 'hl']
    assert rb == sorted(rb) and hl == sorted(hl) and len(set(rb)) == len(rb) and len(set(hl)) == len(hl)
    fx = [x for x in s if x['fixed']]
    assert len(fx) == len(engine2.FIXED) and all(x['kind'] == 'rb' and x['plan'] == practice.PLANS['bot'] for x in fx)
    practice.ensure_defaults()   # 두 번 불러도 더 안 생김
    assert len(practice.summary()) == len(s)


def _row(g, normal, recv, actual, pick=None, cw=0.5, c1=0.5):
    return {'gid': g, 'pick': pick, 'normal': normal, 'recv': recv, 'actual': actual, 'mode': 'normal', 'since': 1,
            'combo_w': cw, 'combo_100r': c1, 't': 1767150000.0 + g * 20}   # 12-31 12:00 KST 근처(시간 쉼 12:00~12:30 밖이 되게 아래에서 옮김)


def test_fixed_desk_ignores_server_options(monkeypatch):
    """고정 데스크는 서버 옵션(_server_cfg2)이 무엇이든 같은 신호를 낸다 · '한 가지만 다르게' 데스크는 서버 옵션을 따라간다."""
    assert practice.create('고정13', 100, 'home', '', 'fx_a13')['ok']
    assert practice.create('역고정', 100, 'home', '', 'recv_only')['ok']
    assert practice._load()['고정13']['plan'] == practice.PLANS['bot']
    calls = []
    monkeypatch.setattr(practice, '_server_cfg2', lambda: (calls.append(1), engine2.base_cfg({'r_arrow': True, 'arrow_pct': 50}, False))[1])
    rows = []
    t0 = 1767157200.0   # 2026-12-31 14:00 KST — 시간 쉼 창 밖
    for g in range(1, 60):
        act = 'RED' if (g // 3) % 2 else 'BLACK'   # 3장 줄 반복
        r = {'gid': g, 'pick': None, 'normal': 'RED' if g % 2 else 'BLACK', 'recv': 'BLACK' if g % 2 else 'RED', 'actual': act,
             'mode': 'normal', 'since': 1, 'combo_w': 0.5, 'combo_100r': 0.5, 't': t0 + g * 20}
        rows.append(r); practice.on_round(dict(r))
    want = engine2.picks(engine2.prep(rows), engine2.fixed_cfg('fx_a13'))
    d = practice._load()['고정13']
    assert d['bets'] == sum(1 for p in want if p)        # 고정 조합으로 계산한 신호 수만큼만 걸었다
    assert calls                                         # 역고정 데스크는 서버 옵션을 읽었다
    assert practice._load()['역고정']['bets'] > 0


def test_pick_last_handles_joker_rows():
    rows = [{'gid': g, 'normal': 'RED', 'recv': 'BLACK', 'actual': 'RED' if g != 5 else None, 'mode': 'normal', 'since': 1,
             'combo_w': 0.5, 'combo_100r': 0.5, 't': 1767157200.0 + g * 20} for g in range(1, 12)]
    pr = engine2.prep(rows)
    assert len(pr) == 10 and [r['jk'] for r in pr][4] == 1 and 'jk' not in rows[5]   # 조커는 다음 색 블록에 붙고 원본은 그대로
    assert engine2.pick_last(rows[:5], engine2.fixed_cfg('fx_a13')) is None            # 이번 블록이 조커면 신호 없음
    assert engine2.pick_last(rows, engine2.fixed_cfg('fx_a13')) in ('RED', 'BLACK', None)


def test_live_mark_unsent_removes_phantom_rows_from_money():
    """[2026-12-31 23:45] 사이트엔 없는데 '걸었다'고 적힌 HL 판을 못 걸음으로 바꾸면 수익·건수·다음 금액 계산에서 빠진다."""
    practice.ensure_defaults()
    name = next(n for n, d in practice._load().items() if d.get('preset') == 'hilo_cap4_jk3')
    assert practice.set_live(name, True)['ok']
    import time as _t
    now = int(_t.time() * 1000) + 60000
    for g, amt, delta in ((101, 5000, 2500), (102, 5000, -5000), (103, 20000, -20000), (104, 60000, -60000), (105, 450000, -450000)):
        practice.live_log({'gameID': g, 'pick': 'HI', 'amount': amt, 'result': 'x', 'delta': delta, 'at': now, 'rate': 1.5})
    loss, n = practice._real_seq()
    assert n == 4 and abs(loss - 53.5) < 1e-6
    out = practice.live_mark_unsent(102, 105, '사이트 기록에 없음')
    assert out == {'ok': True, 'changed': 4}
    assert practice._real_seq() == (0.0, 0)                       # 안 잃은 돈은 되찾으려 하지 않는다
    st = practice._live_stats(practice._live['rows'])
    assert st['bets'] == 1 and st['pl'] == 2500
    assert practice.live_mark_unsent(102, 105)['changed'] == 0     # 두 번 해도 그대로
    assert not practice.live_mark_unsent(5, 1)['ok']


def test_unsent_row_from_bot_is_not_counted():
    """봇이 '눌렀지만 안 들어감'(sent False)으로 보낸 판은 실전 연패·수익에 안 들어간다."""
    practice.ensure_defaults()
    name = next(n for n, d in practice._load().items() if d.get('preset') == 'hilo_cap4_jk3')
    assert practice.set_live(name, True)['ok']
    import time as _t
    now = int(_t.time() * 1000) + 60000
    practice.live_log({'gameID': 201, 'pick': 'LO', 'amount': 5000, 'result': '', 'delta': None, 'at': now, 'sent': False, 'rate': 1.5})
    assert practice._live['rows'][-1]['sent'] is False
    assert practice._real_seq() == (0.0, 0)
    assert practice._live_stats(practice._live['rows'])['bets'] == 0
