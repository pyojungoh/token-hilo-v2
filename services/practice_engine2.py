"""[사용자 요청 2026-12-31 "연습기를 만들어서 왜 활용을 안 해?"] 연습 데스크 계산기 2 — 재현 계산기(replay_lab2)의 방향·신호 계산을 그대로 옮긴 것.

옛 계산기(practice_engine)는 12-31 에 찾은 재현 오류 7가지(구간 모드 중 화살표·교체 직후 방향·엇박자 쉼 셈·교차 구간 쉼 등)가 안 고쳐져 있고
교차 구간 쉼(c_pong_zone)을 아예 몰라서, 데스크 숫자가 재현 표와 달랐다. 여기 sides()/picks() 는 replay_lab2.py 와 한 글자도 다르지 않게 유지한다
(tests/test_practice_engine2.py 가 서버 기록으로 두 결과가 같은지 확인하진 못하므로, 고칠 땐 두 파일을 같이 고칠 것).

- base_cfg(rl, recv_on): 서버 옵션 → cfg (replay_lab2.current_settings 와 같음)
- pick_last(rows, cfg): 최근 WINDOW 블록으로 다시 돌려 이번 블록의 신호만 돌려준다 (조커 블록은 다음 색 블록의 jk 로 붙임)
- FIXED: 서버 설정을 따라가지 않는 '고정 설정' 묶음 — 그날 다운 0이었던 조합을 올려 앞으로 나오는 카드로 채점한다
"""
import datetime as _D

_KST = _D.timezone(_D.timedelta(hours=9))
import threading
WINDOW = 600


def base_cfg(rl, recv_on):
    rl = rl or {}
    fixed = None if (rl.get('r_arrow') or rl.get('r_flip')) else ('r' if recv_on else 'n')
    return dict(
        arrow=(float(rl.get('arrow_pct', 5)) / 100) if rl.get('r_arrow') else 0, color=None, side=fixed,
        K=int(rl.get('martin_rest_k', 4)) if rl.get('c_martin_rest') else 0, win=int(rl.get('martin_rest_win', 2)), cap=int(rl.get('martin_rest_n', 10)),
        line=int(rl.get('line_guard_k', 4)) if rl.get('c_line_guard') else 0,
        warm=int(rl.get('c_warmup_norm_n', 15)) if rl.get('c_warmup_norm') else 0, warml=int(rl.get('c_warmup_n', 3)) if rl.get('c_warmup') else 0,
        chop=1, pong=1 if rl.get('r_pong_rest', True) else 0,
        ll=int(rl.get('long_line_k', 6)) if rl.get('c_long_line') else 0, lla=int(rl.get('long_line_after', 2)), llv=True,
        asn=1 if rl.get('n_all_same') else 0, asr=0 if rl.get('r_bet_all_same', True) else 1,
        ww=int(rl.get('whip_n', 20)) if rl.get('c_whip_rest') else 0, wk=int(rl.get('whip_k', 2)),
        wc=int(rl.get('whip_cold_n', 20)) if rl.get('c_whip_cold') else 0, wck=int(rl.get('whip_cold_k', 7)),
        srw=int(rl.get('short_zone_n', 30)) if rl.get('c_short_zone') else 0, srl=int(rl.get('short_zone_k', 5)),
        srmode={0: 'rest', 1: 'best', 2: 'r', 3: 'auto', 4: 'bestr'}.get(int(rl.get('short_zone_mode', 1) or 0), 'best'),
        aw=int(rl.get('short_zone_auto_n', 20) or 20), am=int(rl.get('short_zone_auto_m', 2) or 0),
        bls=int(rl.get('short_zone_lose', 0) or 0) if rl.get('c_short_zone') else 0,
        zw=int(rl.get('pong_zone_n', 12) or 0) if rl.get('c_pong_zone') else 0, zr=int(rl.get('pong_zone_rest', 15) or 0),
        fwa=int(rl.get('arrow_hold_n', 3) or 3) if rl.get('r_arrow_hold') else 0,   # [2027-01-01] 화살표 전환 미루기(낸 신호가 N연승 중이면 전환을 미룸)
        pyo_base=dict({'pong_in_run': bool(rl.get('pyo_pong_run', True))}, **({'tw_run': 2} if rl.get('pyo_turn_rest') else {}), **({'jk_skip': True} if rl.get('pyo_jk_skip') else {})),   # [2027-01-02] 표마왕 규칙에 넘기는 서버 옵션(규칙을 쓰는 실전 계산·연습기에만 쓰임)
        # [2027-01-02 18:50] 그래프 규칙에 넘기는 서버 숫자(분리·꼬임은 스위치가 꺼져 있으면 0) — 방식(연습기)이 준 값이 먼저
        gr_base=dict(enter=float(rl.get('graph_enter_pct', 2) or 2), hold=int(rl.get('graph_hold_n', 2) or 2), near=float(rl.get('graph_near_pct', 3) or 3),
                     near_enter=float(rl.get('graph_near_enter_pct', 5) or 5),
                     split=float(rl.get('graph_split_pct', 3) or 3) if rl.get('graph_split', True) else 0,
                     tangle=float(rl.get('graph_tangle_pct', 3) or 3) if rl.get('graph_tangle', True) else 0,
                     band=float(rl.get('graph_band_pct', 5) or 5) if rl.get('graph_band', True) else 0),
        tr=[w for on, w in ((rl.get('c_time_rest_am'), (480, 540)), (rl.get('c_time_rest_noon'), (720, 750)), (rl.get('c_time_rest_eve'), (1080, 1140)), (rl.get('c_time_rest_night'), (1410, 1440))) if on])


# [2026-12-31 18:31] 그날 서버에 적용한 설정 전체 — 고정 데스크의 바탕. 서버 옵션이 바뀌어도 이 값은 안 바뀐다.
_BASE_1231 = dict(arrow=0.13, color=None, side=None, K=3, win=2, cap=6, line=3, warm=10, warml=0, chop=1, pong=0, ll=7, lla=2, llv=True,
                  asn=0, asr=1, ww=30, wk=2, wc=20, wck=7, srw=30, srl=5, srmode='r', aw=20, am=2, bls=1, zw=8, zr=10,
                  tr=[(480, 540), (720, 750), (1080, 1140), (1410, 1440)])

# 고정 설정 묶음: 키 → (이름, 설명, 바탕에서 바꾼 값). claude/다운0-조합-기록.md 의 12-31 다운 0 조합들.
FIXED = {
    'fx_a13': ('고정 화살표13·3/2/6·줄3', '12-31 18:31 적용한 설정 그대로 (재현: 오늘 +75.9C · 사흘 다운 0)', {}),
    'fx_a10': ('고정 화살표10·3/2/6·줄3', '화살표만 10% (재현: 오늘 +93.3C·최장 5 · 사흘 다운 0 · 이웃 9·11%는 어제 다운 1)', {'arrow': 0.10}),
    'fx_a12': ('고정 화살표12·3/2/6·줄3', '화살표만 12% (재현: 사흘 다운 0)', {'arrow': 0.12}),
    'fx_a14': ('고정 화살표14·3/2/6·줄3', '화살표만 14% (재현: 사흘 다운 0)', {'arrow': 0.14}),
    'fx_a10_l4': ('고정 화살표10·3/2/6·줄4', '화살표 10% + 줄 역배팅 4장 (재현: 사흘 +299.4C 다운 0 · 이웃 약함)', {'arrow': 0.10, 'line': 4}),
    'fx_a12_k2': ('고정 화살표12·2/2/8·줄4', '화살표 12% + 대기 2연패/2승/8판 + 줄 4장 (재현: 사흘 +266.3C 다운 0)', {'arrow': 0.12, 'K': 2, 'cap': 8, 'line': 4}),
    'fx_a13_auto': ('고정 화살표13·구간자동', '적용 설정에서 짧은 줄 구간만 자동 + 1등 2연패 대기 (재현: 사흘 +276.6C 다운 0)', {'srmode': 'auto', 'bls': 2}),
    'fx_a13_rest': ('고정 화살표13·구간쉼', '적용 설정에서 짧은 줄 구간만 쉼 (재현: 사흘 +211.5C 다운 0 · 건수 적음)', {'srmode': 'rest'}),
}


def fixed_cfg(key):
    f = FIXED.get(key)
    return dict(_BASE_1231, **f[2]) if f else None


def describe(cfg):
    if not cfg:
        return ''
    p = []
    if cfg.get('side') in ('n', 'r'):
        p.append('정방향 고정' if cfg['side'] == 'n' else '역방향 고정')
    else:
        p.append(f"화살표 {int(round((cfg.get('arrow') or 0) * 100))}%" if cfg.get('arrow') else '화살표 없음')
    p.append(f"대기 {cfg['K']}연패/{cfg.get('win')}승/{cfg.get('cap')}판" if cfg.get('K') else '대기 끔')
    p.append(f"줄 {cfg['line']}장" if cfg.get('line') else '줄 역배팅 끔')
    p.append(f"장줄 {cfg['ll']}" if cfg.get('ll') else '장줄 끔')
    p.append(f"교차 {cfg['zw']}/{cfg.get('zr')}" if cfg.get('zw') else '교차 쉼 끔')
    if cfg.get('srw'):
        p.append('구간 ' + {'rest': '쉼', 'best': '1등', 'r': '역방향', 'n': '정방향', 'auto': '자동', 'bestr': '1등·없으면 역방향'}.get(cfg.get('srmode'), str(cfg.get('srmode')))
                 + (f"(1등 {cfg['bls']}연패 대기)" if cfg.get('srmode') in ('best', 'auto', 'bestr') and cfg.get('bls') else ''))
    else:
        p.append('구간 끔')
    p.append(f"엇박자 {cfg['ww']}/{cfg.get('wk')}" if cfg.get('ww') else '엇박자 끔')
    return ' · '.join(p)


def prep(rows):
    """블록 기록 → 색 블록만 + 앞선 조커 수(jk). replay_lab2.load 와 같음. 원본은 안 건드린다."""
    out = []; jk = 0
    for r in rows:
        if r.get('actual') in ('RED', 'BLACK'):
            q = dict(r); q['jk'] = jk; out.append(q); jk = 0
        else:
            jk += 1
    return out


def pick_last(rows, cfg):
    """최근 기록(마지막이 이번 블록, actual 포함)으로 이번 블록의 신호를 돌려준다. 이번 블록이 색 블록이 아니면 None."""
    _DET['last'] = None
    if not rows or rows[-1].get('actual') not in ('RED', 'BLACK'):
        return None
    PR = prep(rows)[-WINDOW:]
    if not PR or PR[-1].get('gid') != rows[-1].get('gid'):
        return None
    return picks(PR, cfg)[-1]


from services import pyo_rule as _pyo   # noqa: E402
from services import graph_rule as _graph   # noqa: E402
_PYO = {'last': None}   # 마지막 계산의 표마왕 규칙 상태(발동 기록 trace 를 꺼내 보려고)
# [2027-01-01 사용자 "rb-17·18 OX 판도 쉴 때 흐리게, 들어갔을 때 진하게, 역이면 보라 테두리, 정이면 노란 테두리"]
#   마지막 계산의 블록별 (역방향이었나, 쉬지 않았다면 냈을 신호, 쉰 이유). 신호 계산(picks 결과)은 건드리지 않고 옆에 적기만 한다.
_DET = {'last': None}


def det_last():
    """방금 pick_last 로 계산한 이번 블록의 (역방향 여부, 쉬지 않았다면 냈을 신호, 쉰 이유). 계산이 없었으면 None."""
    d = _DET.get('last')
    return d[-1] if d else None


def _trk(p, st, why):
    """쉼 추적(신호는 안 바꿈): 신호가 살아 있으면 그것을 '가상 신호'로 기억하고, 방금 사라졌으면 그 이유를 처음 한 번만 적는다."""
    if p:
        st[0] = p
    elif st[0] and not st[1]:
        st[1] = why
_BLS = {'n': 0}
def _rig_losing(PR, i, kx, n):
    c = 0
    for q in reversed(PR[max(0, i - 60):i]):
        pk = q.get(kx)
        if pk not in ('RED', 'BLACK') or q.get('actual') not in ('RED', 'BLACK'): continue
        if pk == q.get('actual'): return False
        c += 1
        if c >= n: return True
    return False

def best_rig_pick(PR, i, n=20):
    """최근 n블록 성적 1등 채굴기의 이번 픽 (동점·픽 없음이면 None)."""
    best, bh, tie = None, -1, False
    for kx in ('daily1', 'daily2', 'daily3', 'daily4', 'daily5'):
        h = sum(1 for q in PR[max(0, i - n):i] if q.get(kx) in ('RED', 'BLACK') and q.get(kx) == q.get('actual'))
        if h > bh: best, bh, tie = kx, h, False
        elif h == bh: tie = True
    if not best or tie: return None
    if _BLS['n'] and _rig_losing(PR, i, best, _BLS['n']): return None
    pk = PR[i].get(best)
    return pk if pk in ('RED', 'BLACK') else None


def short_zone(acts, i, srw, srl):
    """최근 srw블록 안에 srl장 이상 줄이 없으면(짧은 줄만) True."""
    t = [a for a in acts[max(0, i - srw):i] if a in ('RED', 'BLACK')]
    c = mx = 0; pv = None
    for a in t:
        c = c + 1 if a == pv else 1; pv = a; mx = max(mx, c)
    return len(t) >= srw * 0.8 and mx < srl


_ARROW = []


def sides(PR, cfg):
    _BLS['n'] = int(cfg.get('bls') or 0)
    """블록마다 역방향(True)/정방향(False). 실패형·교차형 채굴기는 항상 역방향."""
    th, color, side = cfg['arrow'], cfg['color'], cfg['side']
    on, since, out = False, None, []
    _ARROW.clear()   # [2026-12-31] 구간 모드로 덮어쓰기 전 화살표 상태(엇박자 쉼은 서버에서 이걸로 셈)
    last_sw = [-10 ** 9]
    acts_all = [r.get('actual') for r in PR]
    srmode = cfg.get('srmode') or 'rest'
    for n, r in enumerate(PR):
        if r.get('mode') != 'normal':
            out.append(True); _ARROW.append(True); since = r.get('since'); continue
        zone = bool(cfg.get('srw')) and srmode in ('n', 'r', 'arrow') and short_zone(acts_all, n, cfg['srw'], cfg.get('srl', 5))
        # [2026-12-31 14:10 발견 · 사망 원인] 짧은 줄 구간(구간 모드 정/역방향) 동안에도 서버는 화살표를 계속 굴린다.
        #   재현은 구간 동안 화살표를 멈춰서(continue) 구간이 끝나면 구간 전 방향으로 돌아갔음 → 13:44 서버 역방향(13:31 화살표 ON) vs 재현 정방향.
        #   → 구간이어도 화살표 상태는 계속 갱신하고, 출력만 구간 모드로 덮어쓴다.
        zone_force = (srmode == 'r') if (zone and srmode in ('n', 'r')) else None
        if side in ('n', 'r'):
            out.append(side == 'r'); _ARROW.append(side == 'r'); continue
        # [사용자 제안 2026-12-28] 성적 기반: 최근 sn블록에서 정방향·역방향이 실제로 맞춘 수를 비교해 앞서는 쪽으로.
        #   side=score → 이것만으로 방향 결정 · side=mix → 화살표가 정한 뒤, 성적 차이가 sm 이상이면 성적 쪽이 우선
        if side in ('score', 'mix'):
            sn, sm = cfg.get('sn') or 30, cfg.get('sm') or 3
            hn = hr = 0
            for q in PR[max(0, n - sn):n]:
                a, nm, rc = q.get('actual'), q.get('normal'), q.get('recv')
                if a not in ('RED', 'BLACK'): continue
                if nm in ('RED', 'BLACK'): hn += (nm == a)
                if rc in ('RED', 'BLACK'): hr += (rc == a)
            diff = hr - hn
            if side == 'score':
                if diff >= sm: on = True
                elif diff <= -sm: on = False
                out.append(on); _ARROW.append(on); continue
            score_vote = True if diff >= sm else (False if diff <= -sm else None)
        else:
            score_vote = None
        cw, c1 = r.get('combo_w'), r.get('combo_100r')
        d = None if cw is None or c1 is None else cw - c1
        if r.get('since') != since:
            since = r.get('since')
            # [2026-12-31 13:50 발견] 채굴기 교체 때 서버는 교체 추천 이유로 역방향 ON/OFF 를 정하는데(예: 13:04 "최근 연패는 리시버 쪽이 짧음"→ON),
            # 재현은 조합% 차이로만 정해서 그 뒤 방향이 통째로 어긋났음(13:44~47 서버 역방향 7연패 vs 재현 정방향). → 교체 직후 서버가 실제로 간 방향을 기록에서 읽어 시작점으로 씀
            srv_on = None
            for q in PR[n:n + 40]:
                if q.get('since') != since: break
                pk, nm, rc = q.get('pick'), q.get('normal'), q.get('recv')
                _cw, _c1 = q.get('combo_w'), q.get('combo_100r')
                if th and _cw is not None and _c1 is not None and abs(_cw - _c1) >= th:
                    break      # [2027-01-01 11:35] 화살표가 바뀔 수 있는 지점을 지나면 그 뒤 픽은 교체 직후 방향이 아니다
                if '짧은 줄 구간' in (q.get('why') or ''):
                    continue   # [2027-01-01 11:30] 구간 픽(1등 채굴기·역방향 대체)은 화살표 방향이 아니다
                if pk in ('RED', 'BLACK') and nm in ('RED', 'BLACK') and rc in ('RED', 'BLACK') and nm != rc:
                    srv_on = (pk == rc); break
            if srv_on is not None:
                on = srv_on
            elif th and d is not None:
                on = d <= -th
        if th and d is not None:
            hold = cfg.get('hold') or 0
            k = th * (cfg.get('bx', 1) if (cfg.get('bw') and n - last_sw[0] < cfg['bw']) else 1)
            if zone and srmode == 'arrow':
                k = th * cfg.get('srx', 0.5)   # 짧은 줄 구간: 화살표를 더 빨리(기준 × srx) 움직임
            # [2027-01-01 사용자 "꺾이 연승하고 있는데 바꾸라는 신호가 오면, 패를 한 뒤에 바꾸는 게 낫지 않아?"] 서버 r_arrow_hold 와 같음(replay_lab2 fwa):
            #   서버가 실제로 낸 신호가 최근 fwa 번 연달아 맞았으면 전환을 미루고, 한 번 지면 그때 바꾼다.
            _hold = False
            if cfg.get('fwa') and ((not on and d <= -k) or (on and d >= k)):
                need = int(cfg['fwa']); w = 0
                for q in reversed(PR[max(0, n - 60):n]):
                    pk = q.get('pick')
                    if pk not in ('RED', 'BLACK') or q.get('actual') not in ('RED', 'BLACK'):
                        continue
                    if pk == q.get('actual'):
                        w += 1
                        if w >= need: break
                    else:
                        break
                _hold = w >= need
            if n - last_sw[0] >= hold and not _hold:
                if not on and d <= -k:
                    on = True; last_sw[0] = n
                elif on and d >= k:
                    on = False; last_sw[0] = n
        if color and cw is not None:
            lo, hi = color
            if cw <= lo:
                on = True
            elif cw >= hi:
                on = False
        _ARROW.append(on if score_vote is None else score_vote)
        out.append(zone_force if zone_force is not None else (on if score_vote is None else score_vote))
    return out


_PLOCK = threading.RLock()   # sides() 가 모듈 전역(_ARROW)을 쓰므로 계산은 한 번에 하나씩 (연습기 계산과 실전 적용 계산이 겹치지 않게)


def picks(PR, cfg, use_martin=True, aux=None):
    """블록마다 신호(없으면 None). aux(dict)를 주면 규칙 상태·블록별 상세·화살표 방향을 거기에 담고, 모듈의 '마지막 계산' 칸(_PYO·_DET)은 건드리지 않는다
    (실전 적용 계산이 연습기의 방금 계산 결과를 덮어쓰지 않게)."""
    with _PLOCK:
        return _picks(PR, cfg, use_martin, aux)


def _picks(PR, cfg, use_martin=True, aux=None):
    acts = [r['actual'] for r in PR]
    S = sides(PR, cfg)
    whip = [False] * len(PR)
    if cfg.get('ww'):
        A = list(_ARROW) if len(_ARROW) == len(S) else S   # 서버 엇박자 쉼은 구간 모드가 아니라 화살표 방향이 바뀐 횟수를 센다
        G = [int(r.get('gid') or 0) for r in PR]
        fl = [G[j] for j in range(1, len(A)) if A[j] != A[j - 1]]   # 방향이 바뀐 블록 번호
        for j in range(len(PR)):   # [2026-12-31 14:20] 서버 whip_rest.flips 는 블록 번호(gid) 창으로 센다(조커 블록 포함)
            whip[j] = sum(1 for f in fl if G[j] - cfg['ww'] < f <= G[j]) >= cfg.get('wk', 2)
    out = []; since = None; age = 0; run = 0; armed = True; rest = False; restn = 0; wins = 0; sp = None; sp_ll = False
    zrest = [0]; lastb = [-9, None]; zh = []
    # 엇박자 강화 쉼: 블록마다 '가상 신호'(화살표가 고른 쪽) 성공 여부 (정·역 신호 둘 다 있고 결과가 색인 블록만)
    vh = []
    cold = [False] * len(PR)
    AR = list(_ARROW) if len(_ARROW) == len(S) else S   # [2026-12-31 14:20] 서버 whip_cold 는 구간 모드가 아니라 화살표(recv_on) 쪽 가상 신호를 센다
    if cfg.get('wc'):
        for j, (r, recv) in enumerate(zip(PR, S if cfg.get('wcs') else AR)):   # wcs=1 실험: 강화 쉼을 실제로 거는 쪽(구간 모드 반영)으로 셈
            h = vh[-cfg['wc']:]
            cold[j] = len(h) >= cfg['wc'] and sum(h) <= cfg.get('wck', 7)
            n_, v_, a_ = r.get('normal'), r.get('recv'), r.get('actual')
            if a_ in ('RED', 'BLACK') and n_ in ('RED', 'BLACK') and v_ in ('RED', 'BLACK'):
                vh.append((v_ if recv else n_) == a_)
    trw = cfg.get('tr') or []
    py = None
    if cfg.get('pyo') is not None:
        _po = {'arrow_th': cfg.get('arrow') or 0.15}      # 화살표 기준 % 를 규칙에도 알려 줌
        _po.update(cfg.get('pyo_base') or {})             # 서버 옵션에서 온 바탕 값
        _po.update(cfg['pyo'])                            # 방식(연습기)·실전 계산이 직접 준 값이 먼저
        py = _pyo.State(PR, _po)   # 화살표 기준 % 를 규칙에도 알려 줌(빠른 길의 '화살표 표시' 조건용)
    # [2027-01-02 18:50 사용자 "그래프 버튼을 메인에 만들고 지금 내 규칙을 넣어서 … 만들어"] gr(그래프 규칙 · 기본 없음): 방향과 들어갈 자리를 조합·회색 선·전체 선으로 정한다(services/graph_rule.py).
    gst = None
    if cfg.get('gr') is not None:
        _go = dict(cfg.get('gr_base') or {}); _go.update(cfg['gr'])
        gst = _graph.State(_go)
    det = [None] * len(PR)
    if aux is None:
        _PYO['last'] = py; _DET['last'] = det
    else:
        aux['py'] = py; aux['det'] = det; aux['arrow'] = list(AR)
    for i, (r, recv) in enumerate(zip(PR, S)):
        if r.get('since') != since:
            since = r.get('since'); age = 0
        else:
            age += 1
        mode = r.get('mode')
        _pov = False
        if py is not None and mode == 'normal':
            py.run_now = run
            recv, _pov = py.side(i, recv, age, run)     # [2027-01-01 표마왕 규칙] 화살표는 바탕, 규칙이 맞으면 규칙 쪽 방향으로
        # [2027-01-02 14:44~14:52 사용자 "그래프 회색선 아래에 조합이 놀고 있으면 역방향, 거길 뚫고 올라가면 정방향 … 전체와 조합이 2프로 차이 위아래로 날 땐 아예 안 건드리면"]
        #   gl(회색 선 방식 · 기본 없음): 방향을 조합 %(밝은 선)와 100블록 평균(회색 선)의 위아래로만 정한다 — 위면 정방향, 아래면 역방향,
        #   두 선이 gl %p 안으로 붙어 있으면 그 블록은 걸지 않는다. 화살표 기준 %·표마왕 규칙의 방향 전환은 쓰지 않는다.
        _gl = cfg.get('gl'); _gl_rest = False
        if _gl is not None and mode == 'normal' and r.get('combo_w') is not None and r.get('combo_100r') is not None:
            # [2027-01-02 16:44 사용자 "rb20 21 OX 결과값이 이상해"] ① 차이는 소수 첫째 자리로 맞춘 뒤 비교 — 딱 3.0%p 인데 셈 오차(3.0000000000000027)로 '넘었다'가 되어 걸던 것
            #   ② 붙어서 쉬는 블록도 방향은 선의 위아래대로 — 전엔 쉰 칸이 늘 정방향(노란 테두리)·정방향 신호로 찍혀, 역방향이 이어지는 중간에 엉뚱한 칸이 끼었다(딱 0 이면 바탕 방향 그대로)
            _df = round((r['combo_w'] - r['combo_100r']) * 100, 1)
            if _df:
                recv = _df < 0
            if abs(_df) <= float(_gl):
                _gl_rest = True
        _gr_rest = ''
        if gst is not None and mode == 'normal':
            _gd = gst.step(r.get('gid'), r.get('combo_w'), r.get('combo_100r'), r.get('ana_w'))
            if _gd['recv'] is not None:
                recv = _gd['recv']
            if not _gd['bet']:
                _gr_rest = {'zero': '그래프 규칙: 차이 0% — 안 검', 'wait': '그래프 규칙: 회색 선을 넘고 확인 중', 'tangle': '그래프 규칙: 세 선이 꼬임 — 안 검', 'band': '그래프 규칙: 세 선이 50 근처에 모임 — 안 검'}.get(_gd.get('kind'), '그래프 규칙: 값이 아직 없음')
            elif int(r.get('jk') or 0) > 0:
                _gr_rest = '조커 뒤 한 블록 건너뜀'
        p = r.get('recv') if recv else r.get('normal')
        p = p if p in ('RED', 'BLACK') else None
        st = [p, '']   # [가상 신호, 쉰 이유] — OX 판에 쉰 블록을 흐리게 그리려고 적어 둠
        if _gr_rest:
            p = None
            _trk(p, st, _gr_rest)
        if _gl_rest:
            p = None
            _trk(p, st, f'조합이 회색 선에 붙음(±{_gl:g}%p) — 방향이 안 보여 안 검')
        # [2026-12-31 14:20] 구간 모드(정/역방향)로 방향을 덮어쓴 블록: 서버는 화살표 쪽 종합 픽이 비어 있으면(동점·2:1 등) 구간 픽으로 되살리지 않고 쉼
        if p and mode == 'normal' and len(AR) == len(S) and AR[i] != recv and _gl is None and gst is None:
            ap = r.get('recv') if AR[i] else r.get('normal')
            if ap not in ('RED', 'BLACK'):
                p = None
        _trk(p, st, '화살표 쪽 신호 없음')
        # [사용자 제안 2026-12-28] 1등 채굴기 따라가기 확장 실험: bst=always 항상 / bst=tie 종합이 비었을 때(동점·2:1) / bst=whip 엇박자·강화 쉼 대신
        bst = cfg.get('bst')
        if bst == 'always' and mode == 'normal':
            p = best_rig_pick(PR, i)
        elif bst == 'tie' and p is None and mode == 'normal' and r.get('normal') is None:
            p = best_rig_pick(PR, i)
        # [사용자 제안 2026-12-28] 짧은 줄 연속 구간 쉼: 최근 srw블록 안에 srl장 이상 줄이 하나도 없으면(짧은 줄만 붙어 나오면) 쉼
        # szall=1: 서버처럼 종합 픽이 비어 있어도(동점·2:1 등) 구간이면 구간 픽을 쓴다 (2026-12-29 검토에서 발견한 차이)
        # (표마왕 규칙이 방향을 덮어쓴 블록은 구간 신호(1등 채굴기·역방향 대체)로 바꾸지 않는다 — 규칙이 주)
        if not _pov and (p or cfg.get('szall')) and cfg.get('srw') and (cfg.get('srmode') or 'rest') in ('rest', 'best', 'best2', 'auto', 'regime', 'bestr') and mode == 'normal' and short_zone(acts, i, cfg['srw'], cfg.get('srl', 5)):
            if (cfg.get('srmode') or 'rest') == 'rest':
                p = None
            else:
                # 해당 구간에선 최근 20블록 성적이 제일 좋은 채굴기 하나만 따라감 (동점이면 쉼)
                best, bh = None, -1; tie = False
                # [2027-01-01 20:49 사용자 "1등 채굴기의 기준은 최근 15판 승률 중에서도 최근에 더 가중치를 둔 것"] 실험 키:
                #   bw = 몇 블록 성적으로 1등을 정하나(기본 20 = 서버와 같음) · brn = 그중 가장 최근 몇 블록을 두 번 세나(기본 0 = 안 함)
                bw_ = int(cfg.get('bw') or 20); brn_ = int(cfg.get('brn') or 0)
                seg_ = PR[max(0, i - bw_):i]; cut_ = len(seg_) - brn_
                for kx in ('daily1', 'daily2', 'daily3', 'daily4', 'daily5'):
                    h = sum((2 if (brn_ and j >= cut_) else 1) for j, q in enumerate(seg_) if q.get(kx) in ('RED', 'BLACK') and q.get(kx) == q.get('actual'))
                    if h > bh: best, bh, tie = kx, h, False
                    elif h == bh: tie = True
                bp = (r.get(best) if (best and not tie) else None)
                bp = bp if bp in ('RED', 'BLACK') else None
                if bp and cfg.get('bls') and _rig_losing(PR, i, best, int(cfg['bls'])): bp = None   # 1등이 연패 중이면 안 따라감
                # [2026-12-29 사용자] srmode=auto: 구간 블록마다 역방향·1등 가상 성적을 쌓아 최근 aw블록 중 더 맞춘 쪽을 따라감 (차이 am 미만이면 1등=안전)
                # [2026-12-29] srmode=regime: 장세로 미리 고름 — 최근 rw블록에 rl장+ 줄이 rk번 이상 섞였으면 1등(안전), 아니면 역방향
                if (cfg.get('srmode') or 'rest') == 'regime':
                    rw, rk, rl_ = int(cfg.get('rw') or 120), int(cfg.get('rk') or 2), int(cfg.get('rl') or 5)
                    t_ = acts[max(0, i - rw):i]; c_ = 0; pv_ = None; runs_ = 0
                    for a_ in t_:
                        c_ = c_ + 1 if a_ == pv_ else 1; pv_ = a_
                        if c_ == rl_: runs_ += 1
                    rp = r.get('recv') if r.get('recv') in ('RED', 'BLACK') else None
                    p = bp if runs_ >= rk else rp
                elif (cfg.get('srmode') or 'rest') == 'auto':
                    rp = r.get('recv') if r.get('recv') in ('RED', 'BLACK') else None
                    aw, am = int(cfg.get('aw') or 20), int(cfg.get('am') or 2)
                    hr_ = sum(1 for (x, y) in zh[-aw:] if x); hb_ = sum(1 for (x, y) in zh[-aw:] if y)
                    use_r = (hr_ - hb_) >= am
                    zh.append((rp == r['actual'] if rp else False, bp == r['actual'] if bp else False))
                    p = rp if use_r else bp
                # best2: 1등이 동점이거나 픽이 없으면 종합 픽 그대로 (쉬지 않음)
                if (cfg.get('srmode') or 'rest') == 'bestr':
                    # [2027-01-01 사용자] 서버 모드 4: 1등이 비면(동점·픽 없음·연패 중) 역방향 픽으로
                    rp = r.get('recv') if r.get('recv') in ('RED', 'BLACK') else None
                    p = bp if bp else rp
                elif (cfg.get('srmode') or 'rest') != 'auto':
                    p = bp if (bp or (cfg.get('srmode') or 'rest') != 'best2') else p
        _trk(p, st, '짧은 줄 구간 쉼' if (cfg.get('srmode') or 'rest') == 'rest' else '짧은 줄 구간: 따라갈 신호 없음')
        last = acts[max(0, i - 4):i]
        if py is not None and mode == 'normal':
            p = py.after(i, p, run)                     # 퐁당 쉼 · 조커 뒤 신호
            _trk(p, st, ('꺾임 대기 — 방향 잡힐 때까지 쉼 (표마왕 규칙)' if str(py.rest_why or '').startswith('꺾임') else '조커 뒤 한 블록 건너뜀 (표마왕 규칙)' if str(py.rest_why or '').startswith('조커 뒤') else '퐁당 3회+ 진행 중 쉼 (표마왕 규칙)'))
        if p and cfg['pong'] and recv and mode != 'pong' and len(last) >= 4 and all(last[j] != last[j + 1] for j in range(3)):
            p = None
        if p and mode == 'pong' and not (len(last) >= 3 and last[-1] != last[-2] and last[-2] != last[-3]):
            p = None
        _trk(p, st, '퐁당 쉼')
        if p and cfg['line']:
            n = 0
            while n < i and acts[i - 1 - n] == acts[i - 1]:
                n += 1
            if n >= cfg['line'] and p != acts[i - 1]:
                p = None
        _trk(p, st, '줄 꺾는 신호 쉼')
        if p and cfg['chop'] and r.get('chop'):
            p = None
        _trk(p, st, '구간대기')
        if p and whip[i]:
            p = best_rig_pick(PR, i) if bst == 'whip' else None
        _trk(p, st, '엇박자 쉼')
        if p and cold[i]:
            p = best_rig_pick(PR, i) if bst == 'whip' else None
        _trk(p, st, '강화 쉼')
        if p and trw:
            mn = _D.datetime.fromtimestamp(r['t'], _KST); mn = mn.hour * 60 + mn.minute
            if any(a <= mn < b for a, b in trw):
                p = None
        _trk(p, st, '시간 쉼')
        if p and (cfg.get('asr') if recv else cfg.get('asn')):   # 채굴기 5개가 전부 같은 색이면 대기
            v5 = [r.get(f'raw{q}') for q in range(1, 6)]
            if all(x in ('RED', 'BLACK') for x in v5) and len(set(v5)) == 1:
                p = None
        _trk(p, st, '채굴기 5개가 같은 색')
        zw = cfg.get('zw') or 0
        if zw:
            # [2026-12-31 14:15] 서버(pong_zone.step)는 블록 번호(gid)로 쉼을 센다: until = gid + rest, 쉼 = until > gid.
            #   조커 블록도 gid 하나를 먹으니 조커가 끼면 재현(줄 번호 셈)이 한 블록 더 쉬었음 → 13:44:28 서버는 걸고 재현은 쉼. gid 로 맞춤.
            g = int(r.get('gid') or 0)
            if i >= zw and zrest[0] <= g:
                t = acts[i - zw:i]; c = 1; mx = 1
                for j in range(1, len(t)):
                    c = c + 1 if t[j] == t[j - 1] else 1; mx = max(mx, c)
                if mx <= 2:
                    zrest[0] = g + cfg.get('zr', 15)
            # [2027-01-02 01:20 사용자 "저 긴 교차 주의 때문에 계속 연패가 길어지네"] 실험 값 zrun(기본 0 = 예전대로 구간 내내 쉼):
            #   긴 교차 구간이어도 '지금 zrun 연속 실패 이상일 때만' 쉰다 — 구간 안 신호 자체는 잘 맞는 편(어제 55.8%)이라, 연속 실패가 길어지는 자리만 피하려는 것
            if p and zrest[0] > g and run >= int(cfg.get('zrun') or 0):
                p = None
        _trk(p, st, '긴 교차 쉼')
        # 장줄 대기 (서버 line_guard.long_line 과 같음): 같은 색 ll장+ 추세가 이어지는 동안 + 끝난 뒤 lla장
        pv = p
        inll = False
        llk = cfg.get('ll') or 0
        if llk:
            seq = [x for x in acts[max(0, i - 80):i] if x in ('RED', 'BLACK')]
            j = len(seq); d = 0
            while j > 0:
                c = seq[j - 1]; m = 0
                while j - m > 0 and seq[j - 1 - m] == c:
                    m += 1
                if m >= llk:
                    inll = d == 0 or d <= (cfg.get('lla') or 0)
                    break
                d += m; j -= m
                if d > (cfg.get('lla') or 0):
                    break
            if inll:
                p = None
        _trk(p, st, '장줄 쉼')
        if p and ((mode == 'normal' and age < cfg['warm']) or (mode == 'lose' and age < cfg['warml'])):
            p = None
        _trk(p, st, '교체 직후 쉼')
        if p and cfg.get('s1') and lastb[0] == i - 1 and lastb[1] is False:
            ok = True
            if cfg.get('sl'):
                t = acts[max(0, i - cfg.get('sw', 15)):i]; c = 1; mx = 1
                for j in range(1, len(t)):
                    c = c + 1 if t[j] == t[j - 1] else 1; mx = max(mx, c)
                ok = mx >= cfg['sl']
            if ok and cfg.get('sf') and p != acts[i - 1]:
                ok = False
            if ok:
                det[i] = (bool(recv), st[0], st[1] or '1패 뒤 쉼')
                out.append(None); continue
        if use_martin and rest:
            restn += 1 + int(r.get('jk') or 0)   # [2026-12-31 14:20] 서버 martin_rest 는 until = gid + n 이라 조커 블록도 1판으로 센다
            if sp is not None and sp == acts[i - 1] and not (cfg.get('llv') and sp_ll):
                wins += 1
            # [사용자 제안 2026-12-28] mv=best: 부스트 대기 중 가상 승을 종합 대신 1등 채굴기 픽으로 셈
            sp = best_rig_pick(PR, i) if cfg.get('mv') == 'best' else p
            sp_ll = inll
            if (cfg['win'] and wins >= cfg['win']) or restn > cfg['cap']:
                rest = False
            else:
                det[i] = (bool(recv), st[0], st[1] or f"{cfg['K']}연패 뒤 쉼 (부스트 대기)")
                out.append(None); continue
        if p:
            lastb[0] = i; lastb[1] = (p == r['actual'])
            if py is not None:
                py.bet(p == r['actual'])
            if p == r['actual']:
                run = 0; armed = True
            else:
                run += 1
                if use_martin and cfg['K'] and armed and run >= cfg['K']:
                    armed = False; rest = True; restn = 0; wins = 0; sp = None
        det[i] = (bool(recv), p or st[0], '' if p else st[1])
        out.append(p)
    return out
