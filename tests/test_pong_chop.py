"""퐁당 분석기(직전 3장 번갈아 판에서만 성적 보고 고름) + 쉬는 구간(정상·리시버 둘 다 4연패+) 알림."""
import random

from services.prediction import daily_combo as dc
from services.prediction.mood_alerts import chop_state


def test_is_pong():
    acts = [1, -1, 1, 1, -1]
    assert dc.is_pong(acts, 3) is True        # 1,-1,1 번갈아
    assert dc.is_pong(acts, 4) is False       # -1,1,1
    assert dc.is_pong(acts, 2) is False       # 3장 안 됨
    assert dc.pong_mask(acts) == [False, False, False, True, False]


def test_search_mask_only_counts_pong_rounds():
    acts = [1, -1] * 300
    # 소스 0·1: 늘 1 → 퐁당 판(전부)에서 반은 맞고 반은 틀림
    cols = [[1] * 600, [1] * 600, [-1] * 600]
    mask = [i % 4 == 0 for i in range(600)]   # 짝수 자리만(= 실제 1인 판) 셈
    pool = dc._search(cols, acts, mask=mask, min_bets=10, min_recent=1)
    # 마스크 판에서는 실제가 늘 1 → 소스 0·1 조합은 전부 맞음, 소스 2 들어간 조합은 같은 색이 아니라 안 걸림
    assert pool and pool[0][2] == 150 and pool[0][5] == 150


def test_pick_today_pong(monkeypatch, tmp_path):
    random.seed(3)
    n = 1200
    acts = [random.choice((1, -1)) for _ in range(n)]
    keys = [f's{i}' for i in range(6)]
    rows = [tuple(random.choice((1, -1, 0)) for _ in keys) for _ in range(n)]
    monkeypatch.setattr(dc, 'REPICK_KIND', 'pong')
    monkeypatch.setattr(dc, 'REPICK', 'test-pong')
    monkeypatch.setattr(dc, '_save_pick', lambda: None)
    dc._cache.update(day=None, sig=None, picked=None)
    picked = dc.pick_today(keys, rows, acts, since=999)
    assert picked and picked[0]['mode'] == 'pong'
    assert all(p['bets'] >= dc.PONG_MIN_BETS and p['max_lose'] <= dc.MAX_LOSE_OK for p in picked)
    dc._cache.update(day=None, sig=None, picked=None)


def _ox(cells):
    return {'history': {'mix_plain': {'cells': cells}}}


def test_chop_state():
    both = list('OXOXOX') + list('XXXXOOOOXO') + [''] * 5 + list('OXOXO')   # 최근 15번 안에 둘 다 4연패
    assert chop_state(_ox(list('XXXXOOOO') + list('OXOXOXOXOXOXOXO')))[0] is False   # 15번 밖의 연패는 안 셈
    c, n, r = chop_state(_ox(both))
    assert c and n == 4 and r == 4
    only_normal = list('XXXXXOXOXOXOOXOXOX')
    assert chop_state(_ox(only_normal))[0] is False
    assert chop_state(_ox(list('XXXXOOOO')))[0] is False   # 10번 안 됨
