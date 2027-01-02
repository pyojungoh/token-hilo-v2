"""test_graph_fix_ox_20270102 가 따로 띄우는 스크립트(임시 DATA_DIR) — 실전 신호 계산(_fix_ox)을 그래프 규칙 켬/끔/쉼/오류로 통째로 돌려 한 줄씩 찍는다."""
import contextlib
import io
import json
import os
import random
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from services import graph_live  # noqa: E402
from services.prediction import rules, service, time_rest  # noqa: E402

rnd = random.Random(3)
gids = list(range(9000, 9200)); acts = ''.join(rnd.choice('RB') for _ in gids)
time_rest.check = lambda on, busy: ({'label': '시험', 'left_min': 1}, None)      # 시간 쉼이 항상 걸리는 상황


def run(tag, on, dec):
    rules.set_rules({'r_graph': on, 'r_arrow': True, 'r_pyo': True})
    graph_live.decide = (lambda *a, **k: dec) if dec != 'raise' else (lambda *a, **k: 1 / 0)
    ox = {'current': {'daily_mix': 'RED', 'daily_mix_normal': 'RED', 'daily_mix_recv': 'BLACK', 'daily1': 'RED', 'daily2': 'RED'},
          'gids': gids, 'acts': acts, 'jokers': [], 'daily_mode': 'normal', 'daily_since': 9000, 'mood': {'combo_w': 0.58, 'combo_100r': 0.5, 'ana_w': 0.45}, 'daily_retired': []}
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        service._fix_ox(ox, 9200)
    cur = ox['current']
    print(json.dumps({'tag': tag, 'mix': cur.get('daily_mix'), 'ghost': cur.get('daily_ghost'), 'recv_on': cur.get('daily_recv_on'), 'graph': ox.get('graph'), 'why': ox.get('pick_why'),
                      'time_rest': bool(ox.get('time_rest')), 'err': [ln for ln in buf.getvalue().splitlines() if '오류' in ln]}, ensure_ascii=False))


D = {'gid': 9200, 'recv': False, 'bet': True, 'rest': None, 'why': '정방향 (조합 58 · 회색선 50 · +8 · 전체 45)', 'kind': '', 'df': 8.0, 'gp': 13.0, 'man': False, 'hold_left': 0}
run('off', False, None)
run('on_normal', True, D)
run('on_recv', True, dict(D, recv=True, why='역방향 (…)'))
run('on_tangle', True, dict(D, recv=True, bet=False, rest='세 선이 꼬임(±3%p) — 안 검', kind='tangle'))
run('on_wait', True, None)
run('on_error', True, 'raise')
run('off_again', False, None)
