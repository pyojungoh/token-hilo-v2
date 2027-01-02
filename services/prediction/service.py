"""예측 서비스 연결: 회차가 바뀔 때마다 판정·다음 예측을 하고 브라우저에 'prediction' 이벤트로 보낸다.
오케스트라는 한 판에 명령 하나만 낸다. 자리재배치면 지휘에게 자리를 묻고, 연구면 약한 자리 이유를 붙여 연구 세션을 연다.
4연패면 간격·하루 한도를 무시하고 긴급 연구를 연다. 시험 1승 전까지 쉰다.
예측은 결과 수집 스레드와 따로 돌려, 계산이 길어도 시계·카드 수신이 밀리지 않게 한다."""
import threading
import time

from config import PREDICT_BACKFILL, PREDICT_HISTORY_MAX, PREDICT_HISTORY_SEND
from core.realtime import socketio
from services.orchestra.jobs import from_context
from services.prediction.llm_report import report
from services.prediction.llm_service import LlmService
from services.prediction import daily_live, streak_gate
from services.prediction.tracker import PredictionTracker
from services.research.service import ResearchService
from services.review.service import ReviewService
from services.prediction.winrate_monitor import WinrateMonitor

tracker = PredictionTracker()
llm = LlmService(tracker)
research = ResearchService(rates_text=tracker.rates_text)
review = ReviewService(judge=research.judge)
winrate = WinrateMonitor()
_state = None
_wake = threading.Event()
_worker_started = False
_backfill_started = False


def _llm_report():
    recent, everything = llm.log(), llm.entries()
    return report(recent, everything, tracker.actuals({e['gameID'] for e in recent + everything}))


def _job(n_cards):
    return from_context(tracker.command_context(), research.pending_retired(), research.ready(n_cards),
                        research.status().get('busy'), research.brief())


def payload(ox=None):
    n_cards = len(_state.cards_ascending()) if _state else 0
    cards = _state.cards_ascending() if _state else None
    return dict(tracker.payload(ox=ox), llm_status=llm.status(), llm_log=_llm_report(),
                research=research.report(cards=cards),
                review=review.report(), job=_job(n_cards), streak_gate=streak_gate.status(),
                winrate=winrate.report(),
                server_time=time.time())


def history(before=None, limit=None, live_only=False):
    limit = min(max(1, limit or PREDICT_HISTORY_SEND), PREDICT_HISTORY_MAX)
    return tracker.history(before, limit, live_only)


# 접속할 때마다 몇 초씩 다시 계산하지 않도록, 마지막으로 만든 payload 를 보관해 바로 보낸다.
# 모바일(/m)은 쓰는 것만 담은 가벼운 판을 받는다 (방: 'lite' / 나머지는 'full').
_cache = {'full': None, 'lite': None}
# [2026-12-24] 전체 판(분석 표·연구 등, 블록마다 ~10초 계산)을 보는 접속(방 'full') — 없으면 블록마다 만들지 않음.
# 그 10초 동안 서버가 바빠 모바일 신호·초 표시·자동배팅이 끊기던 문제. 필요할 때(/api/state 전체 요청·접속)는 그때 만든다.
FULL_SIDS = set()
# [2026-12-24] 봇(자동배팅)은 소켓으로 받은 가벼운 판만 본다. 블록 중간에 픽이 바뀌면(배팅 컴퓨터가 마틴 단계를 늦게 알려 와
# 마틴 쉼이 바뀌는 등) 화면(2초마다 다시 읽음)에는 뜨는데 봇에는 안 가던 문제 → 픽이 바뀌면 그때마다 보낸다.
_lite_sent = {'sig': None}
_rl = {'busy': False, 'again': False}


def _sig(lite):
    ox = (lite or {}).get('ox_panels') or {}
    cur = ox.get('current') or {}
    return repr(((lite or {}).get('next') or {}).get('gameID')) + '|' + repr(cur.get('daily_mix')) + '|' + repr(ox.get('pick_recv')) + '|' + repr(ox.get('pick_why'))


def _send_lite(lite, force=False):
    sig = _sig(lite)
    if force or sig != _lite_sent['sig']:
        _lite_sent['sig'] = sig
        socketio.emit('prediction', lite, to='lite')


def _lite_now():
    lp = tracker.payload_lite()
    ox = lp.get('ox_panels') or {}
    _fix_ox(ox, (lp.get('next') or {}).get('gameID'))
    lite = _lite(dict(lp, server_time=time.time()))
    with _cache_lock:
        _cache['lite'] = lite
    return lite, ox, lp


def refresh_lite():
    """가벼운 판만 다시 만들어, 픽이 바뀌었으면 봇·모바일에 보낸다 (뒤에서 · 겹치면 한 번 더)."""
    if _rl['busy']:
        _rl['again'] = True
        return
    _rl['busy'] = True

    def run():
        try:
            while True:
                _rl['again'] = False
                try:
                    lite, _ox, _lp = _lite_now()
                    _send_lite(lite)
                except Exception as e:
                    print(f'[refresh_lite] 오류: {e}')
                if not _rl['again']:
                    break
        finally:
            _rl['busy'] = False
    threading.Thread(target=run, daemon=True).start()
_cache_lock = threading.Lock()
LOCK_BEFORE_CLOSE = 3.0   # 배팅 마감 예상 몇 초 전부터 종합 픽을 잠글지


def mix_rest_why(cur, ox, recv_on=False):
    """[2027-01-01 21:12 사용자 "2:1이 아닌데 계속 2대1이라서 안 들어갔다고 왜 나오는 거야?"]
    종합 신호가 비어서 쉴 때 그 블록의 실제 이유를 한 줄로 말한다.
    (전엔 정방향이면 무조건 '쉼 · 종합 규칙(동점·2:1·전부 같음·제외)' 고정 문구라 2:1 때문으로 읽혔다 — 실제로는 신호 낸 채굴기가 없거나 1개뿐인 블록이 대부분.)
    정방향: 연패·다운으로 뺀 채굴기는 안 세고, 지금 종합 규칙(같은 색 최소 개수·차이·2:1 쉼·전부 같으면 쉼)으로 판단. 역방향: 5개 그냥 다수결의 반대라 동점(신호 없음 포함)만 쉼."""
    old = '쉼 · 5개 동점' if recv_on else '쉼 · 종합 규칙(동점·2:1·전부 같음·제외)'
    try:
        keys = [k for k in ('daily1', 'daily2', 'daily3', 'daily4', 'daily5') if k in (cur or {})]
        if not keys:
            return old
        excl = {} if recv_on else (ox.get('daily_excluded') or {})
        live = [cur.get(k) for k in keys if k not in excl]
        r = sum(1 for v in live if v == 'RED'); b = sum(1 for v in live if v == 'BLACK')
        ex = sum(1 for k in keys if k in excl and cur.get(k) in ('RED', 'BLACK'))
        tail = f' · 신호 냈지만 뺀 채굴기 {ex}개(연패·다운)' if ex else ''
        if r + b == 0:
            return '쉼 · 신호 낸 채굴기 없음' + tail
        if r == b:
            return f'쉼 · 동점 {r}:{b}' + tail
        if recv_on:
            return old
        rule = ox.get('mix_rule') or {}
        hi, lo = max(r, b), min(r, b)
        if rule.get('all_same', True) and len(keys) >= 5 and hi == len(keys):
            return '쉼 · 5개 전부 같은 색'
        if rule.get('skip21', True) and r + b == 3 and lo:
            return '쉼 · 3개 중 2:1' + tail
        same = int(rule.get('same') or 1); diff = int(rule.get('diff') or 1)
        if hi < same:
            return f'쉼 · 같은 색 {hi}개뿐 ({same}개 이상이어야 검)' + tail
        if hi - lo < diff:
            one = '신호 낸 채굴기 1개뿐' if r + b == 1 else f'{hi}:{lo}'
            return f'쉼 · {one} ({diff}개 이상 앞서야 검)' + tail
        if rule.get('pure') and lo:
            return f'쉼 · {hi}:{lo} (반대 색이 있으면 안 검)' + tail
        return f'쉼 · 종합 규칙 ({hi}:{lo})' + tail
    except Exception:
        return old


def top_board(ox, n=50):
    """[사용자 요청] 상단 OX 한 줄: 정상·리시버 합쳐서 최근 n판 (최대 1000).
    칸마다 O/X(그때 화면에 뜬 픽으로 채점 · 분석기를 바꿔도 지난 칸은 그대로) · kind('n' 정상 / 'r' 리시버 / 'v' 마틴 쉼 가상 / 'g' 그 밖의 쉼으로 안 건 판) · bet(실제로 배팅이 들어갔으면 1).
    → 화면: 정상으로 건 판 = 노란 테두리, 리시버로 건 판 = 보라 테두리, 픽만 뜨고 안 건 판 = 테두리 없음."""
    from services import bet_log
    gids = ox.get('gids') or []
    mc = ((ox.get('history') or {}).get('daily_mix') or {}).get('cells') or []
    acts = ox.get('acts') or ''
    if not gids or len(mc) != len(gids) or len(acts) != len(gids):
        return None
    n = max(1, min(int(n or 50), 1000))
    gw = gids[-n:]
    off = len(gids) - len(gw)
    rpick = daily_live.recv_shown(gw)
    rset = set(daily_live.recv_gids(gw))
    lo = int(gw[0])
    bets = set()
    try:
        for r in bet_log._cached():   # 읽기만 (복사 안 함)
            try:
                g = int(r.get('gameID') or 0)
            except (TypeError, ValueError):
                continue
            if g >= lo and r.get('color'):
                bets.add(g)
    except Exception:
        pass
    # [사용자 요청 2026-12-22] 상단 OX는 그때 실제로 화면에 떴던(얼린) 픽으로만 채점 — 분석기를 바꿔도 지난 칸이 안 바뀜
    snaps = daily_live.snapshots(gw, 0)
    cells, kind, bet = [], [], []
    dirs = []   # [2027-01-02 20:28 사용자 "안 들어갔을 때 OX판에 역방향인지 정방향인지 표시가 안 되잖아"] 쉰 칸(v·g)도 그때 방향을 알 수 있게 칸마다 'r'/'n'
    for i, g in enumerate(gw):
        a = 'RED' if acts[off + i] == 'R' else 'BLACK'
        dirs.append(('r' if snaps[g].get('daily_recv_on') else 'n') if g in snaps else ('r' if g in rpick else 'n'))
        if g in snaps:
            sp = snaps[g]
            m = sp.get('daily_mix')
            if m in ('RED', 'BLACK'):
                cells.append('O' if m == a else 'X')
                kind.append('r' if sp.get('daily_recv_on') else 'n')
            elif sp.get('daily_shadow') in ('RED', 'BLACK'):
                # 마틴 쉼 중 가상으로 센 판 (안 걸었음) → 'v' 흐린 점선 칸
                cells.append('O' if sp['daily_shadow'] == a else 'X')
                kind.append('v')
            elif sp.get('daily_ghost') in ('RED', 'BLACK'):
                # [2027-01-01 사용자 "쉼일 때 배팅만 안 들어가고 OX판에는 계속 흐리게 표시"] 쉼으로 비운 판 → 'g' 흐린 칸 (안 걸었음 · 성적 집계에는 안 넣음)
                cells.append('O' if sp['daily_ghost'] == a else 'X')
                kind.append('g')
            else:
                cells.append('')
                kind.append('')
        elif g in rpick:
            cells.append('O' if rpick[g] == a else 'X')
            kind.append('r')
        elif mc[off + i] in ('O', 'X') and g not in rset:
            cells.append(mc[off + i])
            kind.append('n')
        else:
            cells.append('')
            kind.append('')
        bet.append(1 if int(g) in bets else 0)
    # [2027-01-02 19:04 사용자 "조커 실패가 OX 판에 나와줘야지"] 조커 블록은 색 기록에 없어서 칸이 빠졌다 → 실제로 건 블록에서 조커가 나왔으면 실패(X) 칸으로 끼운다.
    #   (걸지 않은 조커 블록은 지금처럼 칸 없음. 끼운 칸은 jk 목록에 1 — 화면에서 'J' 표시)
    jk = [0] * len(gw)
    try:
        gl = [int(g) for g in gw]
        jb = sorted(int(j) for j in (ox.get('jokers') or ()) if int(j) > lo and int(j) in bets)
        if jb:
            js = daily_live.snapshots(jb, 0)
            for j in reversed(jb):
                k = len(gl)
                while k > 0 and gl[k - 1] > j:
                    k -= 1
                gl.insert(k, j); cells.insert(k, 'X'); kind.insert(k, 'r' if (js.get(j) or {}).get('daily_recv_on') else 'n'); bet.insert(k, 1); jk.insert(k, 1); dirs.insert(k, kind[k])
            gw = gl
    except Exception as e:
        print(f'[top_board] 조커 칸 오류: {e}')
    return {'cells': cells, 'gids': gw, 'kind': kind, 'bet': bet, 'jk': jk, 'dir': dirs}


def _lite(p):
    ox = p.get('ox_panels') or {}
    hist = ox.get('history') or {}
    keep = [k for k in hist if k.startswith('daily') or k.startswith('x_') or k.startswith('mix_')]
    lox = {k: ox[k] for k in keep if k in ox}
    lox['current'] = {k: (ox.get('current') or {}).get(k) for k in keep}
    lox['history'] = {k: hist[k] for k in keep}
    lox['labels'] = ox.get('labels') or {}
    lox['daily_meta'] = ox.get('daily_meta') or []
    lox['daily_retired'] = ox.get('daily_retired') or []
    lox['mood'] = dict(ox.get('mood') or {})
    try:
        from services.prediction import pattern_log as _plh   # [2027-01-01] 모바일 조합 그래프용 최근 흐름
        lox['mood']['combo_hist'] = _plh.combo_hist(40)
    except Exception:
        lox['mood']['combo_hist'] = []
    lox['receiver'] = ox.get('receiver') or {}
    lox['daily_mode'] = ox.get('daily_mode') or 'normal'
    lox['daily_warmup_left'] = ox.get('daily_warmup_left') or 0
    lox['sentry'] = ox.get('sentry') or {}
    lox['pick_why'] = ox.get('pick_why') or ''
    lox['chop_rest'] = ox.get('chop_rest') or {}
    lox['line_mode'] = ox.get('line_mode') or {}
    lox['manual'] = ox.get('manual') or {}
    lox['flip_shake'] = ox.get('flip_shake')
    # [사용자 요청] 이번 판 픽이 리시버 픽인지 (FINAL PICK 테두리 색: 정상 = 노랑)
    lox['pick_recv'] = bool((ox.get('current') or {}).get('daily_recv_on'))
    lox['shape_switch'] = ox.get('shape_switch')
    lox['copy_watch'] = ox.get('copy_watch')
    try:
        from services.prediction import rules as _rules
        lox['rules'] = _rules.public()
    except Exception:
        lox['rules'] = []
    try:   # '추천대로 교체'로 바꾼 거면 그 이유 (팝업용)
        from services.prediction import daily_combo as _dc
        _at, _k = _dc.current_repick()
        r = _dc._req.get('reco') if _dc._req.get('at') == _at else None
        lox['repick_reco'] = dict(r, at=_at) if r else None
    except Exception:
        lox['repick_reco'] = None
    lox['daily_since'] = ox.get('daily_since')   # 분석기 바꾼 회차 (바뀌면 모바일에 팝업)
    try:
        from services.prediction import repick_log
        lox['repick_log'] = {'rows': repick_log.recent(15), 'avg': repick_log.averages()}
    except Exception:
        lox['repick_log'] = {}
    # 실제로 배팅이 들어간 회차 (종합 OX 에서 건 판은 진하게, 픽만 있고 안 건 판은 흐리게)
    try:
        from services import bet_log
        rows = [r for r in bet_log.recent(200) if r.get('gameID') and r.get('color')]
        lox['bet_gids'] = [r['gameID'] for r in rows]
        # 상단 고정바 OX: 실제로 배팅이 들어간 판만 (배팅 기록 그대로, 오래된 것 → 최근)
        done = sorted((r for r in rows if r.get('result')), key=lambda r: r['gameID'])[-50:]
        lox['real_bets'] = {'cells': ['O' if r['color'] == r['result'] else 'X' for r in done],
                            'gids': [r['gameID'] for r in done],
                            'recv': daily_live.recv_gids([r['gameID'] for r in done])}
    except Exception:
        lox['bet_gids'] = []
    lox['daily_excluded'] = ox.get('daily_excluded') or {}
    lox['graph'] = ox.get('graph')   # [2027-01-02] 그래프 규칙이 실전에 적용 중일 때: 방향·들어가나·쉰 이유·차이 (꺼져 있으면 None)
    lox['pyo'] = ox.get('pyo')   # [2027-01-01] 표마왕 규칙이 실전에 적용 중일 때: 방향·바탕·손으로 정했나·퐁당 쉼·조커 신호 (꺼져 있으면 None)
    lox['live_fixed'] = ox.get('live_fixed', 0)
    # 모바일 OX 줄(최근 50칸)에 조커 회차를 'J' 칸으로 끼워 넣는다
    gids = ox.get('gids') or []
    jok = set(ox.get('jokers') or [])
    lox['cell_gids'] = {}
    # 상단 고정바 종합 OX 용: 픽이 있었던 판(O/X)만 최근 50개
    mc = (hist.get('daily_mix') or {}).get('cells') or []
    if gids and len(mc) == len(gids):
        pairs = [(g, c) for g, c in zip(gids, mc) if c in ('O', 'X')][-50:]
        lox['mix_bets'] = {'cells': [c for _g, c in pairs], 'gids': [g for g, _c in pairs]}
    # [고정 규칙] 상단 고정바 OX (정상 종합 · 리시버 둘 다):
    #   최근 50회차를 빠짐없이 순서대로. 그 칸(종합/리시버)에 레드·블랙 픽이 떴던 판만 O/X,
    #   픽이 안 뜬 판은 빈칸. 배팅 여부와는 상관없다.
    #   정상 = 리시버 OFF 로 뜬 종합 픽, 리시버 = 리시버 ON 으로 실제 떴던 픽(그때 픽 그대로 채점).
    try:
        rshown = set(daily_live.recv_gids(gids)) if gids else set()
        rpick = daily_live.recv_shown(gids) if gids else {}
        acts = ox.get('acts') or ''
        if gids and len(mc) == len(gids) and len(acts) == len(gids):
            norm, rcv = [], []
            for i, g in enumerate(gids):
                c = mc[i]
                norm.append(c if c in ('O', 'X') and g not in rshown else '')
                if g in rpick:
                    a = 'RED' if acts[i] == 'R' else 'BLACK'
                    rcv.append('O' if rpick[g] == a else 'X')
                else:
                    rcv.append('')
            win = gids[-50:]
            lox['top_normal'] = {'cells': norm[-50:], 'gids': win}
            lox['top_recv'] = {'cells': rcv[-50:], 'gids': win}
    except Exception:
        pass
    try:
        lox['top_board'] = top_board(ox, 50)
    except Exception:
        lox['top_board'] = None
    if gids:
        for k in keep:
            cells = hist[k].get('cells') or []
            if len(cells) != len(gids):
                continue
            seq = list(zip(gids, cells)) + [(g, 'J') for g in jok if gids[0] <= g <= gids[-1]]
            seq.sort(key=lambda t: t[0])
            lox[k] = [c for _g, c in seq[-50:]]
            lox['cell_gids'][k] = [g for g, _c in seq[-50:]]   # 칸마다 회차 번호 (뒤 3자리 표시용)
    try:
        # [2026-12-29 사용자] 하이로우 실전 연결: 봇이 따라갈 데스크 신호 (연결 없으면 {'desk': None})
        from services import practice as _pr
        lox['hilo_live'] = _pr.live_signal((p.get('next') or {}).get('gameID'))
    except Exception as e:
        lox['hilo_live'] = {'desk': None, 'why': f'오류 {e}'}
    return {'ox_panels': lox, 'next': p.get('next'), 'final': p.get('final'),
            'server_time': p.get('server_time')}


PONG_REST_K = 4   # 리시버 ON: 직전 이 장 수가 번갈아 나오면 쉼



_mrest = {'armed': True, 'until': 0, 'k': 0, 'wins': 0, 'shadow': {}}
try:   # [2026-12-31] 서버를 다시 켜도 진행 중이던 부스트 대기(몇 블록까지·가상 성공 수)가 이어지게
    from services.prediction import keep as _keep_mr
    _k0 = _keep_mr.load('martin_rest') or {}
    if _k0:
        _mrest.update(armed=bool(_k0.get('armed', True)), until=int(_k0.get('until') or 0), k=int(_k0.get('k') or 0),
                      wins=int(_k0.get('wins') or 0), shadow={int(g): c for g, c in (_k0.get('shadow') or [])})
except Exception as _e:
    print(f'[martin_rest] 지난 상태 읽기 실패: {_e}')


def _mrest_actual(ox, g):
    gids = (ox or {}).get('gids') or []
    acts = (ox or {}).get('acts') or ''
    if gids and len(acts) == len(gids) and g in gids:
        a = acts[gids.index(g)]
        return 'RED' if a == 'R' else 'BLACK' if a == 'B' else None
    return None


_mrest_lock = threading.Lock()


def martin_rest_step(nxt, pick=None, ox=None, closed=False):
    """여러 요청이 동시에 와도 가상 승을 두 번 세지 않게 한 번에 하나씩."""
    with _mrest_lock:
        before = (_mrest.get('armed'), _mrest.get('until'), _mrest.get('wins'), _mrest.get('k'), tuple(sorted((_mrest.get('shadow') or {}).items())))
        out = _martin_rest_inner(nxt, pick, ox, closed)
        after = (_mrest.get('armed'), _mrest.get('until'), _mrest.get('wins'), _mrest.get('k'), tuple(sorted((_mrest.get('shadow') or {}).items())))
        if after != before:
            try:
                from services.prediction import keep as _kp
                _kp.save('martin_rest', {'armed': bool(after[0]), 'until': int(after[1] or 0), 'wins': int(after[2] or 0),
                                         'k': int(after[3] or 0), 'shadow': [list(x) for x in after[4]]})
            except Exception as e:
                print(f'[martin_rest] 상태 저장 실패: {e}')
        return out


def _losses_now():
    """지금 연속 실패 안의 (실패 수, 그중 조커 수). 배팅 기록(최신부터)을 거꾸로 보며 마지막 성공 전까지 센다."""
    try:
        from services import bet_log
        rows = bet_log.recent(60)
    except Exception:
        return 0, 0
    jokers = set(); cards = {}
    try:                                  # 배팅 기록에 결과가 아직 안 붙었으면 카드에서 결과를 본다
        for c in (_state.cards_ascending() if _state else [])[-40:]:
            g = int(c.get('gameID') or 0)
            if c.get('joker'):
                jokers.add(g)
            elif c.get('color') in ('RED', 'BLACK'):
                cards[g] = c.get('color')
    except Exception:
        jokers = set(); cards = {}
    n = 0; lost = 0
    for r in rows or []:
        c, res = r.get('color'), r.get('result')
        if c in ('RED', 'BLACK') and not res and int(r.get('gameID') or 0) in jokers:
            res = 'JOKER'
        # [2027-01-02 14:19 사용자 "왜 4연패에 안 멈춘 거지?"] 14:17:35 네 번째 실패의 결과가 채굴 기록에 붙기 전에 다음 신호가 나가 14:17:56 에 한 번 더 걸림.
        #   봇이 결과를 보내오기 전이라도 서버가 이미 아는 카드 색으로 그 판의 결과를 본다.
        if c in ('RED', 'BLACK') and not res and int(r.get('gameID') or 0) in cards:
            res = cards[int(r.get('gameID') or 0)]
        if c not in ('RED', 'BLACK') or not res:
            continue                      # 이벤트 줄 · 아직 결과 없는 배팅
        if res == c:
            break                         # 마지막 성공 = 연패 시작 전
        lost += 1
        if res == 'JOKER':
            n += 1
    return lost, n


def _joker_losses_now():
    """[사용자 규칙 2026-12-23] 지금 연패 안에 든 조커 수. 조커도 진 건 맞지만 '마틴 쉼 K연패' 셈에서는 뺀다."""
    return _losses_now()[1]

def _last_bet_won():
    """마지막으로 결과가 붙은 채굴이 성공이면 True (마틴 단계 0 보고가 진짜인지 확인용)."""
    try:
        from services import bet_log
        for r in bet_log.recent(20) or []:
            c, res = r.get('color'), r.get('result')
            if c in ('RED', 'BLACK') and res:
                return res == c
    except Exception:
        return False
    return False


def _martin_rest_inner(nxt, pick=None, ox=None, closed=False):
    """[사용자 규칙] 마틴 중 K연패면 쉬면서 픽이 맞는지만 본다(가상).
    가상으로 W번 맞으면 바로, 못 맞아도 최대 R판(픽이 나오든 말든 1판 = 1번)이 지나면 같은 마틴을 이어서 건다.
    쉬는 중이면 {'k','left','wins','need'} 아니면 None.
    마틴 단계(연패 수)는 배팅 컴퓨터가 보낸 값. 마틴이 끝나(단계 0) 다시 시작해야 다음 쉼이 걸린다.
    (백테스트 2,003판·지금 옵션 전부: 무조건 10판 쉼 대비 거는 판 +8%, 4연패+ 2.21→2.05, 최장 7→6)"""
    from services.prediction import rules as _r
    if not nxt or not _r.on('c_martin_rest'):
        return None
    try:
        from services import remote_desk
        step = int((remote_desk.public() or {}).get('martinStep') or 0)
    except Exception:
        return None
    # 조커로 진 판은 쉼 기준 연패 수에서 뺀다 (마틴 단계 자체는 봇이 그대로 올림)
    # [2027-01-02 12:25·12:29 사용자 "조커도 4연패에 포함을 시켜야 하나" → "만들자"] 옵션 martin_rest_jk 를 켜면 조커 실패도 센다(= 부스트 단계 그대로).
    #   오늘·어제: 조커가 낀 채 4번 잃은 뒤 곧바로 건 5번째가 7번 모두 실패(12-24 이후 전체로는 16/37 성공으로 조커 없는 자리와 같음).
    # [2027-01-02 13:04 사용자 "넣어야지"] 봇의 '2연승 뒤 첫 실패 봐주기'(winKeepOn)는 그 실패에서 단계를 안 올린다 → 단계만 세면 실제 5번 틀린 뒤에야 쉼(13:00~13:03).
    #   실제로 틀린 횟수(채굴 기록)가 단계보다 많으면 그 횟수로 센다. 조커는 옵션대로(기본: 뺌).
    _lost, _jk = _losses_now()
    _cnt = max(step, _lost) if step else 0
    lose_n = (_cnt if _r.on('martin_rest_jk') else max(0, _cnt - _jk)) if step else 0
    if step:
        _mrest['zero_since'] = 0
    nxt = int(nxt)
    k = _r.num('martin_rest_k')
    need = int(_r.num('martin_rest_win') or 0)
    if step == 0:
        # [2026-12-28 버그] 데스크 보고의 마틴 단계가 한순간 0으로 깜빡여(2→0→2) 쉼이 같은 마틴 안에서 계속 다시 걸렸다
        # (18:38~18:47 가상 2승 → 1판 → 또 쉼 반복). 0이 '진짜'일 때만 다시 무장: 마지막 채굴 기록이 성공이거나, 0이 2초 넘게 이어질 때.
        import time as _t
        if not _mrest.get('zero_since'):
            _mrest['zero_since'] = _t.time()
        if _last_bet_won() or _t.time() - _mrest['zero_since'] >= 2:
            _mrest['armed'] = True
            # [2026-12-31 사용자 "리셋하면 부스트 중도 풀려야지"] 단계가 진짜 0이면(성공·초기화·부스트 처음으로) 그 부스트는 끝난 것 →
            #   진행 중이던 대기도 바로 푼다. 전엔 대기 중에 초기화해도 남은 블록만큼 계속 쉬었다.
            if _mrest['until']:
                _mrest.update(until=0, shadow={}, wins=0)
    elif _mrest['armed'] and lose_n >= k:
        _mrest.update(armed=False, until=nxt + _r.num('martin_rest_n'), k=lose_n, wins=0, shadow={})
        try:
            from services import bet_log
            _w = f"가상 {need}승 또는 최대 " if need else ""
            _j = f" (조커 {step - lose_n}번 빼고)" if step > lose_n else ""
            bet_log.add_event(f"⏸ 마틴 {lose_n}연패{_j} → {_w}{_r.num('martin_rest_n')}판 쉬고 이어서 걸기", nxt)
        except Exception as e:
            print(f'[martin_rest] 기록 오류: {e}')
    if not (_mrest['until'] and nxt < _mrest['until']):
        return None
    # 지난 판들의 가상 결과 채점
    sh = _mrest.setdefault('shadow', {})
    for g in sorted(x for x in sh if x < nxt):
        a = _mrest_actual(ox, g)
        if a is None and g >= nxt - 3:
            continue                     # 결과가 아직 안 들어옴 → 다음에 다시
        if a is not None and sh[g] == a:
            _mrest['wins'] = _mrest.get('wins', 0) + 1
        sh.pop(g, None)
    if need and _mrest.get('wins', 0) >= need:
        _mrest.update(until=0, shadow={})
        try:
            from services import bet_log
            bet_log.add_event(f"▶ 마틴 쉼 중 가상 {need}승 → 이어서 걸기", nxt)
        except Exception as e:
            print(f'[martin_rest] 기록 오류: {e}')
        return None
    # 가상 픽은 상단 OX판과 똑같이 배팅 마감(3초 전) 때 픽으로 고정 — 마감 뒤에 바뀐 픽으로 채점하지 않음
    lk = _mrest.setdefault('locked', set())
    if closed:
        lk.add(nxt)
    elif nxt not in lk:
        if pick in ('RED', 'BLACK'):
            sh[nxt] = pick
        else:
            sh.pop(nxt, None)
    for g in [x for x in lk if x < nxt - 5]:
        lk.discard(g)
    return {'k': _mrest['k'], 'left': _mrest['until'] - nxt, 'wins': _mrest.get('wins', 0), 'need': need}


def _fix_ox(ox, nxt):
    """화면에 떴던 오늘 조합 픽을 얼려 두고(다음 회차), OX 를 그 픽으로 다시 채점."""
    try:
        cur = ox.get('current') or {}
        keys = [k for k in cur if k.startswith('daily')]
        if 'daily_shadow' not in keys:
            keys.append('daily_shadow')   # 마틴 쉼 중 가상으로 센 픽 (상단 OX 흐린 칸)
        if 'daily_ghost' not in keys:
            keys.append('daily_ghost')    # [2027-01-01] 그 밖의 쉼으로 비운 판의 원래 픽 (상단 OX 흐린 칸)
        # 엄격 규칙: 배팅 마감 예상 3초 전부터는 픽을 바꾸지 않는다 (그 뒤에 온 픽은 채점에 안 씀)
        closed = False
        close_at = None
        try:
            tm = _state.get_timing() if _state else {}
            if tm and int(tm.get('last_round') or 0) + 1 == int(nxt or 0):
                close_at = float(tm.get('next_bet_close_at') or 0) or None
                closed = bool(close_at) and time.time() > close_at - LOCK_BEFORE_CLOSE
        except Exception:
            closed = False
        # 자동 리시버: 결과가 나올 때마다 한 번 판단하고, 지금 상태(리시버/픽 OFF)를 종합 픽에 반영
        try:
            from services.prediction import receiver
            gl = ox.get('gids') or []
            from services.prediction import rules as _rf
            # [사용자 규칙] 모양 따라 전환 (정상 분석기일 때): 줄이면 정상, 아니면(퐁당·줄 끊김) 리시버 — 조합% 전환 대신
            _normal_mode = (ox.get('daily_mode') or 'normal') == 'normal'
            # [사용자 규칙] 조합 화살표 전환 (정상 분석기): ↘ 리시버 ON · ↗ OFF — 켜져 있으면 모양 전환보다 먼저
            _arrow_on = _rf.on('r_arrow') and _normal_mode
            _shape_on = _rf.on('r_shape') and _normal_mode and not _arrow_on
            # [사용자 규칙] 연패·퐁당 분석기는 리시버 고정 (조합% 전환 안 함 — 데이터상 계속 리시버가 연패 짧았음)
            _lose_fix = _rf.on('r_lose_recv') and ox.get('daily_mode') in ('lose', 'pong')
            # [2027-01-02 18:50 사용자 "그래프 버튼을 메인에 만들고 지금 내 규칙을 넣어서 … 만들어"] 그래프 규칙(r_graph · 정상 분석기일 때):
            #   방향과 들어갈 자리를 조합 그래프의 세 선(조합·회색 선·전체)으로 정한다. 켜져 있는 동안 화살표·표마왕 규칙의 방향 전환은 쓰지 않는다.
            #   계산이 아직 안 되는 순간(앞 블록 결과 대기 등)엔 방향을 그대로 두고 이번 신호는 비운다. 계산 자체가 오류면 예전 방식(화살표·표마왕 규칙)으로 간다.
            _gr_dec = None; _gr_on = False
            if _rf.on('r_graph') and _normal_mode:
                try:
                    from services import graph_live
                    _go = graph_live.options(_rf.num)
                    if not _rf.on('graph_split'): _go['split'] = 0
                    if not _rf.on('graph_tangle'): _go['tangle'] = 0
                    if not _rf.on('graph_band'): _go['band'] = 0
                    _gr_dec = graph_live.decide(ox, cur, nxt, opt=_go, man=receiver.man_map(), man_hold=_rf.num('pyo_man_hold'))
                    _gr_on = True
                except Exception as e:
                    print(f'[graph_live] 오류: {e}')
            if _gr_on:
                ev = receiver.pyo_step(nxt, _gr_dec['recv'], _gr_dec.get('why') or '', since=ox.get('daily_since'), who='그래프 규칙') if _gr_dec else None
            elif _arrow_on:
                _md0 = ox.get('mood') or {}
                _hold = False
                if _rf.on('r_arrow_hold'):
                    try:   # 실제로 낸 신호(상단 OX 의 진한 칸: 정상 n · 리시버 r)가 최근 몇 번 연달아 맞았나 — 가상(v)·쉼(g) 칸은 안 셈
                        _tb = top_board(ox, 80) or {}
                        _run = 0
                        for _c, _k in zip(reversed(_tb.get('cells') or []), reversed(_tb.get('kind') or [])):
                            if _k not in ('n', 'r') or _c not in ('O', 'X'):
                                continue
                            if _c == 'X':
                                break
                            _run += 1
                        _hold = _run >= int(_rf.num('arrow_hold_n') or 3)
                    except Exception as e:
                        print(f'[arrow_hold] 오류: {e}')
                # [2027-01-01 21:15 사용자 "내가 만든 규칙을 적용시켜 · 화살표 ON 일 때 내 규칙 · 손으로도 똑같이 바꿀 수 있어야"]
                #   표마왕 규칙 스위치(r_pyo)가 켜져 있으면 화살표는 규칙 안에서 바탕으로만 쓰이고, 방향은 규칙(과 손으로 누른 버튼)이 정한다.
                #   계산이 아직 안 되는 순간(앞 블록 결과 대기 등)엔 방향을 그대로 두고, 계산 자체가 오류면 예전 화살표 방식으로 간다.
                _pyo_dec = None; _pyo_err = False
                if _rf.on('r_pyo'):
                    try:
                        from services import pyo_live
                        _pyo_dec = pyo_live.decide(ox, cur, nxt, man=receiver.man_map(), man_hold=_rf.num('pyo_man_hold'))
                    except Exception as e:
                        print(f'[pyo_live] 오류: {e}')
                        _pyo_err = True
                if _pyo_dec:
                    ev = receiver.pyo_step(nxt, _pyo_dec['recv'], _pyo_dec.get('why') or '', since=ox.get('daily_since'))
                elif _rf.on('r_pyo') and not _pyo_err:
                    ev = None
                else:
                    ev = receiver.arrow_step(nxt, _md0.get('combo_w'), _md0.get('combo_100r'), _rf.num('arrow_pct') / 100,
                                             since=ox.get('daily_since'), hold=_hold)
            elif _rf.on('r_flip') and not _shape_on and not _lose_fix:
                # 조합% 자동 전환 (켜져 있으면 기존 자동 리시버 대신)
                line = None
                if _rf.on('r_flip_line'):
                    from services.prediction import line_mode
                    lm, _ratio, lwhy = line_mode.state(ox.get('acts') or '', _rf.num('line_n'),
                                                       _rf.num('line_pct') / 100, _rf.num('line_recent'),
                                                       _rf.num('line_len'))
                    ox['line_mode'] = {'on': lm, 'why': lwhy}
                    line = lwhy if lm else None
                ev = receiver.flip_step(nxt, (ox.get('mood') or {}).get('combo_w'),
                                        _rf.num('flip_on') / 100, _rf.num('flip_off') / 100, line=line)
            else:
                ev = receiver.auto_step(gl[-1] if gl else 0, ox.get('mood'), len(ox.get('daily_retired') or []))
            if ev:
                from services import bet_log
                bet_log.add_event(ev[1], nxt or 0)
            # 조합전환 흔들림: 최근 N판 안 전환 횟수 (표시 + 켜져 있으면 쉼)
            ox['flip_shake'] = None
            ox['shake_rest'] = False
            if _rf.on('r_flip') and nxt:
                _sc = receiver.flip_count(nxt, _rf.num('shake_n'))
                # [사용자 규칙] 흔들림이 걸리는 순간(전환이 일어나 N판 안 K번이 됨)부터 정한 판 수만큼만 쉼
                if ev and _rf.on('r_flip_shake') and _sc >= _rf.num('shake_k'):
                    receiver.set_shake_until(nxt + _rf.num('shake_rest'))
                _left = max(0, receiver.shake_until() - nxt)
                ox['flip_shake'] = {'count': _sc, 'n': _rf.num('shake_n'), 'k': _rf.num('shake_k'),
                                    'on': _rf.on('r_flip_shake'), 'left': _left}
                ox['shake_rest'] = bool(_rf.on('r_flip_shake') and _left > 0)
            try:
                from services.prediction import auto_swap
                _swap_before = auto_swap._auto_swap.get('at')
                auto_swap.check(ox, nxt)
                auto_swap.check_timed(ox, nxt)
                # [2026-12-31 사용자 "절대 안 되지"] 이 계산에서 채굴기를 교체했으면 이번 신호는 비운다.
                #   새 채굴기는 '다음 계산'부터 쓰이는데, 전엔 이 계산이 옛 채굴기 신호를 그대로 내보내서 봇이 그걸 걸고,
                #   바로 다음 계산에서 '교체 직후 쉼'·방향 전환으로 신호가 바뀌었다 (5일 3건 + 색이 뒤집힌 1건: 12-28 15:24).
                _swapped_now = auto_swap._auto_swap.get('at') != _swap_before
                try:
                    from services.prediction import flip_auto
                    flip_auto.check(ox, nxt)
                except Exception as e:
                    print(f'[flip_auto] 오류: {e}')
            except Exception as e:
                print(f'[auto_swap] 오류: {e}')
            rs = receiver.get()
            _shape_recv = None
            ox['lose_fix'] = False
            ox['shape_switch'] = None
            if rs.get('pickoff'):
                cur['daily_mix'] = None
            elif _lose_fix:
                cur['daily_mix'] = cur.get('daily_mix_recv')
                _shape_recv = True
                ox['lose_fix'] = True
            elif _shape_on:
                from services.prediction import line_guard as _lg0
                _sn, _sc = _lg0.line_now(ox.get('acts') or '')
                _sk = _rf.num('shape_k')
                _shape_recv = not (_sn >= _sk)
                cur['daily_mix'] = cur.get('daily_mix_recv') if _shape_recv else cur.get('daily_mix_normal', cur.get('daily_mix'))
                ox['shape_switch'] = {'recv': _shape_recv, 'n': _sn, 'k': _sk}
            elif ox.get('daily_mode') in ('lose', 'pong'):
                # [사용자 지적] 연패·퐁당 분석기에서 '리시버 고정'을 껐으면 정상 픽.
                #   (화살표는 정상 분석기에서만 도니까, 정상 분석기 때 화살표가 켜 둔 리시버가
                #    연패 분석기로 넘어와도 꺼지지 않고 계속 리시버로 걸리던 문제)
                cur['daily_mix'] = cur.get('daily_mix_normal', cur.get('daily_mix'))
                _shape_recv = False
            elif rs.get('on'):
                cur['daily_mix'] = cur.get('daily_mix_recv')
            else:
                cur['daily_mix'] = cur.get('daily_mix_normal', cur.get('daily_mix'))
            _ghost = cur.get('daily_mix') if cur.get('daily_mix') in ('RED', 'BLACK') else None   # [2027-01-01] 쉼으로 비우기 전 픽 (흐린 칸용)
            if (ox.get('daily_warmup_left') or 0) > 0:
                cur['daily_mix'] = None   # 연패 분석기 교체 직후 처음 10번은 쉼
            ox['swap_now'] = bool(locals().get('_swapped_now'))
            if ox['swap_now']:
                cur['daily_mix'] = None
                cur['daily_mix_recv'] = None
                cur['daily_mix_normal'] = None
            # [사용자 규칙] 리시버 ON 중 긴 퐁당(직전 4장이 번갈아)이면 쉼
            #   (긴 퐁당에서 리시버는 주로 '끊기는 쪽'에 걸어 퐁당 길이만큼 연패가 쌓였음)
            _ac = ox.get('acts') or ''
            from services.prediction import rules as _rules0
            _pk = _rules0.num('r_pong_k')
            long_pong = len(_ac) >= _pk and all(
                _ac[-j] != _ac[-j - 1] for j in range(1, _pk))
            # (퐁당 분석기는 퐁당일 때만 거는 것이라 이 쉼은 안 씀)
            from services.prediction import rules as _rules
            _eff_recv = _lose_fix or (rs.get('on') and ox.get('daily_mode') not in ('lose', 'pong'))
            ox['recv_pong_rest'] = bool(_eff_recv and long_pong and ox.get('daily_mode') != 'pong'
                                        and _rules.on('r_pong_rest') and not _shape_on and not _gr_on)
            if ox['recv_pong_rest']:
                cur['daily_mix'] = None
            if ox.get('shake_rest'):
                cur['daily_mix'] = None   # 조합전환 흔들림 쉼
            # 승률감지: 조합 승률로 픽 멈춤/다시 (지금 마틴은 승 나올 때까지 마저)
            from services.prediction import sentry
            rate = (ox.get('mood') or {}).get('combo_w')
            ok, sev = sentry.step(rate, bool(rs.get('on')),
                                  daily_live.last_bet(gl, ox.get('acts') or '', ox.get('jokers') or ()))
            if sev:
                from services import bet_log
                bet_log.add_event(sev, nxt or 0)
            if not ok:
                cur['daily_mix'] = None
            ss = sentry.get()
            ox['sentry'] = {'on': bool(ss.get('on')), 'state': ss.get('state'),
                            'recv_stop': round(float(ss.get('recv_stop') or 0.55) * 100),
                            'norm_stop': round(float(ss.get('norm_stop') or 0.45) * 100)}
            # [사용자 규칙] 쉬는 구간 자동 쉼 버튼이 켜져 있으면, 쉬는 구간 동안 종합 픽 쉼
            from services.prediction.mood_alerts import chop_state as _chop_state
            _chop, _cn, _cr = _chop_state(ox)
            ox['chop_rest'] = {'on': bool(ss.get('chop_rest')), 'active': bool(_chop)}
            if ss.get('chop_rest') and _chop:
                cur['daily_mix'] = None
            # [사용자 요청 2026-12-28] 짧은 줄 구간: 엇갈림 구간이면 종합 대신 쉼 / 1등 채굴기만 / 역방향만 (항상 켜 두고 감지되면 자동)
            ox['short_zone'] = None
            if _rules.on('c_short_zone') and not _gr_on:   # 그래프 규칙이 켜져 있으면 조커 뒤·장줄 대기 말고는 쉼·대체 신호를 안 쓴다
                from services.prediction import short_zone as _szn
                _sz = _szn.check(ox, cur, _rules.num('short_zone_n'), _rules.num('short_zone_k'), _rules.num('short_zone_mode'), _rules.num('short_zone_lose'), _rules.num('short_zone_auto_n'), _rules.num('short_zone_auto_m'))
                if _sz:
                    ox['short_zone'] = _sz
                    # [2026-12-29 검토] 종합 픽이 이미 비어 있으면(동점·2:1·흔들림·쉬는 구간 등) 구간 픽으로 되살리지 않는다 — 재현 계산기와 같은 규칙.
                    #   전엔 비어 있어도 구간 픽을 넣어서 재현보다 더 자주 걸었다(1등 모드 재현: 12-27 다운 0 → 서버 방식이면 다운 1).
                    _pd0 = locals().get('_pyo_dec') or {}
                    if _pd0.get('by_rule') or _pd0.get('man'):
                        _sz['why'] = _sz['why'] + ' · 표마왕 규칙이 방향을 잡아 구간 신호 안 씀'   # 연습기(rb-17)와 같은 규칙: 규칙이 주
                        _sz['pick'] = cur.get('daily_mix')
                    elif cur.get('daily_mix') or int(_rules.num('short_zone_mode') or 0) == _szn.MODE_REST:
                        cur['daily_mix'] = _sz['pick']
                        if _sz['pick'] in ('RED', 'BLACK'):
                            _ghost = _sz['pick']   # 구간 픽으로 바뀐 뒤 다른 쉼에 걸리면 그 픽을 흐리게 보여 줌
                    else:
                        _sz['why'] = _sz['why'] + ' · 종합 픽 없어 쉼'
                        _sz['pick'] = None
            # [2027-01-01 21:15 사용자] 표마왕 규칙: 조커 뒤 같은 색/다른 색 신호 · 퐁당 3회 이상 진행 중 쉼 (방향은 위에서 이미 반영)
            #   연습기 계산과 같은 순서: 방향·구간 신호 → 퐁당 쉼 → 조커 신호(우선) → 그 뒤의 쉼(줄·장줄·시간 쉼 …)은 그대로 적용
            ox['pyo'] = None
            try:
                _pd = locals().get('_pyo_dec')
                if _pd:
                    ox['pyo'] = {k: _pd.get(k) for k in ('gid', 'recv', 'base', 'by_rule', 'man', 'rest', 'jk', 'jk_why', 'why', 'hold_left')}
                    if _pd.get('tw_n') and _rules.on('pyo_turn_swap'):
                        from services import pyo_live as _pl2
                        if _pl2.turn_swap(nxt, _pd['tw_n'], ox.get('daily_since'), _rules.num('pyo_turn_swap_n')):
                            ox['pyo']['swap'] = True
                    _free = (not rs.get('pickoff') and not ox.get('swap_now') and (ox.get('daily_warmup_left') or 0) <= 0
                             and not ox.get('shake_rest') and ok and not (ss.get('chop_rest') and _chop) and not ox.get('recv_pong_rest'))
                    if _pd.get('jk') in ('RED', 'BLACK') and _free:
                        cur['daily_mix'] = _pd['jk']; _ghost = _pd['jk']
                        ox['pyo']['applied'] = 'jk'
                    elif _pd.get('rest') and cur.get('daily_mix'):
                        cur['daily_mix'] = None
                        ox['pyo']['applied'] = 'rest'
            except Exception as e:
                print(f'[pyo_live] 쉼·조커 적용 오류: {e}')
            # [2027-01-02 18:50 사용자] 그래프 규칙: 들어갈 자리가 아니면(선을 넘고 확인 중 · 세 선 꼬임 · 차이 0% · 조커 뒤) 이번 신호를 비운다. 방향은 위에서 이미 반영.
            ox['graph'] = None
            if _gr_on:
                _gd = _gr_dec or {'gid': nxt, 'recv': bool(rs.get('on')), 'bet': False, 'rest': '계산 대기 (앞 블록 결과를 기다리는 중)', 'why': '', 'kind': 'none'}
                ox['graph'] = {k: _gd.get(k) for k in ('gid', 'recv', 'bet', 'rest', 'why', 'kind', 'df', 'gp', 'man', 'hold_left')}
                if not _gd.get('bet') and cur.get('daily_mix'):
                    cur['daily_mix'] = None
                    ox['graph']['applied'] = 'rest'
            # [사용자 규칙] 줄 역배팅 쉼: 줄이 이어지는데 픽이 반대 색이면 줄이 끝날 때까지 쉼 (정상·리시버 모두)
            ox['line_guard'] = None
            if _rules.on('c_line_guard') and not _gr_on:
                from services.prediction import line_guard
                _lg, _ln, _lc = line_guard.against(cur.get('daily_mix'), _ac, _rules.num('line_guard_k'))
                if _lg:
                    cur['daily_mix'] = None
                    ox['line_guard'] = {'n': _ln, 'color': _lc}
            # [사용자 규칙 2026-12-23] 장줄 쉼: 같은 색 k장+ 줄이 이어지는 동안 + 끝난 뒤 몇 장은 안 건다 (줄 타기·꺾기 모두)
            #   마틴 쉼보다 먼저 픽을 비워서, 장줄 동안 나온 가상 승은 복귀 조건에 세지 않는다
            ox['long_line'] = None
            if _rules.on('c_long_line'):
                from services.prediction import line_guard as _lgl
                _ll = _lgl.long_line(_ac, _rules.num('long_line_k'), _rules.num('long_line_after'))
                if _ll:
                    cur['daily_mix'] = None
                    ox['long_line'] = _ll
            # [사용자 요청 2026-12-23] 시간 쉼: 꾸준히 나빴던 시간(08:00~09:00·12:00~12:30·23:30~00:00)은 안 건다 (끝나면 이어서)
            ox['time_rest'] = None
            ox['time_rest_wait'] = None
            try:
                from services.prediction import time_rest as _tr
                from services.prediction.auto_swap import martin_busy as _mb
                _trw, _trwait = _tr.check(_rules.on, lambda: _mb()[0])
                if _trw and not _gr_on:
                    cur['daily_mix'] = None
                    ox['time_rest'] = _trw
                ox['time_rest_wait'] = _trwait   # [사용자 요청 2026-12-24] 부스트 중이라 시간 쉼을 미룬 중
            except Exception as e:
                print(f'[time_rest] 오류: {e}')
            # [사용자 요청 2026-12-24] 엇박자 쉼: 최근 n블록 안에 신호 방향이 k번 이상 바뀌면 쉼 (방향 기록은 항상)
            ox['whip_rest'] = None
            try:
                from services.prediction import whip_rest as _wr
                _wr.record(nxt, bool(_eff_recv) or ox.get('daily_mode') in ('lose', 'pong'))
                if _rules.on('c_whip_rest') and not _gr_on:
                    _wrs = _wr.check(nxt, _rules.num('whip_n'), _rules.num('whip_k'))
                    if _wrs:
                        cur['daily_mix'] = None
                        ox['whip_rest'] = _wrs
            except Exception as e:
                print(f'[whip_rest] 오류: {e}')
            # [사용자 요청 2026-12-24] 엇박자 강화 쉼: 최근 n번 가상 신호 중 성공 k번 이하면 쉼
            ox['whip_cold'] = None
            try:
                if _rules.on('c_whip_cold') and not _gr_on:
                    from services.prediction import whip_cold as _wc
                    _wcs = _wc.check(nxt, ox, _rules.num('whip_cold_n'), _rules.num('whip_cold_k'))
                    if _wcs:
                        cur['daily_mix'] = None
                        ox['whip_cold'] = _wcs
            except Exception as e:
                print(f'[whip_cold] 오류: {e}')
            # [사용자 요청 2026-12-23] 긴 교차 구간(1~2장 짧은 줄만 이어짐): 주의 표시는 항상, 옵션 켜면 정한 블록 쉼
            ox['pong_zone'] = None
            try:
                from services.prediction import pong_zone as _pz
                _pzs = _pz.step(nxt, _ac, _rules.on('c_pong_zone') and not _gr_on, _rules.num('pong_zone_n'), _rules.num('pong_zone_rest'))
                if _pzs:
                    ox['pong_zone'] = _pzs
                    if _pzs['rest']:
                        cur['daily_mix'] = None
            except Exception as e:
                print(f'[pong_zone] 오류: {e}')
            # [사용자 규칙 2026-12-22] 마틴 중 K연패가 되면 그 마틴은 R판(픽이 나오든 말든 1판 = 1번) 쉬고 이어서 건다
            #   쉬는 동안 픽이 가상으로 2번 맞으면 바로 복귀 (최대 10판)
            ox['martin_rest'] = None
            cur['daily_shadow'] = None
            try:
                _mr = martin_rest_step(nxt, cur.get('daily_mix'), ox, closed)
                if _mr:
                    cur['daily_shadow'] = cur.get('daily_mix') if cur.get('daily_mix') in ('RED', 'BLACK') else None
                    cur['daily_mix'] = None
                    ox['martin_rest'] = _mr
            except Exception as e:
                print(f'[martin_rest] 오류: {e}')
            # 픽 칸 아래 한 줄 설명
            if rs.get('pickoff'):
                why = '픽 OFF · 분석기 교체 후 교체완료'
            elif ox.get('martin_rest'):
                _m = ox['martin_rest']
                why = (f"마틴 {_m['k']}연패 쉼 · 가상 {_m.get('wins', 0)}/{_m['need']}승 · 최대 {_m['left']}판"
                       if _m.get('need') else f"마틴 {_m['k']}연패 쉼 · {_m['left']}판 남음 (끝나면 이어서)")
            elif ox.get('swap_now'):
                why = '채굴기 교체 중 · 이번 블록 신호 없음'
            elif (ox.get('daily_warmup_left') or 0) > 0:
                why = f"교체 직후 쉼 · {ox.get('daily_warmup_left')}{ox.get('daily_warmup_unit') or '번'} 남음"
            elif ox.get('shake_rest'):
                _fs = ox.get('flip_shake') or {}
                why = f"흔들림 쉼 · {_fs.get('left')}판 남음 (최근 {_fs.get('n')}판 전환 {_fs.get('count')}번)"
            elif ox.get('lose_fix') and cur.get('daily_mix'):
                why = f"{'퐁당' if ox.get('daily_mode') == 'pong' else '연패'} 분석기 · 리시버 고정"
            elif _shape_recv is not None and cur.get('daily_mix'):
                why = (f"모양 전환 · {ox['shape_switch']['n']}장 줄 → 정상" if not _shape_recv
                       else '모양 전환 · 줄 아님(퐁당·끊김) → 리시버')
            elif ox.get('recv_pong_rest'):
                why = f'리시버 · 긴 퐁당({_pk}장 번갈아)이라 쉼'
            elif ox.get('whip_rest'):
                _wrd = ox['whip_rest']
                why = f"엇박자 쉼 · 최근 {_wrd['n']}블록 방향 {_wrd['flips']}번 바뀜 (줄면 이어서)"
            elif ox.get('whip_cold'):
                _wcd = ox['whip_cold']
                why = f"엇박자 강화 쉼 · 최근 {_wcd['n']}번 중 {_wcd['wins']}번 성공 ({_wcd['k'] + 1}번 넘으면 이어서)"
            elif (ox.get('pong_zone') or {}).get('rest'):
                why = f"긴 교차 쉼 · {ox['pong_zone']['left']}블록 남음 (짧은 줄만 {ox['pong_zone']['n']}장+)"
            elif ox.get('time_rest'):
                _trd = ox['time_rest']
                why = f"시간 쉼 · {_trd['label']} ({_trd['left_min']}분 남음, 끝나면 이어서)"
            elif ox.get('long_line'):
                _lld = ox['long_line']
                why = (f"장줄 쉼 · {_lld['color']} {_lld['n']}장 줄 끝날 때까지" if _lld['kind'] == 'line'
                       else f"장줄 끝 · 교차 구간 쉼 {_lld['left']}장 남음")
            elif ox.get('line_guard'):
                _lgd = ox['line_guard']
                why = f"줄 역배팅 쉼 · {_lgd['color']} {_lgd['n']}줄 끝날 때까지"
            elif (ox.get('graph') or {}).get('applied') == 'rest' and not cur.get('daily_mix'):
                why = f"그래프 규칙 쉼 · {ox['graph'].get('rest')}"
            elif (ox.get('pyo') or {}).get('applied') == 'rest' and not cur.get('daily_mix'):
                why = f"표마왕 규칙 쉼 · {ox['pyo'].get('rest')}"
            elif ox.get('short_zone') and not cur.get('daily_mix'):
                why = ox['short_zone']['why']
            elif ox.get('daily_pong_wait'):
                why = f"퐁당 분석기 · 퐁당({_rules0.num('c_pong_k')}장 번갈아) 아니라 쉼"
            else:
                why = sentry.describe(rate, bool(rs.get('on')))
                if not why and not cur.get('daily_mix') and not (ss.get('chop_rest') and _chop):
                    why = mix_rest_why(cur, ox, bool(rs.get('on')))
                if ox.get('short_zone') and cur.get('daily_mix'):
                    why = ox['short_zone']['why'] + (f' · {why}' if why else '')
                _gg = ox.get('graph') or {}
                if _gg and cur.get('daily_mix') and not why:
                    why = f"그래프 규칙 · {_gg.get('why')}"
                _po = ox.get('pyo') or {}
                if _po and cur.get('daily_mix') and not why:
                    # 신호가 나가는 블록: 규칙이 무엇을 보고 이 방향(또는 조커 신호)인지 한 줄
                    why = (f"표마왕 규칙 · {_po.get('jk_why')}" if _po.get('applied') == 'jk'
                           else f"표마왕 규칙 · {'역' if _po.get('recv') else '정'}방향 ({_po.get('why')})")
            # 쉬는 구간(정상·리시버 둘 다 길게 지는 구간)이면 맨 앞에 경고
            try:
                from services.prediction.mood_alerts import chop_state
                chop, cn, cr = chop_state(ox)
                if chop:
                    why = (f"{'⛔ 쉬는 구간이라 쉼' if ss.get('chop_rest') else '⚠️ 쉬는 구간'} "
                           f"(정상 {cn}연패·리시버 {cr}연패)") + (f' · {why}' if why else '')
            except Exception:
                pass
            if ox.get('pong_zone') and not ox['pong_zone'].get('rest'):
                why = '⚠️ 긴 교차 주의' + (f' · {why}' if why else '')
            # [사용자 규칙] 수동 모드: 다른 규칙보다 마지막에 — 사용자가 누른 색만 종합 픽으로 (안 누르면 비움)
            from services.prediction import manual
            _man, _mcolor = manual.pick_for(nxt)
            ox['manual'] = {'on': _man, 'gid': nxt, 'color': _mcolor}
            if _man:
                cur['daily_mix'] = _mcolor
                why = (f"MANUAL · {str(nxt)[-3:]}회 {_mcolor} 선택됨" if _mcolor
                       else 'MANUAL · RED/BLACK 를 눌러야 걸려요') + (f' (분석: {why})' if why else '')
            # [2027-01-01 사용자] 쉼(교체 직후·장줄·시간·강화·구간대기 등)으로 비운 판은 걸지는 않고 OX판에만 흐리게 남긴다.
            #   마틴 쉼 가상 칸(daily_shadow)·수동 모드·픽 OFF·방금 교체된 판은 제외. 실제 신호(daily_mix)는 건드리지 않는다.
            cur['daily_ghost'] = (_ghost if (not cur.get('daily_mix') and not cur.get('daily_shadow') and not _man
                                             and not rs.get('pickoff') and not ox.get('swap_now')) else None)
            ox['pick_why'] = why
            cur['daily_recv_on'] = (bool(_shape_recv) if _shape_recv is not None else bool(rs.get('on'))) and not _man
            cur['daily_manual'] = _man
            cur['daily_pickoff'] = bool(rs.get('pickoff'))
            ox['receiver'] = dict(ox.get('receiver') or {}, on=bool(rs.get('on')), auto=bool(rs.get('auto')),
                                  stage=rs.get('stage'), pickoff=bool(rs.get('pickoff')))
        except Exception as e:
            print(f'[receiver] 자동 판단 오류: {e}')
        # [점검 2026-12-21] 자동배팅이 이 회차에 이미 걸었으면 그 뒤로는 픽을 안 바꾼다
        #   (걸고 나서 리시버를 끄는 등으로 픽이 바뀌면 화면 OX·사망 계산이 실제 배팅과 달라졌음 → 다음 회차부터 적용)
        try:
            from services import bet_log as _bl
            if nxt and _bl.placed(nxt):
                closed = True
                # [2026-12-31 사용자 "절대 안 되지"] 봇이 이미 걸었으면 '실제로 건 색'이 이 블록의 신호다.
                #   전엔 얼려 둔 신호(_live)를 먼저 썼는데, 봇이 누른 뒤 보고가 오기 전에 신호가 바뀌면 바뀐 색이 얼어서
                #   화면 기록·성적이 실제 채굴과 반대로 남았다 (12-28 15:24 봇 RUBY · 서버 기록 ONYX).
                cur['daily_mix'] = _bl.placed(nxt)
                try:
                    daily_live.pin(nxt, cur['daily_mix'])
                except Exception as e:
                    print(f'[placed] 고정 오류: {e}')
        except Exception as e:
            print(f'[placed] 오류: {e}')
        # [사용자 요청] 복사 분석기 (감시용 · 배팅엔 안 씀): 같은 길이 줄·같은 덩어리 반복을 잡아 픽과 결과를 기록
        try:
            from services.prediction import copy_watch
            ox['copy_watch'] = copy_watch.read(ox.get('acts') or '')
        except Exception as e:
            print(f'[copy_watch] 오류: {e}')
            ox['copy_watch'] = None
        if nxt and nxt not in set(ox.get('gids') or []):
            daily_live.freeze(nxt, cur, keys, closed=closed, close_at=close_at)
            # [사용자 요청] 회차마다 그림(분석기·조합·화살표·픽·쉼·배팅·결과)을 전부 남기고, 나쁜 그림은 따로 저장
            try:
                from services.prediction import pattern_log
                pattern_log.note(nxt, ox, cur, closed=closed)
            except Exception as e:
                print(f'[pattern_log] 오류: {e}')
        daily_live.apply(ox)
    except Exception as e:
        print(f'[daily_live] 오류: {e}')
    # 분석기 교체 기록 (얼마나 썼는지·그동안 결과·사망)
    try:
        from services.prediction import repick_log
        gl = ox.get('gids') or []
        repick_log.update(ox, daily_live.recv_shown(gl) if gl else {})
    except Exception as e:
        print(f'[repick_log] 오류: {e}')
    try:
        from services import remote_desk
        from services.prediction import mood_alerts
        mood_alerts.check(ox, remote_desk.public())
    except Exception as e:
        print(f'[mood_alerts] 오류: {e}')
    try:
        from services import bet_log
        bet_log.note_deaths(ox.get('daily_excluded'), nxt or 0)
    except Exception as e:
        print(f'[bet_log] 사망 기록 오류: {e}')


def _refresh(emit=False):
    """① 모바일용 가벼운 판을 먼저 만들어 바로 보내고 ② 전체 판(분석 표 등)은 그다음에 만든다."""
    lite, ox, lp = _lite_now()
    _send_lite(lite, force=emit)   # 새 블록이면 늘 보내고, 그 밖에 다시 계산해서 픽이 바뀌었으면 그때도 보냄
    if emit:
        if not FULL_SIDS:   # 전체 판 보는 화면이 없으면 건너뜀 (다음 요청 때 새로 만듦)
            with _cache_lock:
                _cache['full'] = None
            return None, lite
    p = payload(ox=ox)
    with _cache_lock:
        _cache['full'] = p
    if emit:
        socketio.emit('prediction', p, to='full')
    return p, lite


_build_lock = threading.RLock()


def cached(lite=False):
    """보관한 payload (없으면 지금 만듦). 시계 맞춤용 server_time 만 새로.
    [2026-12-24] 가벼운 판이 필요하면 가벼운 판만 만들고(무거운 전체 판은 안 만듦), 여러 접속이 한꺼번에 와도 한 번만 만든다
    (배포 직후 봇·모바일이 다시 접속할 때마다 전체 판을 새로 만들어 몇 분씩 느리던 문제)."""
    key = 'lite' if lite else 'full'
    with _cache_lock:
        p = _cache[key]
    if p is None:
        with _build_lock:
            with _cache_lock:
                p = _cache[key]
            if p is None:
                if lite:
                    p, _ox, _lp = _lite_now()
                else:
                    p, _lt = _refresh()
    return dict(p, server_time=time.time())


def _emit():
    _refresh(emit=True)


def _emit_fast():
    """[사용자 요청] 수동 버튼처럼 급한 것: 가벼운 판(모바일·자동배팅이 보는 픽)만 바로 만들어 보내고,
    무거운 전체 판(분석 표)은 뒤에서 만든다 → 누르자마자 반영."""
    import threading
    lite, ox, lp = _lite_now()
    _send_lite(lite, force=True)

    def _full():
        try:
            p = payload(ox=ox)
            with _cache_lock:
                _cache['full'] = p
            socketio.emit('prediction', p, to='full')
        except Exception as e:
            print(f'[emit_fast] 전체 판 오류: {e}')
    threading.Thread(target=_full, daemon=True).start()


def set_receiver_auto(on):
    """자동 리시버 켜기/끄기."""
    from services.prediction import receiver
    st = receiver.set_auto(on)
    try:
        from services import bet_log
        bet_log.add_event(f"자동 리시버 {'켬' if on else '끔'}", 0)
    except Exception as e:
        print(f'[receiver] 기록 오류: {e}')
    _emit()
    return st


def set_sentry(on=None, recv_stop=None, norm_stop=None):
    """승률감지 켜기/끄기, 멈춤 기준(%) 바꾸기."""
    from services.prediction import sentry
    from services import bet_log
    st = sentry.get()
    if recv_stop is not None or norm_stop is not None:
        st = sentry.set_levels(recv_stop, norm_stop)
        try:
            bet_log.add_event(f"승률감지 기준: 리시버 ON {round(st['recv_stop'] * 100)}% 넘으면 멈춤 · "
                              f"OFF {round(st['norm_stop'] * 100)}% 이하면 멈춤", 0)
        except Exception as e:
            print(f'[sentry] 기록 오류: {e}')
    if on is not None:
        st = sentry.set_on(on)
        try:
            bet_log.add_event(f"승률감지 {'켬' if on else '끔'}", 0)
        except Exception as e:
            print(f'[sentry] 기록 오류: {e}')
    _emit()
    return st


def set_repick(kind):
    """모바일 메뉴 버튼: 분석기 교체 (정상/연패/퐁당). 바로 다시 고르고 화면에 보낸다."""
    from services.prediction import daily_combo
    req = daily_combo.request_repick(kind)
    name = {'normal': '정상', 'lose': '연패', 'pong': '퐁당'}.get(req['kind'], '정상')
    try:
        from services import bet_log
        bet_log.add_event(f'모바일에서 {name} 분석기 교체', 0)
    except Exception as e:
        print(f'[repick] 기록 오류: {e}')
    _emit()
    return req


def set_repick_auto():
    """모바일 '추천대로 교체': 최근 흐름으로 종류를 정해 교체 (이유는 팝업에)."""
    from services.prediction import daily_combo, flow_report
    from services.prediction.mood_alerts import chop_state
    ox = dict(((cached(False) or {}).get('ox_panels')) or {})
    rep = flow_report.build(ox)
    from services.prediction.auto_swap import arrow_kind
    reco = arrow_kind(flow_report.recommend(rep, chop_state(ox)[0] if ox else False))
    req = daily_combo.request_repick(reco['kind'], reco=reco)
    name = {'normal': '정상', 'lose': '연패', 'pong': '퐁당'}.get(req['kind'], '정상')
    try:
        from services import bet_log
        bet_log.add_event(f"추천대로 교체: {name} 분석기 · 리시버 {reco['recv'].upper()} 권장 ({reco['why']})", 0)
    except Exception as e:
        print(f'[repick] 기록 오류: {e}')
    _emit()
    return req


def set_rules(patch=None, reset_section=None):
    """메뉴 > 규칙: 켜기/끄기 또는 기본값으로. 바뀐 것은 배팅 로그에 남긴다."""
    from services.prediction import rules
    changed = rules.reset(reset_section or None) if reset_section is not None else rules.set_rules(patch or {})
    if ('r_flip', True) in changed:   # 조합% 자동 전환을 켜면 기존 자동 리시버는 끔 (둘이 서로 바꾸지 않게)
        try:
            from services.prediction import receiver
            receiver.set_auto(False)
        except Exception as e:
            print(f'[rules] 자동 리시버 끄기 오류: {e}')
    try:
        from services import bet_log
        for k, v in changed:
            val = ('켬' if v else '끔') if isinstance(v, bool) else f'{v}{rules.NUM_SPEC[k][6]}'
            bet_log.add_event(f"규칙 변경: {rules.label(k)} {val}", 0)
    except Exception as e:
        print(f'[rules] 기록 오류: {e}')
    if changed:
        _emit()
    return {'rules': rules.public(), 'changed': len(changed)}


def set_manual(on, src=None):
    """수동 모드 켜기/끄기. src = 어디서 눌렀는지 (기록용)."""
    from services.prediction import manual
    st = manual.set_on(on)
    try:
        from services import bet_log
        bet_log.add_event(f"수동 모드 {'켬' if on else '끔'}" + (f" ({src})" if src else ''), 0)
    except Exception as e:
        print(f'[manual] 기록 오류: {e}')
    _emit_fast()
    return st


def manual_choose(color):
    """수동 모드: 지금 배팅할 회차(다음 회차)에 RED/BLACK 선택 (None = 취소)."""
    from services.prediction import manual
    nxt = None
    try:
        nxt = (tracker.payload_lite().get('next') or {}).get('gameID')
    except Exception:
        pass
    if not nxt:
        return {'ok': False, 'why': '회차를 모름'}
    st = manual.choose(nxt, color)
    try:
        from services import bet_log
        bet_log.add_event(f"수동 선택: {str(nxt)[-3:]}회 {color or '취소'}", nxt)
    except Exception as e:
        print(f'[manual] 기록 오류: {e}')
    _emit_fast()
    return dict(st, ok=True)


def set_chop_rest(on):
    """쉬는 구간 자동 쉼 켜기/끄기."""
    from services.prediction import sentry
    st = sentry.set_chop_rest(on)
    try:
        from services import bet_log
        bet_log.add_event(f"쉬는 구간 자동 쉼 {'켬' if on else '끔'}", 0)
    except Exception as e:
        print(f'[chop_rest] 기록 오류: {e}')
    _emit()
    return st


def release_pickoff():
    """교체완료: 픽 OFF 풀고 정상 종합으로 (자동 리시버는 다시 대기)."""
    from services.prediction import receiver
    nxt = None
    try:
        nxt = (tracker.payload_lite().get('next') or {}).get('gameID')
    except Exception:
        pass
    st = receiver.release((nxt or 1) - 1 if nxt else None)
    try:
        from services import bet_log
        bet_log.add_event('교체완료: 픽 다시 켬', nxt or 0)
    except Exception as e:
        print(f'[receiver] 기록 오류: {e}')
    _emit()
    return st


def set_receiver(on):
    """리시버 켜기/끄기 → 바로 새 픽을 다시 계산해 화면·배팅 컴퓨터에 보낸다."""
    from services.prediction import receiver
    nxt = None
    try:
        nxt = (tracker.payload_lite().get('next') or {}).get('gameID')
    except Exception:
        pass
    st = receiver.set_on(on, nxt)
    try:
        receiver.note_manual(nxt, on)   # [2027-01-01] 손으로 바꾼 자리 — 표마왕 규칙이 켜져 있어도 이 블록은 손으로 정한 방향이 먼저
    except Exception as e:
        print(f'[receiver] 손으로 바꾼 자리 기록 오류: {e}')
    # [사용자 요청] 연패·퐁당 분석기는 리시버가 자동 고정이라 버튼으로 못 끄던 문제:
    #   그 분석기일 땐 리시버 버튼이 '연패 분석기 리시버 고정'(r_lose_recv)도 같이 켜고 끈다 → 바로 정상 픽으로
    try:
        mode = (((cached(False) or {}).get('ox_panels')) or {}).get('daily_mode')
        if mode in ('lose', 'pong'):
            from services.prediction import rules as _rl
            if _rl.on('r_lose_recv') != bool(on):
                _rl.set_rules({'r_lose_recv': bool(on)})
    except Exception as e:
        print(f'[receiver] 연패 고정 전환 오류: {e}')
    try:
        from services import bet_log
        bet_log.add_event(f"리시버 {'ON' if on else 'OFF'}", nxt or 0)
    except Exception as e:
        print(f'[receiver] 기록 오류: {e}')
    _emit()
    return st


def research_now():
    """화면 버튼: 간격과 상관없이 지금 연구 세션 시작. → 시작 여부와 상태."""
    started = research.maybe_run(_state.cards_ascending(), on_update=_emit, force=True) if _state else False
    _emit()
    return {'started': started, 'status': research.status()}


def refresh_pick():
    """그림 메모가 바뀌면 다음 픽을 다시 계산해 화면에 보낸다."""
    if not _state:
        return
    try:
        tracker.sync(_state.cards_ascending())
    except Exception as e:
        print(f'[prediction] 메모 반영 오류: {e}')
    _emit()


TIMING = {'last': {}, 'slow': []}   # [2026-12-28] 블록마다 단계별 걸린 시간 (/api/timing) — "예측이 늦게 뜬다" 원인 찾기용


def _tick(marks, name, t0):
    now = time.perf_counter()
    marks[name] = round(now - t0, 3)
    return now


def _run(state):
    cards = state.cards_ascending()
    marks = {'gid': cards[-1]['gameID'] if cards else None, 'at': time.time(),
             'queue': round(time.time() - TIMING['woke_at'], 3) if TIMING.get('woke_at') else None}
    t0 = time.perf_counter(); t_start = t0
    try:
        tracker.sync(cards, fill_limit=20)   # [2026-12-25] 실시간 픽이 옛 회차 재계산에 막히지 않게
        t0 = _tick(marks, 'sync', t0)
        marks['sync_parts'] = dict(getattr(tracker, 'timing', {}) or {})
        research.refresh_live(cards)
        t0 = _tick(marks, 'research_live', t0)
    except Exception as e:
        print(f'[prediction] 예측 처리 오류: {e}')
        return
    _emit()
    t0 = _tick(marks, 'emit', t0)
    try:
        _run_rest(state, cards, marks)
    finally:
        _tick(marks, 'rest', t0)
        marks['total'] = round(time.perf_counter() - t_start, 3)
        TIMING['last'] = marks
        if marks['total'] >= 1.0:
            TIMING['slow'] = (TIMING['slow'] + [marks])[-30:]
            print(f"[prediction] 느린 블록 {marks}")


def _run_rest(state, cards, marks=None):
    marks = marks if marks is not None else {}
    t0 = time.perf_counter()
    busy = bool(research.status().get('busy'))
    if streak_gate.tick(busy=busy):
        # 연구가 멈춘 채로 문이 남아 있으면 바로 참여로 돌리고 픽을 다시 계산한다.
        try:
            tracker.sync(cards)
        except Exception as e:
            print(f'[prediction] 연구 중단 반영 오류: {e}')
        _emit()
    ctx = tracker.command_context()
    streak = ctx.get('streak') or 0
    nxt = (cards[-1]['gameID'] + 1) if cards else None
    if streak_gate.on_streak(streak, nxt):
        brief = streak_gate.pictures_brief(cards, streak=streak)
        started = research.maybe_run(cards, on_update=_emit, urgent=True, brief=brief)
        if not started and not research.status().get('busy'):
            # 시작도 못 했으면 연구중으로 묶지 말고 바로 배팅한다.
            streak_gate.abandon_research()
        try:
            tracker.sync(cards)
        except Exception as e:
            print(f'[prediction] 연패 쉼 반영 오류: {e}')
        _emit()
    t0 = _tick(marks, 'r_gate', t0)
    job = _job(len(cards))
    t0 = _tick(marks, 'r_job', t0)
    if job['name'] == '자리재배치':
        llm.maybe_request(cards, on_update=_emit)
    elif not streak_gate.needs_research():
        brief = job['why'] if job['name'] == '연구' else ''
        research.maybe_run(cards, on_update=_emit, brief=brief)
    t0 = _tick(marks, 'r_research', t0)
    recs = tracker.review_records()
    t0 = _tick(marks, 'r_records', t0)
    review.refresh(recs, cards, on_update=_emit)
    t0 = _tick(marks, 'r_review', t0)
    try:
        winrate.check(recs)
    except Exception as e:
        print(f'[prediction] 승률 감시 오류: {e}')
    _tick(marks, 'r_winrate', t0)


def _worker():
    while True:
        _wake.wait()
        _wake.clear()
        if _state is None:
            continue
        try:
            _run(_state)
        except Exception as e:
            print(f'[prediction] 백그라운드 오류: {e}')
        # 계산 중에 또 카드가 왔으면 한 번 더
        if _wake.is_set():
            continue


def _backfill_old(cards_snapshot):
    """시작 직후 가벼운 sync 다음에, 과거 회차 보정을 200개씩 백그라운드로 돌린다."""
    started = time.time()
    filled = 0
    while True:
        cards = _state.cards_ascending() if _state else cards_snapshot
        if not cards:
            break
        try:
            n = tracker.sync(cards, fill_limit=200)
            filled += n
        except Exception as e:
            print(f'[prediction] 과거 회차 보정 오류: {e}', flush=True)
            break
        if not tracker.fill_more():
            break
        time.sleep(0)
    print(f'[prediction] 과거 회차 보정 완료 ({filled}회차, {time.time() - started:.1f}초)',
          flush=True)


def attach(state):
    global _state, _worker_started, _backfill_started
    _state = state
    tracker.load()
    llm.seed(tracker.llm_answers())
    # 재시작 때 연구 문에 묶여 있으면 바로 풀어 배팅부터 한다.
    streak_gate.force_idle()
    started = time.time()
    cards = state.cards_ascending()
    # 첫 sync: 전체 카드로 옛 calc 스탬프 + 다음 픽만. 무거운 재계산(fill_limit=0)은 안 한다.
    # 최근 PREDICT_BACKFILL 창의 재계산은 아래 백그라운드가 200개씩 한다.
    tracker.sync(cards, fill_limit=0)
    review.refresh(tracker.review_records(), cards, on_update=_emit)
    print(f'[prediction] 준비 완료 ({time.time() - started:.1f}초)', flush=True)
    status = llm.status()
    print(f"[prediction] Cursor AI: {'켜짐' if status['enabled'] else '꺼짐 (' + status['reason'] + ')'}",
          flush=True)

    if not _backfill_started and cards:
        _backfill_started = True
        threading.Thread(target=_backfill_old, args=(list(cards),),
                         name='prediction-backfill', daemon=True).start()

    if not _worker_started:
        _worker_started = True
        threading.Thread(target=_worker, name='prediction-worker', daemon=True).start()

    def on_change(event, _payload):
        if event == 'cards_changed':
            TIMING['woke_at'] = time.time()
            _wake.set()

    state.subscribe(on_change)
