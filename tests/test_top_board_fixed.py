"""[사용자 요청] 상단 OX는 그때 화면에 떴던 픽으로만 — 분석기 교체 뒤에도 지난 칸이 안 바뀐다"""
import ast
import sys
import types
from pathlib import Path


def test_top_board_uses_frozen_picks(monkeypatch):
    src = Path(__file__).resolve().parents[1].joinpath('services/prediction/service.py').read_text(encoding='utf-8')
    tree = ast.parse(src)
    body = [n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name == 'top_board']
    live = {284: {'daily_mix': None, 'daily_shadow': 'RED'}, 286: {'daily_mix': None}, 287: {'daily_mix': 'BLACK', 'daily_recv_on': True}, 288: {'daily_mix': 'RED'}}
    dl = types.SimpleNamespace(
        snapshots=lambda gids, since=0: {g: live[g] for g in gids if g in live},
        recv_shown=lambda gids: {}, recv_gids=lambda gids: [])
    bl = types.ModuleType('services.bet_log')
    bl._read = lambda: [{'gameID': 288, 'color': 'RED'}]
    bl._cached = bl._read   # [2026-12-24] 상단 OX는 읽기 전용 기억본을 씀
    import services
    monkeypatch.setitem(sys.modules, 'services.bet_log', bl)
    monkeypatch.setattr(services, 'bet_log', bl, raising=False)
    ns = {'daily_live': dl}
    exec(compile(ast.Module(body=body, type_ignores=[]), 'service_part', 'exec'), ns)
    # 새 분석기로 다시 계산한 과거(history)는 전부 O 라도, 그때 픽 기준으로 채점
    ox = {'gids': [284, 285, 286, 287, 288], 'acts': 'RRRRR',
          'history': {'daily_mix': {'cells': ['O', 'O', 'O', 'O', 'O']}}}
    tb = ns['top_board'](ox, 50)
    assert tb['cells'] == ['O', 'O', '', 'X', 'O']     # 284 마틴 쉼 가상 · 285는 기록 없음 → 예전 방식
    assert tb['kind'] == ['v', 'n', '', 'r', 'n']
    assert tb['bet'] == [0, 0, 0, 0, 1]
