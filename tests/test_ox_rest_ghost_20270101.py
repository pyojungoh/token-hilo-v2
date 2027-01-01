"""[2027-01-01 20:30~20:36 사용자(표마왕)]
① "실전 OX 도 연결이 되어 있을 때 배팅 중이 아니라면 표시는 하되 흐리게 — 결과를 내가 알 수 있게"
② "rb-17 과 18 에 OX 판도 똑같이 쉴 때 흐리게, 들어갔을 때 진하게, 역이면 보라 테두리, 정이면 노란 테두리"
둘 다 화면 표시용 자료만 더한다 — 잔고·건수·연패·다음 금액 계산은 그대로."""
import random
import time

import pytest

from services import practice as P
from services import practice_engine as E1
from services import practice_engine2 as E2

R, B = 'RED', 'BLACK'


@pytest.fixture(autouse=True)
def _tmp(tmp_path, monkeypatch):
    monkeypatch.setattr(P, 'STATE_FILE', str(tmp_path / 'practice.json'))
    monkeypatch.setattr(P, 'ROWS_FILE', str(tmp_path / 'practice_rows.jsonl'))
    P._reset_for_test()
    yield
    P._reset_for_test()


def _rows(n=400, seed=7):
    rnd = random.Random(seed); rows = []; cw = 0.5
    for i in range(n):
        a = rnd.choice([R, B]); h = rnd.random() < 0.5; o = B if a == R else R
        cw = min(0.9, max(0.1, cw + (0.05 if not h else -0.05)))
        rows.append({'gid': 1000 + i, 'actual': a, 'normal': o if h else a, 'recv': a if h else o, 'combo_w': round(cw, 2), 'combo_100r': 0.5,
                     'since': 1 + i // 90, 'mode': 'normal', 'jk': 0, 't': 1.0, 'pick': None, 'why': '', 'chop': False})
    return rows


def _base():
    return E2.base_cfg({'r_arrow': True, 'arrow_pct': 15, 'c_martin_rest': True, 'martin_rest_k': 4, 'martin_rest_win': 0, 'martin_rest_n': 10,
                        'c_short_zone': True, 'short_zone_mode': 4, 'short_zone_lose': 1, 'c_long_line': True, 'long_line_k': 7,
                        'c_warmup_norm': True, 'c_warmup_norm_n': 10}, False)


def test_engine_detail_does_not_change_picks_and_marks_rests():
    rows = _rows(); base = _base()
    for cfg in (dict(base), dict(base, **E1.PRESETS['pyo1']['cfg'])):
        pk = E2.picks(rows, cfg); det = E2._DET['last']
        assert len(det) == len(pk) == 400 and all(d is not None and len(d) == 3 for d in det)
        rest = 0
        for p, d in zip(pk, det):
            if p:                                   # 건 판: 가상 신호 = 실제 신호, 쉰 이유 없음
                assert d[1] == p and d[2] == '' and isinstance(d[0], bool)
            elif d[1]:                              # 쉰 판: 쉬지 않았다면 냈을 신호 + 이유
                assert d[1] in (R, B) and d[2]; rest += 1
        assert rest > 0
    whys = {d[2] for p, d in zip(E2.picks(rows, dict(base)), E2._DET['last']) if not p and d[1]}
    assert any('연패 뒤 쉼' in w for w in whys) and '교체 직후 쉼' in whys      # 지금 설정(짝): 4연패 뒤 쉼·교체 직후 쉼이 이유로 적힌다
    whys = {d[2] for p, d in zip(E2.picks(rows, dict(base, **E1.PRESETS['pyo1']['cfg'])), E2._DET['last']) if not p and d[1]}
    assert '교체 직후 쉼' not in whys                                               # 규칙 데스크: 교체 직후 쉼은 뺐다
    # [2027-01-02 02:12 사용자 "4연패 후 쉼은 있어야겠네"] 부스트 대기는 실전 설정을 따라간다 — 서버에서 켜면 규칙 데스크에도 걸리고, 끄면 안 걸린다
    assert any('연패 뒤 쉼' in w for w in whys)
    off = dict(base, K=0)
    whys0 = {d[2] for p, d in zip(E2.picks(rows, dict(off, **E1.PRESETS['pyo1']['cfg'])), E2._DET['last']) if not p and d[1]}
    assert not any('연패 뒤 쉼' in w for w in whys0)
    # 이번 블록이 색 블록이 아니면 지난 계산의 상세가 남아 있으면 안 된다
    assert E2.pick_last(rows[:-1] + [dict(rows[-1], actual='JOKER')], dict(base)) is None and E2.det_last() is None
    assert E2.pick_last(rows, dict(base)) == E2.picks(E2.prep(rows)[-E2.WINDOW:], dict(base))[-1] and E2.det_last() is not None


def test_desk_keeps_rest_blocks_apart_from_bets(monkeypatch):
    assert E1.PRESETS['pyo1'].get('ox_rest') and E1.PRESETS['auto_base'].get('ox_rest') and not E1.PRESETS['arrow6'].get('ox_rest')
    P.ensure_defaults()
    name = next(x['name'] for x in P.summary() if x['preset'] == 'pyo1')
    seq = iter([(None, (True, R, '시간 쉼')),        # 쉼 · 역방향 · 걸었다면 RUBY
                (B, (False, B, '')),                  # 정방향으로 ONYX 를 검
                (None, (False, None, '')),            # 신호 자체가 없던 블록 → 아무것도 안 남김
                (R, (True, R, ''))])                  # 역방향으로 RUBY 를 검
    cur = {}
    def fake_pick(rows, cfg):
        cur['v'] = next(seq); return cur['v'][0]
    monkeypatch.setattr(E2, 'pick_last', fake_pick)
    monkeypatch.setattr(E2, 'det_last', lambda: cur['v'][1])
    for d in P._load().values():
        d['on'] = d['name'] == name                  # 이 데스크만 돌림
    before = next(x for x in P.summary() if x['name'] == name)
    for g, act in ((501, R), (502, R), (503, B), (504, R)):
        P.on_round({'gid': g, 'pick': None, 'actual': act, 't': 1798800000.0 + g})
    x = next(x for x in P.summary() if x['name'] == name)
    assert [(r['gid'], r['kind'], r['pick'], r['win'], r['dir'], r['why']) for r in x['rest']] == [(501, 'rest', R, True, 'r', '시간 쉼')]
    assert [(r['gid'], r['win'], r['dir']) for r in x['recent']] == [(502, False, 'n'), (504, True, 'r')]
    assert x['bets'] == before['bets'] + 2 and x['wins'] == before['wins'] + 1      # 쉰 판은 건수·성적에 안 들어감
    assert x['balance'] == round(before['balance'] - 0.5 + 1 * P.WIN_RATE, 2)       # 0.5C 실패 → 1C 성공 (쉰 판의 '가상 성공'은 잔고에 없음)
    full = P.desk_rows(name, 50)
    assert [(r['gid'], r['kind']) for r in full] == [(501, 'rest'), (502, 'bet'), (504, 'bet')]
    other = next(x for x in P.summary() if x['preset'] == 'server')
    assert other['rest'] is None                     # 다른 연습기는 그대로 (쉰 판을 안 그림)
    # 상세가 없거나 가상 신호가 없으면 아무것도 안 적는다
    d = {'name': 'x'}; P._rest_keep(d, 1, 1.0, None, R); P._rest_keep(d, 2, 1.0, (True, None, ''), R); P._rest_keep(d, 3, 1.0, (True, R, ''), 'JOKER')
    assert 'ghost' not in d


def test_live_shows_unbet_blocks_as_ghost_only(monkeypatch):
    from services.game_state import state
    cards = {100: {'number': 5, 'label': '5', 'suit': '♦'}, 101: {'number': 2, 'label': '2', 'suit': '♠'}, 102: {'number': 11, 'label': 'J', 'suit': '♣'},
             103: {'number': 13, 'label': 'K', 'suit': '♦'}, 104: {'number': 5, 'label': '5', 'suit': '♥'}, 105: {'number': 9, 'label': '9', 'suit': '♠'}}
    monkeypatch.setattr(state, 'card', lambda g: cards.get(g), raising=False)
    P.create('r15', 100, 'office', preset='hilo_r15cap4')
    assert P.set_live('r15') == {'ok': True, 'live': 'r15'}
    now = time.time() + 5; at = int(now * 1000)
    P.on_round({'gid': 101, 'pick': None, 'actual': R, 't': now})          # 5→HI, 2 나옴 ✗ — 실전은 안 검(봇 꺼짐)
    P.on_round({'gid': 102, 'pick': None, 'actual': R, 't': now + 1})      # 정배 없음
    P.on_round({'gid': 103, 'pick': None, 'actual': R, 't': now + 2})      # J→LO, K 나옴 ✗ — 실전도 검
    P.live_log({'gameID': 103, 'pick': 'LO', 'amount': 5000, 'rate': 1.5, 'delta': -5000, 'result': 'K', 'at': at + 2000})
    P.on_round({'gid': 104, 'pick': None, 'actual': R, 't': now + 3})      # K→LO 1.2 (이 데스크는 1.5만) → 안 검
    P.on_round({'gid': 105, 'pick': None, 'actual': R, 't': now + 4})      # 5→HI, 9 나옴 ✓ — 실전은 안 검
    ls = P.live_summary()
    assert [r['gid'] for r in ls['rows']] == [103]                           # 실제 건 판은 그대로
    assert [(g['gid'], g['pick'], g['win'], g['ghost']) for g in ls['ghost']] == [(101, 'HI', False, True), (105, 'HI', True, True)]
    assert ls['ghost'][1]['prev'] and ls['ghost'][1]['rate'] == 1.5 and ls['ghost'][1]['at'] >= at
    assert ls['total']['bets'] == 1 and ls['total']['pl'] == -5000            # 안 건 판은 수익·건수에 없음
    assert P._real_seq()[1] == 1                                             # 실제 연패도 건 판만
    assert [g['gid'] for g in P.live_summary(True)['ghost']] == [101, 105]   # 'OX 전체'(파일 기록)도 같음
    P._live['since'] = int(now + 100)                                        # 연결(리셋) 전의 판은 안 보임
    assert P.live_summary()['ghost'] == []
    P.set_live('')
    assert P.live_summary()['ghost'] == []
