"""[사용자 요청 2026-12-23] 예비 채굴기 (기록만 · 실제 신호에는 안 씀)

목적: "교체한 채굴기를 대기하는 동안 검증하고, 틀리면 다른 채굴기로 다시 바꿔서, 검증된 것만 채굴"하면
      지금보다 나은지 하루 뒤에 비교하기 위한 기록.
방법: EVERY 블록마다 '지금 새로 고르면 나올 채굴기 묶음'(정방향 채굴기, 최근 1000판 · 교체 버튼과 같은 고르기)을
      하나 만들어 LIFE 블록 동안 따라가며, 블록마다 그 묶음의 정방향 신호(n)·역방향 신호(r)를 남긴다.
      결과(실제 색)는 pattern_rounds 의 같은 회차로 나중에 맞춘다.
신호 계산: 지금 서버와 같은 규칙 — 각 채굴기 줄 타기(c_line_ride), n연패 중 채굴기 빼기(n_cold),
      종합 규칙(2:1·전부 같음 쉼), 역방향 = 5개 그냥 다수결의 반대(r_bet21·r_bet_all_same).
      다르게 하는 것: 사망(자기 최고 연패 넘김) 빼기·2장 줄 구간 빼기는 안 함(짧은 기간이라 영향 적음).
파일: DATA_DIR/prerun.jsonl — {'k':'c', 후보 정보} / {'k':'s', 'gid', 'c': {후보id: 'RB' 형태 두 글자}}
"""
import json
import os
import threading
import time

try:
    from config import DATA_DIR
    FILE = os.path.join(DATA_DIR, 'prerun.jsonl')
except Exception:   # 단독 실행·테스트
    FILE = None

EVERY = 8        # 블록마다 새 후보 (교체 직후 대기 8블록과 같게)
LIFE = 60        # 후보 하나를 따라가는 블록 수
TAIL = 300       # 줄 타기·연패 계산에 쓰는 최근 블록 수
KEEP = 20000     # 메모리에 남기는 줄 수
MAX_BYTES = 8 * 1024 * 1024

_lock = threading.Lock()
_st = {'last_gid': None, 'cands': [], 'busy': False, 'last_new': None}
_rows = []
_CH = {1: 'R', -1: 'B', 0: '-'}


def _load():
    if not FILE:
        return
    try:
        with open(FILE, encoding='utf-8') as f:
            lines = f.readlines()[-KEEP:]
        for ln in lines:
            try:
                _rows.append(json.loads(ln))
            except ValueError:
                pass
    except OSError:
        pass


_load()


def _append(row):
    _rows.append(row)
    if len(_rows) > KEEP:
        del _rows[:len(_rows) - KEEP]
    if not FILE:
        return
    try:
        os.makedirs(os.path.dirname(FILE), exist_ok=True)
        if os.path.exists(FILE) and os.path.getsize(FILE) > MAX_BYTES:
            tmp = FILE + '.tmp'
            with open(tmp, 'w', encoding='utf-8') as f:
                for r in _rows[-KEEP // 2:]:
                    f.write(json.dumps(r, ensure_ascii=False) + '\n')
            os.replace(tmp, FILE)
        with open(FILE, 'a', encoding='utf-8') as f:
            f.write(json.dumps(row, ensure_ascii=False) + '\n')
    except OSError as e:
        print(f'[prerun] 저장 실패: {e}')


def _rules():
    try:
        from services.prediction import rules
        return rules.get(), rules.num
    except Exception:
        return {}, (lambda k: {'line_ride_k': 3, 'n_cold_n': 2}.get(k, 0))


def signals(cand, src_rows, now_row, acts, ru=None, num=None):
    """후보 묶음의 이번 블록 (정방향, 역방향) 신호: 1/-1/0."""
    from services.prediction.daily_combo import combo_color, mix_pick, streak_masks
    from services.prediction import line_ride
    if ru is None:
        ru, num = _rules()
    rows = src_rows[-TAIL:]
    ac = list(acts[-TAIL:])
    ride = bool(ru.get('c_line_ride', True))
    k = num('line_ride_k')
    colsets, now, raw = [], [], []
    for idx in cand['idx']:
        cols = [combo_color(r, idx) for r in rows]
        c = combo_color(now_row, idx)
        raw.append(c)
        if ride:
            c = line_ride.ride_now(cols, ac, c, k)
            cols = line_ride.ride_series(cols, ac, k)
        colsets.append(cols)
        now.append(c)
    if ru.get('n_cold', True):
        _m, smask = streak_masks(colsets, ac, n=num('n_cold_n'))
    else:
        smask = set()
    rule = dict(cand.get('rule') or {})
    if not rule:
        from services.prediction.daily_combo import DEFAULT_RULE
        rule = dict(DEFAULT_RULE)
    if not ru.get('n_skip21', True):
        rule['skip21'] = False
    rule['all_same'] = ru.get('n_all_same', True)
    n = mix_pick([0 if j in smask else c for j, c in enumerate(now)], rule)
    rr = sum(1 for v in raw if v == 1)
    bb = sum(1 for v in raw if v == -1)
    m = 0 if rr == bb else (1 if rr > bb else -1)
    if not ru.get('r_bet21', True) and rr + bb == 3 and rr and bb:
        m = 0
    if not ru.get('r_bet_all_same', True) and len(raw) >= 5 and (rr == len(raw) or bb == len(raw)):
        m = 0
    return n, -m


def _make(src_keys, src_rows, acts, gid, srv_mode):
    """백그라운드: 지금 새로 고르면 나올 정방향 채굴기 묶음."""
    t0 = time.time()
    try:
        from services.prediction.daily_combo import select_set
        picked, rule, swapped, _b, _a = select_set(src_keys, src_rows, acts, 'normal')
        if picked:
            cand = {'cid': gid, 'idx': [list(p['idx']) for p in picked], 'rule': rule, 'age': 0}
            row = {'k': 'c', 'cid': gid, 't': round(time.time()), 'srv_mode': srv_mode,
                   'sources': [p['sources'] for p in picked], 'idx': cand['idx'], 'rule': rule,
                   'swapped': swapped, 'max_lose': [p['max_lose'] for p in picked],
                   'ms': int((time.time() - t0) * 1000)}
            with _lock:
                _st['cands'].append(cand)
                _append(row)
    except Exception as e:
        print(f'[prerun] 후보 고르기 오류: {e}')
    finally:
        _st['busy'] = False


def step(src_keys, src_rows, now_row, acts, gid, srv_mode='normal', sync=False):
    """다음 블록(gid) 계산 때 한 번: 살아 있는 후보들의 신호를 남기고, EVERY 블록마다 새 후보를 만든다."""
    if not gid or not src_rows or len(src_rows) != len(acts):
        return
    with _lock:
        if _st['last_gid'] is not None and gid <= _st['last_gid']:
            return
        _st['last_gid'] = gid
        for c in _st['cands']:
            c['age'] += 1
        _st['cands'] = [c for c in _st['cands'] if c['age'] <= LIFE]
        cands = list(_st['cands'])
    ru, num = _rules()
    sig = {}
    for c in cands:
        try:
            n, r = signals(c, src_rows, now_row, acts, ru, num)
            sig[str(c['cid'])] = _CH[n] + _CH[r]
        except Exception as e:
            print(f'[prerun] 신호 오류: {e}')
    if sig:
        with _lock:
            _append({'k': 's', 'gid': gid, 'c': sig})
    need = _st['last_new'] is None or gid - _st['last_new'] >= EVERY
    if need and not _st['busy']:
        _st['busy'] = True
        _st['last_new'] = gid
        args = (list(src_keys), list(src_rows), list(acts), gid, srv_mode)
        if sync:
            _make(*args)
        else:
            threading.Thread(target=_make, args=args, daemon=True).start()


def rows(since=0, limit=20000):
    with _lock:
        out = [r for r in _rows if (r.get('gid') or r.get('cid') or 0) >= since]
    return out[-int(limit):]


def reset_for_test():
    with _lock:
        _rows.clear()
        _st.update(last_gid=None, cands=[], busy=False, last_new=None)
