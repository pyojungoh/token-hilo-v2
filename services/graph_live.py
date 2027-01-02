"""[2027-01-02 18:50 사용자 "만들어"] 그래프 규칙(services/graph_rule.py)을 실전 신호에 적용하기 위한 계산.

다음 블록에 대해 ① 방향(정방향/역방향) ② 들어가나(안 들어가면 이유) 를 돌려준다. 실제로 신호를 바꾸는 일은 prediction/service._fix_ox 가 한다.
방법은 표마왕 규칙(pyo_live)과 같다: 연습기가 쓰는 블록 기록(색 블록만) 뒤에 '다음 블록' 임시 줄을 붙여, 기록을 처음부터 다시 훑는다
(서버가 다시 켜져도 같은 답 · 따로 기억해 두는 상태 없음). 다음 블록의 값은 지금 화면 값(mood)이다.
  - 채굴기를 바꾼 뒤에는 교체 전 블록을 '지금 채굴기였다면 보였을 값'으로 읽는다(그래프와 같은 기준).
  - 손으로 역방향 버튼을 누른 블록은 그 방향이 먼저다(조커 블록에 눌렀으면 바로 다음 색 블록에 누른 것으로).
  - 조커 바로 뒤 블록은 건너뛴다(사용자: 쉼은 조커 뒤·장줄 대기만 남김 — 장줄 대기는 service 쪽 그대로).
오류가 나면 None 을 돌려주고, 부르는 쪽은 그래프 규칙 없이 예전 방식(화살표·표마왕 규칙)으로 간다."""
from services import graph_rule as G
from services import practice_engine2 as E2

C = ('RED', 'BLACK')
_cache = {'key': None, 'val': None}
WINDOW = 400


def options(num):
    """서버 옵션(rules.num / rules.on 을 합친 읽기 함수) → 규칙 옵션. 분리·꼬임은 스위치가 꺼져 있으면 0."""
    return dict(enter=float(num('graph_enter_pct')), hold=int(num('graph_hold_n')), near=float(num('graph_near_pct')),
                near_enter=float(num('graph_near_enter_pct')), split=float(num('graph_split_pct')), tangle=float(num('graph_tangle_pct')), band=float(num('graph_band_pct')))


def decide(ox, cur, nxt, opt=None, man=None, man_hold=3, jk_skip=True):
    """다음 블록(nxt)에 대한 그래프 규칙의 판단. 돌려줌(dict) 또는 None:
      recv 방향(True=역방향) · bet 들어가나 · rest 안 들어가는 이유(들어가면 None) · why 설명 · kind · df · gp · man 이 블록을 손으로 정했나 · hold_left"""
    try:
        nxt = int(nxt or 0)
    except (TypeError, ValueError):
        return None
    if nxt <= 0 or (ox.get('daily_mode') or 'normal') != 'normal':
        return None
    md = ox.get('mood') or {}
    if md.get('combo_w') is None or md.get('combo_100r') is None:
        return None
    from services import pyo_live
    rows = pyo_live._history(ox, nxt)
    if not rows:
        return None
    back = None
    try:
        from services.prediction import pattern_log as _pl
        ds = int(ox.get('daily_since') or 0)
        bm, bs = _pl._back_for(ds)
        if ds and bs == ds and bm:
            back = bm
    except Exception as e:
        print(f'[graph_live] 새 채굴기 과거 읽기 오류: {e}')
    man = {int(k): bool(v) for k, v in (man or {}).items()}
    o = dict(opt or {}); o['man_hold'] = int(man_hold or 3)
    key = (nxt, md.get('combo_w'), md.get('combo_100r'), md.get('ana_w'), ox.get('daily_since'), len(rows), int(rows[-1].get('gid') or 0), rows[-1].get('actual'),
           tuple(sorted(man.items())), tuple(sorted(o.items())), bool(jk_skip), len(back or ()))
    if _cache['key'] == key:
        return _cache['val']
    prov = {'gid': nxt, 'mode': 'normal', 'since': ox.get('daily_since'), 'combo_w': md.get('combo_w'), 'combo_100r': md.get('combo_100r'),
            'ana_w': md.get('ana_w'), 'pick': None, 'actual': 'RED', 'prov': True}
    PR = E2.prep([r for r in rows if int(r.get('gid') or 0) < nxt] + [prov])[-WINDOW:]
    if len(PR) < 30 or not PR[-1].get('prov'):
        return None
    if man:   # 조커 블록에 누른 버튼은 바로 다음 색 블록으로 옮긴다(pyo_live 와 같음)
        pg = sorted(int(r.get('gid') or 0) for r in PR); have = set(pg); mv = {}
        for g in sorted(man):
            if g in have:
                mv[g] = man[g]
            else:
                nx = next((x for x in pg if x > g), None)
                if nx is not None:
                    mv[nx] = man[g]
        man = mv
    st, out = G.replay(PR, o, man, back)
    d = out[-1]
    if not d or d.get('recv') is None:
        return None
    rest = None if d['bet'] else d['why']
    kind = d.get('kind') or ''
    if jk_skip and int(PR[-1].get('jk') or 0) > 0 and d['bet'] and kind != 'man':
        rest = '조커 뒤 한 블록 건너뜀'; kind = 'jk'
    val = {'gid': nxt, 'recv': bool(d['recv']), 'bet': rest is None, 'rest': rest, 'why': d['why'], 'kind': kind, 'df': d.get('df'), 'gp': d.get('gp'),
           'man': nxt in man, 'hold_left': max(0, int(st.man_left or 0))}
    _cache['key'], _cache['val'] = key, val
    return val
