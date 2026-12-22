"""[사용자 규칙] 마틴 중 K연패면 쉬다가 가상 W승(연승 아님, 합계) 또는 최대 R판 지나면 이어서"""
import ast
import sys
import types
from pathlib import Path


def _load(monkeypatch, desk, events):
    src = Path(__file__).resolve().parents[1].joinpath('services/prediction/service.py').read_text(encoding='utf-8')
    tree = ast.parse(src)
    body = [n for n in tree.body if (isinstance(n, ast.Assign) and any(getattr(t, 'id', '') in ('_mrest', '_mrest_lock') for t in n.targets))
            or (isinstance(n, ast.FunctionDef) and n.name in ('martin_rest_step', '_martin_rest_inner', '_mrest_actual'))]
    rd = types.ModuleType('services.remote_desk')
    rd.public = lambda: dict(desk)
    bl = types.ModuleType('services.bet_log')
    bl.add_event = lambda t, g=0: events.append(t)
    import services
    monkeypatch.setitem(sys.modules, 'services.remote_desk', rd)
    monkeypatch.setitem(sys.modules, 'services.bet_log', bl)
    monkeypatch.setattr(services, 'remote_desk', rd, raising=False)
    monkeypatch.setattr(services, 'bet_log', bl, raising=False)
    import threading
    ns = {'threading': threading}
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
    step(113)
    desk['martinStep'] = 4
    assert step(120)['left'] == 10         # 새 마틴에선 다시 쉼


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
