"""[사용자 규칙] 마틴 중 K연패면 쉬다가 가상 W승(연승 아님, 합계) 또는 최대 R판 지나면 이어서"""
import ast
import sys
import types
from pathlib import Path


def _load(monkeypatch, desk, events):
    src = Path(__file__).resolve().parents[1].joinpath('services/prediction/service.py').read_text(encoding='utf-8')
    tree = ast.parse(src)
    body = [n for n in tree.body if (isinstance(n, ast.Assign) and any(getattr(t, 'id', '') in ('_mrest', '_mrest_lock') for t in n.targets))
            or (isinstance(n, ast.FunctionDef) and n.name in ('martin_rest_step', '_martin_rest_inner', '_mrest_actual', '_joker_losses_now', '_losses_now', '_last_bet_won'))]
    rd = types.ModuleType('services.remote_desk')
    rd.public = lambda: dict(desk)
    bl = types.ModuleType('services.bet_log')
    bl.add_event = lambda t, g=0: events.append(t)
    bl.recent = lambda n=60: list(getattr(bl, 'rows', []))
    import services
    monkeypatch.setitem(sys.modules, 'services.remote_desk', rd)
    monkeypatch.setitem(sys.modules, 'services.bet_log', bl)
    monkeypatch.setattr(services, 'remote_desk', rd, raising=False)
    monkeypatch.setattr(services, 'bet_log', bl, raising=False)
    import threading
    ns = {'threading': threading, '_state': None}
    exec(compile(ast.Module(body=body, type_ignores=[]), 'service_part', 'exec'), ns)
    return ns


def test_rest_counts_rounds_and_rearms(monkeypatch):
    desk = {'martinStep': 0}
    ev = []
    ns = _load(monkeypatch, desk, ev)
    step = ns['martin_rest_step']
    assert step(100) is None
    from services.prediction import rules as _r
    monkeypatch.setattr(_r, 'num', lambda k: {'martin_rest_k': 4, 'martin_rest_n': 10, 'martin_rest_win': 0}[k])
    monkeypatch.setattr(_r, 'on', lambda k: True)
    desk['martinStep'] = 4
    r = step(101)
    assert r['k'] == 4 and r['left'] == 10 and ev
    assert step(105)['left'] == 6          # 픽이 없어도 판이 지나면 줄어듦
    assert step(111) is None               # 10판 지나면 이어서
    desk['martinStep'] = 5
    assert step(112) is None               # 같은 마틴에선 다시 안 쉼
    desk['martinStep'] = 0
    ns['_mrest']['zero_since'] = 1          # 0이 2초 넘게 이어진 것으로
    step(113)
    desk['martinStep'] = 4
    assert step(120)['left'] == 10         # 새 마틴에선 다시 쉼


def test_step_zero_flicker_does_not_rearm(monkeypatch):
    # [2026-12-28 버그] 데스크 보고가 한순간 0으로 깜빡여도(마지막 채굴은 실패) 같은 마틴 안에서 다시 쉬지 않는다
    desk = {'martinStep': 0}
    ev = []
    ns = _load(monkeypatch, desk, ev)
    import sys
    sys.modules['services.bet_log'].rows = [{'color': 'RED', 'result': 'BLACK'}]   # 마지막 채굴 실패
    from services.prediction import rules as _r
    monkeypatch.setattr(_r, 'num', lambda k: {'martin_rest_k': 4, 'martin_rest_n': 10, 'martin_rest_win': 0}[k])
    monkeypatch.setattr(_r, 'on', lambda k: True)
    ns['_mrest']['zero_since'] = 1
    step = ns['martin_rest_step']
    step(100)
    desk['martinStep'] = 4
    assert step(101)['left'] == 10
    assert step(111) is None
    desk['martinStep'] = 0                 # 깜빡임
    assert step(111) is None
    desk['martinStep'] = 5
    assert step(112) is None               # 다시 쉬면 안 됨
    assert len([e for e in ev if e.startswith('⏸')]) == 1
    sys.modules['services.bet_log'].rows = [{'color': 'RED', 'result': 'RED'}]   # 진짜 성공
    desk['martinStep'] = 0
    step(113)
    desk['martinStep'] = 4
    assert step(120)['left'] == 10


def _ox(pairs):
    return {'gids': [g for g, _ in pairs], 'acts': ''.join(a for _, a in pairs)}


def test_virtual_two_wins_not_consecutive(monkeypatch):
    desk = {'martinStep': 0}
    ev = []
    ns = _load(monkeypatch, desk, ev)
    from services.prediction import rules as _r
    monkeypatch.setattr(_r, 'num', lambda k: {'martin_rest_k': 3, 'martin_rest_n': 10, 'martin_rest_win': 2}[k])
    monkeypatch.setattr(_r, 'on', lambda k: True)
    step = ns['martin_rest_step']
    step(100, 'RED', _ox([]))
    desk['martinStep'] = 3
    hist = []
    r = step(101, 'RED', _ox(hist)); assert r['wins'] == 0 and r['need'] == 2
    hist.append((101, 'R'))                       # 가상 1승
    r = step(102, 'BLACK', _ox(hist)); assert r['wins'] == 1
    hist.append((102, 'R'))                       # 가상 패 (연승 끊김)
    r = step(103, 'RED', _ox(hist)); assert r['wins'] == 1
    r = step(103, None, _ox(hist)); assert r['wins'] == 1   # 같은 판에서 픽이 사라지면 채점 안 함
    r = step(103, 'RED', _ox(hist))
    hist.append((103, 'R'))                       # 가상 2승(합계) → 복귀
    assert step(104, 'RED', _ox(hist)) is None
    assert any('가상 2승' in e for e in ev)
    assert step(110, 'RED', _ox(hist)) is None     # 같은 마틴에선 다시 안 쉼


def test_virtual_rest_caps_at_max(monkeypatch):
    desk = {'martinStep': 3}
    ev = []
    ns = _load(monkeypatch, desk, ev)
    from services.prediction import rules as _r
    monkeypatch.setattr(_r, 'num', lambda k: {'martin_rest_k': 3, 'martin_rest_n': 10, 'martin_rest_win': 2}[k])
    monkeypatch.setattr(_r, 'on', lambda k: True)
    step = ns['martin_rest_step']
    hist = []
    for g in range(200, 210):
        r = step(g, 'RED', _ox(hist)); assert r and r['left'] == 210 - g
        hist.append((g, 'B'))                     # 계속 못 맞힘
    assert step(210, 'RED', _ox(hist)) is None     # 최대 10판이면 복귀


def test_virtual_pick_locked_at_close(monkeypatch):
    # 마감 뒤에 픽이 바뀌어도 마감 때 픽으로 채점 (286·287 O인데 못 셌던 문제)
    desk = {'martinStep': 3}
    ev = []
    ns = _load(monkeypatch, desk, ev)
    from services.prediction import rules as _r
    monkeypatch.setattr(_r, 'num', lambda k: {'martin_rest_k': 3, 'martin_rest_n': 10, 'martin_rest_win': 2}[k])
    monkeypatch.setattr(_r, 'on', lambda k: True)
    step = ns['martin_rest_step']
    hist = []
    step(286, 'RED', _ox(hist))
    step(286, 'BLACK', _ox(hist), True)          # 마감 뒤 바뀐 픽 → 무시
    hist.append((286, 'R'))
    assert step(287, 'RED', _ox(hist))['wins'] == 1
    step(287, None, _ox(hist), True)             # 마감 뒤 픽이 사라져도 무시
    hist.append((287, 'R'))
    assert step(288, 'RED', _ox(hist)) is None   # 가상 2승 → 복귀


def test_concurrent_calls_count_once(monkeypatch):
    import threading
    desk = {'martinStep': 3}
    ns = _load(monkeypatch, desk, [])
    from services.prediction import rules as _r
    monkeypatch.setattr(_r, 'num', lambda k: {'martin_rest_k': 3, 'martin_rest_n': 10, 'martin_rest_win': 2}[k])
    monkeypatch.setattr(_r, 'on', lambda k: True)
    step = ns['martin_rest_step']
    step(400, 'RED', _ox([]))
    ox = _ox([(400, 'R')])
    ts = [threading.Thread(target=step, args=(401, 'BLACK', ox)) for _ in range(20)]
    [t.start() for t in ts]; [t.join() for t in ts]
    assert ns['_mrest']['wins'] == 1


def test_joker_not_counted_for_rest(monkeypatch):
    """[사용자 규칙 2026-12-23] 조커로 진 판은 쉼 기준 연패에서 뺀다."""
    desk = {'martinStep': 0}
    ev = []
    ns = _load(monkeypatch, desk, ev)
    import services
    from services.prediction import rules as _r
    monkeypatch.setattr(_r, 'num', lambda k: {'martin_rest_k': 4, 'martin_rest_n': 10, 'martin_rest_win': 2}[k])
    monkeypatch.setattr(_r, 'on', lambda k: k != 'martin_rest_jk')   # [2027-01-02] 조커도 넣는 옵션은 기본 끔
    step = ns['martin_rest_step']
    step(200)
    # 최신부터: 실패 · 조커 · 실패 · 실패 · (성공)
    services.bet_log.rows = [
        {'color': 'RED', 'result': 'BLACK'}, {'color': 'RED', 'result': 'JOKER'},
        {'color': 'BLACK', 'result': 'RED'}, {'color': 'RED', 'result': 'BLACK'},
        {'color': 'RED', 'result': 'RED'}, {'color': 'RED', 'result': 'JOKER'}]
    desk['martinStep'] = 4
    assert step(201) is None               # 4연패지만 조커 1번 → 3연패로 셈 → 안 쉼
    services.bet_log.rows = [{'color': 'BLACK', 'result': 'RED'}] + services.bet_log.rows
    desk['martinStep'] = 5
    r = step(202)
    assert r and r['k'] == 4               # 조커 빼고 4연패 → 쉼
    assert '조커 1번 빼고' in ev[-1]


def test_joker_losses_skip_events_and_pending(monkeypatch):
    ns = _load(monkeypatch, {'martinStep': 0}, [])
    import services
    services.bet_log.rows = [
        {'color': 'RED', 'result': None}, {'text': '이벤트'}, {'color': 'RED', 'result': 'JOKER'},
        {'color': 'RED', 'result': 'BLACK'}, {'color': 'BLACK', 'result': 'BLACK'}, {'color': 'RED', 'result': 'JOKER'}]
    assert ns['_joker_losses_now']() == 1


def test_joker_from_cards_when_row_pending(monkeypatch):
    ns = _load(monkeypatch, {'martinStep': 0}, [])
    import services

    class _S:
        def cards_ascending(self):
            return [{'gameID': 10, 'joker': False}, {'gameID': 11, 'joker': True}]
    ns['_state'] = _S()
    services.bet_log.rows = [{'color': 'RED', 'result': None, 'gameID': 11}, {'color': 'RED', 'result': 'BLACK', 'gameID': 10},
                             {'color': 'RED', 'result': 'RED', 'gameID': 9}]
    assert ns['_joker_losses_now']() == 1


def test_joker_counted_when_option_on(monkeypatch):
    """[2027-01-02 사용자 "조커도 4연패에 포함 … 만들자"] martin_rest_jk 를 켜면 조커 실패도 세어 부스트 4번 잃은 자리에서 바로 쉰다."""
    desk = {'martinStep': 0}
    ns = _load(monkeypatch, desk, [])
    import services
    from services.prediction import rules as _r
    monkeypatch.setattr(_r, 'num', lambda k: {'martin_rest_k': 4, 'martin_rest_n': 10, 'martin_rest_win': 0}[k])
    monkeypatch.setattr(_r, 'on', lambda k: True)
    step = ns['martin_rest_step']
    step(200)
    services.bet_log.rows = [
        {'color': 'RED', 'result': 'BLACK'}, {'color': 'RED', 'result': 'JOKER'},
        {'color': 'BLACK', 'result': 'RED'}, {'color': 'RED', 'result': 'BLACK'},
        {'color': 'RED', 'result': 'RED'}]
    desk['martinStep'] = 4
    assert step(201) is not None


def test_forgiven_first_loss_is_counted(monkeypatch):
    """[2027-01-02 사용자 "넣어야지"] 봇이 2연승 뒤 첫 실패를 봐줘서 단계가 3이어도 실제로 4번 틀렸으면 쉰다."""
    desk = {'martinStep': 0}
    ns = _load(monkeypatch, desk, [])
    import services
    from services.prediction import rules as _r
    monkeypatch.setattr(_r, 'num', lambda k: {'martin_rest_k': 4, 'martin_rest_n': 10, 'martin_rest_win': 0}[k])
    monkeypatch.setattr(_r, 'on', lambda k: k != 'martin_rest_jk')
    step = ns['martin_rest_step']
    step(200)
    lose = lambda: {'color': 'RED', 'result': 'BLACK'}
    services.bet_log.rows = [lose(), lose(), lose(), {'color': 'RED', 'result': 'RED'}]
    desk['martinStep'] = 2                      # 3번 틀림(첫 실패는 봐줌 → 단계 2)
    assert step(201) is None
    services.bet_log.rows = [lose()] + services.bet_log.rows
    desk['martinStep'] = 3                      # 4번 틀림 · 단계는 3
    assert step(202) is not None


def test_pending_bet_result_read_from_cards(monkeypatch):
    """[2027-01-02 14:19] 네 번째 실패의 결과가 채굴 기록에 아직 안 붙었어도(봇 보고 전) 카드 색으로 보고 바로 쉰다."""
    desk = {'martinStep': 2}
    ns = _load(monkeypatch, desk, [])
    import services
    from services.prediction import rules as _r
    monkeypatch.setattr(_r, 'num', lambda k: {'martin_rest_k': 4, 'martin_rest_n': 10, 'martin_rest_win': 0}[k])
    monkeypatch.setattr(_r, 'on', lambda k: k != 'martin_rest_jk')

    class St:
        def cards_ascending(self):
            return [{'gameID': 143, 'color': 'RED'}, {'gameID': 144, 'joker': True}]
    ns['_state'] = St()
    ns['_mrest'].update(armed=True, until=0)
    lose = lambda g: {'color': 'BLACK', 'result': 'RED', 'gameID': g}
    services.bet_log.rows = [{'color': 'BLACK', 'result': None, 'gameID': 143}, lose(142), lose(141), lose(136), {'color': 'RED', 'result': 'RED', 'gameID': 135}]
    assert ns['_losses_now']() == (4, 0)
    assert ns['martin_rest_step'](144) is not None
    services.bet_log.rows = [{'color': 'RED', 'result': None, 'gameID': 143}, lose(142), lose(141), lose(136)]
    assert ns['_losses_now']()[0] == 0            # 걸려 있는 판이 맞았으면 연속 실패 아님
