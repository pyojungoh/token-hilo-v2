"""[사용자 요청 2026-12-21] '이런 그림과 패턴을 반드시 수집해 놔'

1) 회차마다 그 판의 그림을 한 줄씩 남긴다 (무제한, data/pattern_rounds.jsonl)
   - 분석기 종류·교체 회차, 조합/전체 승률(20판 가중 · 100판), 화살표·리시버 상태,
     분석기 5개 픽(줄 타기 전/후), 정상·리시버 종합 픽, 최종 픽, 쉬는 이유, 실제 배팅 여부, 실제 결과
   - 화면에 남는 픽 기록(daily_live)은 3000판만 보관해서, 나중에 긴 기간을 다시 계산하려면 이게 필요함
2) '둘 다 죽는 그림'이 보이면 그 순간을 통째로 따로 남긴다 (data/pattern_events.jsonl)
   - 최근 60번 안에 정상 최장 연패 ≥ 6 이고 리시버 최장 연패 ≥ 6
   - 또는 최근 30판 안에 화살표(정상↔리시버)가 3번 이상 바뀜
   - 같은 종류는 30분에 한 번만. 최근 60장 카드 · 정상/리시버 OX · 조합 흐름 · 분석기 목록을 같이 저장
"""
import json
import os
import threading
import time
from collections import deque

from config import DATA_DIR

ROUNDS_FILE = os.path.join(DATA_DIR, 'pattern_rounds.jsonl')
EVENTS_FILE = os.path.join(DATA_DIR, 'pattern_events.jsonl')
EVENT_GAP = 1800      # 같은 종류 그림은 30분에 한 번만
BOTH_DIE_N = 60       # 최근 몇 번 안에서
BOTH_DIE_K = 6        # 정상·리시버 둘 다 이 연패 이상이면
FLIP_N = 30           # 최근 몇 판 안에서
FLIP_K = 3            # 화살표가 이만큼 바뀌면

_lock = threading.Lock()
_cur = {'gid': None, 'snap': None}
_recent = deque(maxlen=120)      # 최근 회차 그림 (흐름·전환 횟수 계산용)
_last_event = {}


def _max_run(cells, mark):
    m = c = 0
    for x in cells:
        c = c + 1 if x == mark else 0
        m = max(m, c)
    return m


def _append(path, row):
    try:
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, 'a', encoding='utf-8') as f:
            f.write(json.dumps(row, ensure_ascii=False) + '\n')
    except OSError as e:
        print(f'[pattern_log] 저장 오류: {e}')


def _snapshot(gid, ox, cur):
    md = ox.get('mood') or {}
    rv = ox.get('receiver') or {}
    try:
        from services.prediction import rules as _r
        arrow, lose_recv = _r.on('r_arrow'), _r.on('r_lose_recv')
    except Exception:
        arrow = lose_recv = None
    snap = {
        'gid': int(gid), 't': round(time.time(), 1),
        'mode': ox.get('daily_mode') or 'normal', 'since': ox.get('daily_since'),
        'combo_w': md.get('combo_w'), 'combo_100r': md.get('combo_100r'),
        'ana_w': md.get('ana_w'), 'ana_100r': md.get('ana_100r'),
        'arrow': arrow, 'lose_recv': lose_recv,
        'recv_on': bool(rv.get('on')), 'pick_recv': bool((cur or {}).get('daily_recv_on')),
        'pick': (cur or {}).get('daily_mix'),
        'normal': (cur or {}).get('daily_mix_normal'), 'recv': (cur or {}).get('daily_mix_recv'),
        'why': ox.get('pick_why'),
        'chop': bool((ox.get('chop_rest') or {}).get('active')),
        'copy': ox.get('copy_watch'),   # 복사 분석기(감시용) 그 판 픽
    }
    for j in range(1, 7):
        k = f'daily{j}'
        if k in (cur or {}):
            snap[k] = cur.get(k)
            snap[f'raw{j}'] = cur.get(f'daily_raw{j}')
    return snap


def note(gid, ox, cur, closed=False):
    """_fix_ox 가 다음 회차 픽을 정할 때마다 부른다. 회차가 넘어가면 지난 회차 그림을 저장.
    배팅 마감(3초 전) 뒤에는 그 회차 그림을 더 덮어쓰지 않는다 (상단 OX판·실제 배팅과 같은 픽으로 남김)."""
    if not gid:
        return
    try:
        gid = int(gid)
    except (TypeError, ValueError):
        return
    snap = _snapshot(gid, ox, cur)
    done = None
    with _lock:
        if _cur['gid'] is not None and gid > _cur['gid'] and _cur['snap']:
            done = _cur['snap']
            # [2026-12-31 경합] 지난 블록 그림을 '최근 목록'에 바로 넣는다. 전엔 파일 저장·연습 데스크 계산이 끝난 뒤에야 넣어서,
            #   그 사이(수십~수백 ms) 다른 계산이 돌면 지난 블록이 어디에도 없어 엇박자 강화 쉼 성적이 한 블록 밀렸다
            #   → 신호가 잠깐 나갔다가 쉼으로 바뀜 (12-31 02:41 봇은 이미 걸었는데 기록은 '강화 쉼').
            _recent.append(done)
        if _cur['gid'] is None or gid > _cur['gid'] or (gid == _cur['gid'] and not closed):
            _cur['gid'], _cur['snap'] = gid, snap
    if done:
        _finish(done, ox)


def _finish(snap, ox):
    """회차가 끝난 그림: 실제 결과·배팅 여부를 붙여 저장하고, 나쁜 그림이면 따로 남긴다."""
    gids = ox.get('gids') or []
    acts = ox.get('acts') or ''
    g = snap['gid']
    if gids and len(acts) == len(gids) and g in gids:
        a = acts[gids.index(g)]
        snap['actual'] = 'RED' if a == 'R' else 'BLACK' if a == 'B' else a
    try:
        from services import bet_log
        snap['bet'] = bet_log.placed(g) or None
    except Exception:
        snap['bet'] = None
    # [2026-12-31] 봇이 실제로 건 색이 그 블록의 신호다. 기록에 남은 신호와 다르면(건 뒤에 바뀜) 실제 건 색으로 맞추고 원래 값은 pick_late 에 남긴다.
    if snap['bet'] in ('RED', 'BLACK') and snap.get('pick') != snap['bet'] and 'MANUAL' not in (snap.get('why') or ''):
        snap['pick_late'] = snap.get('pick')
        snap['pick'] = snap['bet']
    _append(ROUNDS_FILE, snap)
    try:
        from services import practice   # [2026-12-28] 연습 데스크: 신호·결과로 가상 잔고를 움직인다
        practice.on_round(snap)
    except Exception as e:
        print(f'[practice] 오류: {e}')
    with _lock:
        if not any(x is snap for x in list(_recent)[-3:]):   # note() 가 이미 넣었으면 또 넣지 않음
            _recent.append(snap)
        recent = list(_recent)
    try:
        _check_events(recent, ox)
    except Exception as e:
        print(f'[pattern_log] 그림 감지 오류: {e}')


def _check_events(recent, ox):
    now = time.time()
    cells = (((ox.get('history') or {}).get('mix_plain') or {}).get('cells') or [])
    bets = [c for c in cells if c in ('O', 'X')][-BOTH_DIE_N:]
    nmx, rmx = _max_run(bets, 'X'), _max_run(bets, 'O')
    flips = 0
    prev = None
    for s in recent[-FLIP_N:]:
        if s.get('mode') != 'normal' or s.get('pick') not in ('RED', 'BLACK'):
            continue
        if prev is not None and s['pick_recv'] != prev:
            flips += 1
        prev = s['pick_recv']
    kinds = []
    if len(bets) >= 30 and nmx >= BOTH_DIE_K and rmx >= BOTH_DIE_K:
        kinds.append(('both_die', f'최근 {len(bets)}번 정상 최장 {nmx}연패 · 리시버 최장 {rmx}연패'))
    if flips >= FLIP_K:
        kinds.append(('arrow_whipsaw', f'최근 {FLIP_N}판 안에 화살표 {flips}번 바뀜'))
    for kind, text in kinds:
        if now - _last_event.get(kind, 0) < EVENT_GAP:
            continue
        _last_event[kind] = now
        gids = ox.get('gids') or []
        acts = ox.get('acts') or ''
        _append(EVENTS_FILE, {
            't': round(now, 1), 'kind': kind, 'text': text,
            'gid': recent[-1]['gid'] if recent else None,
            'mode': ox.get('daily_mode'), 'since': ox.get('daily_since'),
            'analyzers': [m.get('label') for m in (ox.get('daily_meta') or [])],
            'cards60': acts[-60:], 'gids60': gids[-60:],
            'normal_ox60': ''.join(bets),
            'recv_ox60': ''.join('O' if c == 'X' else 'X' for c in bets),
            'track': [{k: s.get(k) for k in ('gid', 'combo_w', 'combo_100r', 'pick_recv', 'pick', 'actual', 'bet', 'why')}
                      for s in recent[-60:]],
        })


def events(n=50):
    """저장된 '나쁜 그림' 최근 n개 (최신 먼저)."""
    try:
        with open(EVENTS_FILE, encoding='utf-8') as f:
            rows = [json.loads(x) for x in f if x.strip()]
    except OSError:
        rows = []
    return list(reversed(rows[-max(1, min(int(n or 50), 500)):]))


_hist_seed = {'done': False, 'rows': []}


# [2027-01-01 23:44 사용자 "그래프도 갖고 온 분석기의 과거 내역으로 바뀌어야"] 지금 분석기 묶음(since)이 '교체 전 블록'에서 보였을 조합 % — summary 가 블록마다 넘겨 준다
_back = {'since': 0, 'map': {}}


def set_back(since, pts):
    """pts: [[블록, 조합 %, 100블록 평균], …] — 지금 분석기였다면 그 블록에서 화면에 떴을 값(교체 전 블록만)."""
    m = {}
    for p in pts or []:
        try:
            m[int(p[0])] = (round(float(p[1]), 3), None if p[2] is None else round(float(p[2]), 3))
        except (TypeError, ValueError, IndexError):
            continue
    with _lock:
        _back['since'] = int(since or 0); _back['map'] = m


def _back_for(since):
    """지금 쓰는 분석기 묶음의 다시 계산한 과거와 그 묶음이 시작한 블록. → (과거 {블록: (조합 %, 100블록 평균)}, 시작 블록)
    since: 블록 기록에 마지막으로 찍힌 묶음. 넘겨받은 묶음이 그보다 새것이거나 같으면 쓴다
    (교체 직후엔 기록에 새 묶음이 아직 안 찍혔지만 summary 는 이미 새 묶음으로 계산해 넘겼다 — 바로 보여 준다).
    넘겨받은 것이 더 예전 묶음이면(새 묶음 계산 전) 안 쓴다."""
    with _lock:
        bs = int(_back['since'] or 0)
        if bs and bs >= int(since or 0):
            return dict(_back['map']), bs
    return {}, 0


def combo_hist(n=40):
    """[2027-01-01 20:01 사용자 "모바일 시그널 오른쪽에 조합의 그래프 — 올라가는 중인지 내려가는 중인지 떨고 있는지"]
    최근 n블록의 조합 %(화면 숫자 = combo_w) 흐름. 돌려줌: [[블록, 조합 %, 100블록 평균, 역방향이었나(1/0), 이 블록에서 채굴기 교체(1/0)], …] 오래된 것 → 지금(진행 중 블록 포함).
    서버가 막 켜져 최근 목록이 짧으면 파일 꼬리를 한 번 읽어 앞쪽을 채운다(배포 직후에도 그래프가 비지 않게).
    최근 목록(_recent)은 신호 계산에도 쓰이므로 건드리지 않고, 읽어 온 것은 그래프용으로만 따로 둔다."""
    n = max(5, min(120, int(n or 40)))
    with _lock:
        rows = list(_recent)
        cur = _cur.get('snap')
    if len(rows) < n and not _hist_seed['done']:
        _hist_seed['done'] = True
        try:
            _hist_seed['rows'] = rounds(0, n + 5)
        except Exception:
            _hist_seed['rows'] = []
    if len(rows) < n and _hist_seed['rows']:
        first = int(rows[0].get('gid') or 0) if rows else 10 ** 12
        rows = [r for r in _hist_seed['rows'] if int(r.get('gid') or 0) < first] + rows
    if cur and (not rows or int(cur.get('gid') or 0) > int(rows[-1].get('gid') or 0)):
        rows = rows + [cur]
    out = []
    # [2027-01-01 21:31 사용자 "채굴기가 바뀌면 그래프에 어디서 교체가 됐는지 표시가 되어야"] 다섯째 칸 = 이 블록에서 채굴기가 바뀌었나(1/0)
    #   (같은 채굴기 묶음은 since 가 같다 — 바로 앞 블록과 since 가 다르면 교체된 자리)
    prev_since = rows[-n - 1].get('since') if len(rows) > n else None
    have_prev = len(rows) > n
    for r in rows[-n:]:
        since = r.get('since')
        sw = 1 if (have_prev and since != prev_since) else 0
        prev_since = since; have_prev = True
        cw = r.get('combo_w')
        if cw is None:
            continue
        c1 = r.get('combo_100r')
        aw = r.get('ana_w')   # [2027-01-02 15:44 사용자 "그래프에 전체 퍼센트도 라인으로"] 일곱째 칸 = 전체(채굴기 전부) 최근 20블록 성공률 — 조합을 바꿔도 같은 값
        out.append([int(r.get('gid') or 0), round(float(cw), 3), None if c1 is None else round(float(c1), 3), 1 if r.get('recv_on') else 0, sw, 0, None if aw is None else round(float(aw), 3)])
    # 교체 전 블록은 '지금 분석기였다면 보였을 값'으로 바꾼다(여섯째 칸 1 = 다시 계산한 과거). 그 구간의 예전 교체 표시는 지움 — 지금 분석기 기준으로 한 줄이 되게.
    try:
        cur_since = int((rows[-1].get('since') if rows else 0) or 0)
    except (TypeError, ValueError):
        cur_since = 0
    bk, bs = _back_for(cur_since)
    if bk:
        fixed = []; marked = False
        for p in out:
            if p[0] < bs:
                v = bk.get(p[0])
                if v is None:
                    continue          # 새 분석기가 그때 보여 줄 값이 없던 블록은 뺀다
                p = [p[0], v[0], v[1] if v[1] is not None else p[2], p[3], 0, 1, p[6]]
            elif not marked:
                # 교체 표시는 지금 묶음이 시작한 자리에 하나 — 그 자리가 창 안에 있을 때만(앞에 다시 계산한 점이 있을 때). 교체가 창 밖이면 표시 없음
                p = [p[0], p[1], p[2], p[3], 1 if fixed else 0, 0, p[6]]; marked = True
            else:
                p = [p[0], p[1], p[2], p[3], 0, 0, p[6]]
            fixed.append(p)
        out = fixed
    return out


def combo_long(n=300):
    """[2027-01-01 21:57 사용자 "모바일에서 그래프 누르면 좀 더 많은 기록의 그래프를 팝업으로 — 그래야 내가 분석기를 바꿀지 말지 선택을 할 테니까"]
    최근 n블록(50~1200)의 조합 % 흐름과 채굴기 묶음별 성적. 그래프를 눌렀을 때만 부른다(파일을 읽음).
    points: [[블록, 시각, 조합 %, 100블록 평균, 역방향이었나(1/0), 이 블록에서 채굴기 교체(1/0), 신호 결과(1 성공 · 0 실패 · None 신호 없음/진행 중)], …] 오래된 것 → 지금
    segs: 채굴기 묶음마다 {from 시작 시각, gid 시작 블록, blocks 블록 수, n 신호 수, w 성공, mx 가장 긴 연속 실패, l5 5연속+ 실패 횟수, cut 창 밖에서 시작했나, now 지금 쓰는 중인가} 오래된 것 → 지금
    신호가 나갔는데 결과 색이 없는 블록은 조커 → 실패로 센다(사용자 규칙)."""
    try:
        n = max(50, min(1200, int(n or 300)))
    except (TypeError, ValueError):
        n = 300
    with _lock:
        cur = dict(_cur['snap']) if _cur.get('snap') else None
    rows = tail(n + 1)
    if cur and (not rows or int(cur.get('gid') or 0) > int(rows[-1].get('gid') or 0)):
        cur['_now'] = True
        rows = rows + [cur]
    rows = rows[-(n + 1):]
    have_prev = len(rows) > n
    prev_since = rows[0].get('since') if rows else None
    if have_prev:
        rows = rows[1:]
    pts, segs = [], []
    for k, r in enumerate(rows):
        since = r.get('since')
        sw = 1 if ((k > 0 or have_prev) and since != prev_since) else 0
        prev_since = since
        pk, a = r.get('pick'), r.get('actual')
        res = None
        if not r.get('_now') and pk in ('RED', 'BLACK'):
            res = 1 if pk == a else 0
        if sw or not segs:
            segs.append({'from': r.get('t'), 'gid': int(r.get('gid') or 0), 'blocks': 0, 'n': 0, 'w': 0, 'mx': 0, 'l5': 0, 'run': 0,
                         'mode': r.get('mode') or 'normal', 'cut': bool(not sw)})
        sg = segs[-1]
        sg['blocks'] += 1
        if res is not None:
            sg['n'] += 1
            if res:
                sg['w'] += 1; sg['run'] = 0
            else:
                sg['run'] += 1; sg['mx'] = max(sg['mx'], sg['run'])
                if sg['run'] == 5:
                    sg['l5'] += 1
        cw, c1 = r.get('combo_w'), r.get('combo_100r')
        pts.append([int(r.get('gid') or 0), r.get('t'), None if cw is None else round(float(cw), 3), None if c1 is None else round(float(c1), 3),
                    1 if r.get('recv_on') else 0, sw, res, None if r.get('ana_w') is None else round(float(r['ana_w']), 3)])   # 여덟째 칸 = 전체(채굴기 전부) %
    if segs:
        segs[-1]['now'] = True
    # 큰 그래프: 기록은 그대로 두고, 마지막 교체 전 구간에 '지금 분석기였다면'을 겹쳐 그릴 수 있게 따로 준다
    back = []
    try:
        cur_since = int((rows[-1].get('since') if rows else 0) or 0)
        bk, bs = _back_for(cur_since)
        if bk:
            g0 = pts[0][0] if pts else 0
            back = [[g, v[0], v[1]] for g, v in sorted(bk.items()) if g0 <= g < bs]
    except (TypeError, ValueError):
        back = []
    return {'n': n, 'points': pts, 'segs': segs[-8:], 'back': back}


def tail(n):
    """[2027-01-02 19:06 사용자 "그래프가 실시간으로 바뀌게 해줘 … 분석기 속도에 문제가 생길까?"] 기록 파일의 마지막 n줄만 읽는다(오래된 것 먼저).
    rounds() 는 무제한으로 쌓이는 파일을 처음부터 끝까지 읽어서, 그래프를 블록마다 새로 그리면 서버가 그만큼 바빠진다 → 끝에서부터 필요한 만큼만 읽음."""
    n = max(1, int(n or 1)); data = b''
    try:
        with open(ROUNDS_FILE, 'rb') as f:
            f.seek(0, 2); pos = f.tell()
            while pos > 0 and data.count(b'\n') <= n + 1:
                step = min(131072, pos); pos -= step
                f.seek(pos); data = f.read(step) + data
    except OSError:
        return []
    lines = data.split(b'\n')
    if pos > 0:
        lines = lines[1:]          # 맨 앞 줄은 중간부터 읽혔을 수 있다
    out = []
    for x in lines:
        if not x.strip():
            continue
        try:
            out.append(json.loads(x))
        except ValueError:
            continue
    return out[-n:]


def rounds(since=0, limit=5000, until=0):
    """회차 그림 (since 회차 이후 · until 회차 이전, 오래된 것 먼저, 최대 limit 줄).
    [2026-12-29] until: 학습용으로 20000줄보다 오래된 기록도 끊어서 받을 수 있게 (파일은 무제한으로 쌓임)."""
    out = []
    until = int(until or 0)
    try:
        with open(ROUNDS_FILE, encoding='utf-8') as f:
            for x in f:
                if not x.strip():
                    continue
                r = json.loads(x)
                g = r.get('gid', 0)
                if g > since and (not until or g < until):
                    out.append(r)
    except OSError:
        pass
    return out[-max(1, min(int(limit or 5000), 20000)):]
