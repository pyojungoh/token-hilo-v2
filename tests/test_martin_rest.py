"""[사용자 규칙] 마틴 중 K연패면 R판(1판 = 1번) 쉬고 이어서"""
import ast
import sys
import types
from pathlib import Path


def _load(monkeypatch, desk, events):
    src = Path(__file__).resolve().parents[1].joinpath('services/prediction/service.py').read_text(encoding='utf-8')
    tree = ast.parse(src)
    body = [n for n in tree.body if (isinstance(n, ast.Assign) and any(getattr(t, 'id', '') == '_mrest' for t in n.targets))
            or (isinstance(n, ast.FunctionDef) and n.name == 'martin_rest_step')]
    rd = types.ModuleType('services.remote_desk')
    rd.public = lambda: dict(desk)
    bl = types.ModuleType('services.bet_log')
    bl.add_event = lambda t, g=0: events.append(t)
    import services
    monkeypatch.setitem(sys.modules, 'services.remote_desk', rd)
    monkeypatch.setitem(sys.modules, 'services.bet_log', bl)
    monkeypatch.setattr(services, 'remote_desk', rd, raising=False)
    monkeypatch.setattr(services, 'bet_log', bl, raising=False)
    ns = {}
    exec(compile(ast.Module(body=body, type_ignores=[]), 'service_part', 'exec'), ns)
    return ns


def test_rest_counts_rounds_and_rearms(monkeypatch):
    desk = {'martinStep': 0}
    ev = []
    ns = _load(monkeypatch, desk, ev)
    step = ns['martin_rest_step']
    assert step(100) is None
    desk['martinStep'] = 4
    r = step(101)
    assert r == {'k': 4, 'left': 10} and ev
    assert step(105)['left'] == 6          # 픽이 없어도 판이 지나면 줄어듦
    assert step(111) is None               # 10판 지나면 이어서
    desk['martinStep'] = 5
    assert step(112) is None               # 같은 마틴에선 다시 안 쉼
    desk['martinStep'] = 0
    step(113)
    desk['martinStep'] = 4
    assert step(120)['left'] == 10         # 새 마틴에선 다시 쉼
