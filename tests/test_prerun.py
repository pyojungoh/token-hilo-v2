"""[사용자 요청 2026-12-23] 예비 채굴기: 기록만, 블록마다 한 번, EVERY 블록마다 새 후보."""
import random

from services.prediction import prerun, daily_combo as dc

RU = {'c_line_ride': False, 'n_cold': False, 'n_skip21': True, 'n_all_same': True,
      'r_bet21': True, 'r_bet_all_same': True}
NUM = lambda k: {'line_ride_k': 3, 'n_cold_n': 2}[k]


def test_signals_majority_and_receiver():
    cand = {'idx': [[0], [1], [2]], 'rule': dict(dc.DEFAULT_RULE)}
    rows = [(1, 1, -1)] * 10
    n, r = prerun.signals(cand, rows, (1, 1, -1), [1] * 10, RU, NUM)
    assert n == 0          # 3개 중 2:1 → 정방향 쉼
    assert r == -1         # 역방향은 다수결(RED)의 반대
    n, r = prerun.signals(cand, rows, (1, 1, 0), [1] * 10, RU, NUM)
    assert n == 1 and r == -1


def test_step_once_per_block_and_new_every(monkeypatch):
    prerun.reset_for_test()
    monkeypatch.setattr(prerun, 'FILE', None)
    calls = []

    def fake_select(keys, rows, acts, mode):
        calls.append(mode)
        return [{'idx': [0, 1], 'sources': ['a', 'b'], 'max_lose': 3}], dict(dc.DEFAULT_RULE), False, None, None
    monkeypatch.setattr(dc, 'select_set', fake_select)
    random.seed(1)
    rows = [(random.choice((1, -1)), random.choice((1, -1))) for _ in range(50)]
    acts = [random.choice((1, -1)) for _ in range(50)]
    for g in range(100, 100 + prerun.EVERY * 2 + 1):
        prerun.step(['a', 'b'], rows, (1, 1), acts, g, 'normal', sync=True)
        prerun.step(['a', 'b'], rows, (1, 1), acts, g, 'normal', sync=True)   # 같은 블록 두 번 → 무시
    assert calls == ['normal'] * 3
    sig = [r for r in prerun.rows() if r['k'] == 's']
    assert len(sig) == prerun.EVERY * 2          # 첫 블록엔 아직 후보 없음
    assert all(len(v) == 2 for r in sig for v in r['c'].values())
    assert sig[-1]['c']['100'] == 'R-' or len(sig[-1]['c']) == 2


def test_life_limit(monkeypatch):
    prerun.reset_for_test()
    monkeypatch.setattr(prerun, 'FILE', None)
    monkeypatch.setattr(prerun, 'EVERY', 10 ** 6)
    monkeypatch.setattr(dc, 'select_set', lambda *a: ([{'idx': [0], 'sources': ['a'], 'max_lose': 1}],
                                                     dict(dc.DEFAULT_RULE), False, None, None))
    rows = [(1,)] * 20
    for g in range(1, prerun.LIFE + 5):
        prerun.step(['a'], rows, (1,), [1] * 20, g, sync=True)
    assert prerun._st['cands'] == []
