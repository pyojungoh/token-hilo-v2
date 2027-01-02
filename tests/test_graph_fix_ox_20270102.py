"""[2027-01-02 18:50 사용자 "만들어"] 그래프 규칙이 실전 신호 계산(_fix_ox)에 제대로 물리는지 — 임시 자료 폴더에서 계산을 통째로 돌려 확인.
켜면: 방향은 규칙대로 · 들어갈 자리가 아니면 신호를 비움(흐린 칸용 신호는 남김) · 시간 쉼 같은 다른 쉼은 비킴. 끄면 예전 그대로. 계산 오류면 예전 방식으로."""
import json
import os
import subprocess
import sys


def test_graph_rule_in_live_signal(tmp_path):
    env = dict(os.environ, DATA_DIR=str(tmp_path))
    p = subprocess.run([sys.executable, os.path.join(os.path.dirname(__file__), '_graph_fix_ox_smoke.py')], capture_output=True, text=True, env=env, timeout=120)
    rows = {}
    for ln in p.stdout.splitlines():
        if ln.startswith('{'):
            d = json.loads(ln); rows[d['tag']] = d
    assert set(rows) == {'off', 'on_normal', 'on_recv', 'on_tangle', 'on_wait', 'on_error', 'off_again'}, p.stdout + p.stderr
    off = rows['off']
    assert off['graph'] is None and off['mix'] is None and off['time_rest'] and off['err'] == []          # 꺼져 있으면 예전 그대로(시간 쉼이 걸림)
    n = rows['on_normal']
    assert n['mix'] == 'RED' and n['recv_on'] is False and n['time_rest'] is False and n['err'] == []      # 정방향으로 들어감 · 시간 쉼은 비킴
    assert n['why'].startswith('그래프 규칙 · 정방향') and n['graph']['bet'] is True
    r = rows['on_recv']
    assert r['mix'] == 'BLACK' and r['recv_on'] is True and r['err'] == []                                 # 역방향이면 역방향 신호
    t = rows['on_tangle']
    assert t['mix'] is None and t['ghost'] == 'BLACK' and t['graph']['applied'] == 'rest' and t['why'].startswith('그래프 규칙 쉼 · 세 선이 꼬임')
    w = rows['on_wait']
    assert w['mix'] is None and '계산 대기' in w['why'] and w['recv_on'] is True and w['err'] == []           # 계산이 아직 안 되면 방향은 그대로, 신호는 비움
    e = rows['on_error']
    assert e['graph'] is None and e['time_rest'] and any('graph_live' in x for x in e['err'])              # 계산 오류 → 예전 방식(다른 쉼도 다시 작동)
    assert rows['off_again']['graph'] is None and rows['off_again']['time_rest']
