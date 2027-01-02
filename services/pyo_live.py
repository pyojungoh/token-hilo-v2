"""[2027-01-01 21:15 사용자(표마왕) "내가 만든 규칙을 적용시켜 · 화살표 ON 일 때 내 규칙이 들어가는 거라고 생각하면 되나 · 내가 수동으로 똑같이 방향 바꿀 수도 있어야 해"]
표마왕 규칙(services/pyo_rule.py)을 실전 신호에 적용하기 위한 계산.

하는 일: 다음 블록에 대해 '표마왕규칙 연습기와 같은 계산'(practice_engine2.picks + 지금 서버 설정 + 규칙)을 돌려
  ① 방향(정방향/역방향)  ② 퐁당 쉼 여부  ③ 조커 뒤 신호  를 돌려준다. 실제로 신호를 바꾸는 일은 prediction/service._fix_ox 가 한다.

방법: 최근 블록 기록(연습기가 쓰는 것과 같은 기록) 뒤에 '다음 블록' 임시 줄을 하나 붙여 계산한다.
  - 임시 줄의 결과(actual)는 모르는 값이라 아무 색이나 넣는다 — 방향·퐁당·조커 판단은 그 블록의 결과를 쓰지 않는다(테스트로 확인).
  - 손으로 역방향 버튼을 누른 블록(receiver.man_log)은 그 방향이 먼저다: 규칙은 그 자리를 '바꾼 자리'로 보고 pyo_man_hold 블록 뒤부터 다시 읽는다.
  - 매 블록 처음부터 다시 계산하므로 서버가 다시 켜져도 같은 답이 나온다(따로 기억해 두는 상태 없음).
오류가 나면 None 을 돌려주고, 부르는 쪽은 예전 화살표 방식 그대로 간다."""
import time

from services import practice_engine2 as E2

C = ('RED', 'BLACK')
_cache = {'key': None, 'val': None}


def _history(ox, nxt):
    """연습기의 블록 기록 + (아직 파일에 안 붙은) 바로 앞 블록. 돌려줌: 기록 목록 또는 None(앞 블록 결과를 아직 모름)."""
    from services import practice
    from services.prediction import pattern_log
    rows = practice.rows_snapshot()
    have = {int(r.get('gid') or 0) for r in rows[-6:]}
    with pattern_log._lock:
        cg, cs = pattern_log._cur.get('gid'), pattern_log._cur.get('snap')
        cs = dict(cs) if cs else None
    if cs and cg and int(cg) < int(nxt) and int(cg) not in have:
        g = int(cg)
        gids = ox.get('gids') or []; acts = ox.get('acts') or ''
        if gids and len(acts) == len(gids) and g in gids:
            a = acts[gids.index(g)]
            cs['actual'] = 'RED' if a == 'R' else 'BLACK' if a == 'B' else a
        elif g in set(ox.get('jokers') or ()):
            cs.pop('actual', None)          # 조커 블록: 결과 색 없음 → 다음 색 블록의 '앞선 조커'로 셈
        else:
            return None                     # 앞 블록 결과가 아직 안 들어옴 → 이번엔 판단 안 함(방향 그대로)
        rows = rows + [cs]
    return rows


def decide(ox, cur, nxt, man=None, man_hold=3, cfg=None):
    """다음 블록(nxt)에 대한 표마왕 규칙의 판단. 돌려줌(dict) 또는 None:
      recv 방향(True=역방향) · base 화살표(바탕) 방향 · by_rule 규칙이 바탕과 다르게 잡았나 · man 이 블록을 손으로 정했나
      rest 퐁당 쉼 이유(없으면 None) · jk 조커 뒤 신호 색(없으면 None) · jk_why · why 방향 설명(기록용)"""
    try:
        nxt = int(nxt or 0)
    except (TypeError, ValueError):
        return None
    if nxt <= 0 or (ox.get('daily_mode') or 'normal') != 'normal':
        return None
    md = ox.get('mood') or {}
    if md.get('combo_w') is None:
        return None
    rows = _history(ox, nxt)
    if not rows:
        return None
    man = dict(man or {})
    if cfg is None:
        from services import practice
        cfg = practice._server_cfg2() or {}
    back = None
    try:   # 교체한 새 분석기의 '다시 계산한 과거'(조합 % · 정방향 종합 O/X) — 꺾임 대기의 방향 읽기에 씀
        from services.prediction import pattern_log as _pl
        ds = int(ox.get('daily_since') or 0); pb = ox.get('pyo_back') or {}
        bm, bs = _pl._back_for(ds)
        if ds and bs == ds and int(pb.get('since') or 0) == ds and bm:
            back = {'since': ds, 'cw': {int(g): v[0] for g, v in bm.items() if v and v[0] is not None}, 'nm': dict(pb.get('nm') or {})}
    except Exception as e:
        print(f'[pyo_live] 새 분석기 과거 읽기 오류: {e}')
        back = None
    key = (nxt, md.get('combo_w'), md.get('combo_100r'), ox.get('daily_since'), len(rows), int(rows[-1].get('gid') or 0), rows[-1].get('actual'),
           tuple(sorted(man.items())), int(man_hold or 3), (back or {}).get('since'), len((back or {}).get('nm') or ()), repr(sorted((k, repr(v)) for k, v in cfg.items() if k != 'pyo')))
    if _cache['key'] == key:
        return _cache['val']
    prov = {'gid': nxt, 't': round(time.time(), 1), 'mode': 'normal', 'since': ox.get('daily_since'),
            'combo_w': md.get('combo_w'), 'combo_100r': md.get('combo_100r'),
            'normal': (cur or {}).get('daily_mix_normal'), 'recv': (cur or {}).get('daily_mix_recv'),
            'pick': None, 'why': '', 'chop': False, 'actual': 'RED', 'prov': True}
    for j in range(1, 7):
        k = f'daily{j}'
        if k in (cur or {}):
            prov[k] = cur.get(k); prov[f'raw{j}'] = cur.get(f'daily_raw{j}')
    PR = E2.prep([r for r in rows if int(r.get('gid') or 0) < nxt] + [prov])[-E2.WINDOW:]
    if len(PR) < 30 or not PR[-1].get('prov'):
        return None
    # [2027-01-02 14:24 사용자 "분명 정방향으로 바꿨는데 다시 역방향으로 자동 바뀌면서 연패에 들어갔어"] 14:15:34 에 누른 버튼이 조커 블록(…137)에 적혔다.
    #   계산은 색 블록만 보기 때문에(조커 블록은 줄이 없음) 그 버튼이 통째로 무시돼 규칙이 곧바로 역방향으로 되돌렸다.
    #   → 손으로 누른 블록이 계산 줄에 없으면(조커) 바로 다음 색 블록에 누른 것으로 옮긴다.
    if man:
        _pg = sorted(int(r.get('gid') or 0) for r in PR); _have = set(_pg); _mv = {}
        for g in sorted(int(x) for x in man):
            if g in _have:
                _mv[g] = man[g] if g in man else man[str(g)]
            else:
                nx = next((x for x in _pg if x > g), None)
                if nx is not None:
                    _mv[nx] = man[g] if g in man else man[str(g)]
        man = _mv
    aux = {}
    E2.picks(PR, dict(cfg, pyo=dict({'man': man, 'man_hold': int(man_hold or 3)}, **({'back': back} if back else {}))), aux=aux)
    py, det = aux.get('py'), aux.get('det')
    i = len(PR) - 1
    if py is None or not det or det[i] is None:
        return None
    recv = bool(det[i][0]); base = bool(aux['arrow'][i])
    rest, jk, jkw = py.peek(i, int(py.run_now or 0))
    evs = [(e, w) for (ii, _g, e, w) in py.trace if ii == i and ('방향' in e)]
    cw, c1 = md.get('combo_w'), md.get('combo_100r')
    pct = f"조합 {round(cw * 100)}%" + (f" (100판 {round(c1 * 100)}%)" if c1 is not None else '')
    if evs:
        why = evs[-1][1] if not evs[-1][0].startswith('손으로') else '손으로 바꿈'
    elif py.ov is None:
        why = f'화살표(바탕) {pct}'
    else:
        why = f'규칙 방향 유지 · {pct}'
    val = {'gid': nxt, 'recv': recv, 'base': base, 'by_rule': py.ov is not None, 'man': nxt in man,
           'rest': rest, 'jk': jk if jk in C else None, 'jk_why': (f'{jkw[0]} ({jkw[1]})' if jk in C else ''), 'why': why,
           'hold_left': max(0, int(py.hold_left_now or 0)), 'run': int(py.run_now or 0),
           'tw_n': (i - int(py.tw_i0) + 1) if (py.tw_on and i in py.tw_at) else 0}
    _cache['key'], _cache['val'] = key, val
    return val


_tw = {'gid': 0}


def turn_swap(nxt, tw_n, since, limit=40):
    """[2027-01-02 10:53 사용자 "대기가 너무 길 땐 분석기를 바꾸면 되지 않나 · (손으로 바꾸는 건) 정말 최악의 수야"]
    꺾임 대기가 limit 블록째 방향이 안 잡히면 분석기(정상)를 다시 고르게 요청한다. 교체는 다음 계산 때 이뤄지고, 새 분석기의 과거로 방향을 다시 읽는다.
    대기 중에만 부른다(채굴 중에는 분석기를 안 건드림). 교체(손으로 바꾼 것 포함) 뒤 limit 블록은 다시 안 바꾼다. 돌려줌: 요청했나."""
    try:
        nxt = int(nxt or 0); limit = max(10, int(limit or 40)); since = int(since or 0)
    except (TypeError, ValueError):
        return False
    if int(tw_n or 0) < limit or nxt - since < limit or nxt - int(_tw['gid'] or 0) < limit:
        return False
    from services.prediction import daily_combo
    _tw['gid'] = nxt
    why = f'꺾임 대기 {int(tw_n)}블록째 방향이 안 잡힘'
    daily_combo.request_repick('normal', reco={'kind': 'normal', 'recv': 'off', 'why': why})
    try:
        from services import bet_log
        bet_log.add_event(f'표마왕 규칙: {why} → 정상 분석기 자동 교체', 0)
    except Exception as e:
        print(f'[pyo_live] 교체 기록 오류: {e}')
    return True
