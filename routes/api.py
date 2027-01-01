from flask import Blueprint, Response, jsonify, request

from services import bet_log, cash_ledger, practice
from services.analysis import picture_notes
from services.game_state import state
from services.prediction import service as prediction_service

bp = Blueprint('api', __name__)


def _no_store(data):
    resp = jsonify(data)
    resp.headers['Cache-Control'] = 'no-store'
    return resp


@bp.get('/api/bet-log')
def bet_log_list():
    if request.args.get('all') == '1':
        return _no_store({'rows': bet_log.all_rows()})
    try:   # [2026-12-30 사용자 "모바일 너무 느려"] 폰은 전체(7MB)가 아니라 최근 n줄만
        n = int(request.args.get('n') or 80)
    except ValueError:
        n = 80
    return _no_store({'rows': bet_log.recent(n)})


@bp.get('/api/session-curve')
def session_curve():
    """[사용자 요청] 손익 기록 한 판(시작~초기화)의 배팅별 누적 손익 → 그래프용.
    ?start=ms&end=ms (end 없으면 지금). 배팅 기록의 profit = 그 배팅 결과까지의 그 판 손익(입금·환전 반영 전)."""
    try:
        start = int(request.args.get('start') or 0)
        end = int(request.args.get('end') or 0) or 10 ** 15
    except ValueError:
        return _no_store({'ok': False, 'error': '시간이 잘못됐어요'})
    if not start:
        return _no_store({'ok': False, 'error': '이 판은 시작 시각 기록이 없어 그래프를 못 그려요'})
    pts = []
    for r in bet_log.all_rows():
        at = int(r.get('at') or 0)
        if not r.get('color') or not r.get('result') or not (start <= at <= end):
            continue
        pts.append({'t': at, 'profit': int(r.get('profit') or 0), 'delta': int(r.get('delta') or 0), 'amount': int(r.get('amount') or 0),
                    'win': r.get('color') == r.get('result'), 'step': int(r.get('step') or 0),
                    'color': r.get('color'), 'result': r.get('result'), 'gid': r.get('gameID')})
    pts.sort(key=lambda p: p['t'])
    return _no_store({'ok': True, 'points': pts})


@bp.get('/api/bet-log.txt')
def bet_log_file():
    body = bet_log.as_text()
    return Response(body, mimetype='text/plain; charset=utf-8', headers={
        'Content-Disposition': 'attachment; filename="bet-log.txt"',
        'Cache-Control': 'no-store',
    })


@bp.post('/api/bet-log/<row_id>')
def bet_log_edit(row_id):
    body = request.get_json(silent=True) or {}
    row = bet_log.edit(row_id, body)
    if not row:
        return _no_store({'ok': False})
    return _no_store({'ok': True, 'row': row})


@bp.delete('/api/bet-log/<row_id>')
def bet_log_delete(row_id):
    return _no_store(bet_log.remove(row_id))


@bp.get('/api/pick-lite')
def pick_lite():
    """[2026-12-29 사용자: 모바일 느림] 2초마다 확인하는 용도의 아주 작은 응답: 회차·지금 픽·이유만 (~1KB).
    모바일은 이게 달라졌을 때만 전체(/api/state?lite=1, ~380KB)를 다시 받는다."""
    import time as _t
    p = prediction_service.cached(True) or {}
    ox = p.get('ox_panels') or {}
    latest = state.latest_round()
    return _no_store({
        'server_time': _t.time(), 'latest_round': latest, 'next_round': (latest + 1) if latest else None,
        'next_gid': (p.get('next') or {}).get('gameID'), 'current': ox.get('current'),
        'pick_why': p.get('pick_why'), 'short_zone': (ox.get('short_zone') or {}).get('why') if ox.get('short_zone') else None,
        'hilo_live': ox.get('hilo_live'),
    })


@bp.get('/api/state')
def get_state():
    snap = state.snapshot()
    snap['picture_notes'] = {'notes': picture_notes.list_notes()}
    snap['cash_ledger'] = cash_ledger.report()
    snap['prediction'] = prediction_service.cached(request.args.get('lite') == '1')
    return _no_store(snap)


@bp.post('/api/receiver/auto')
def receiver_auto():
    data = request.get_json(silent=True) or {}
    return _no_store(prediction_service.set_receiver_auto(bool(data.get('on'))))


@bp.get('/api/daily-live-picks')
def daily_live_dump():
    """분석용(읽기 전용): 최근 n회차에 화면에 실제로 떴던(얼린) 조합 픽."""
    from services.prediction import daily_live
    try:
        n = max(1, min(3000, int(request.args.get('n', 1000))))
    except ValueError:
        n = 1000
    with daily_live._lock:
        gs = sorted(daily_live._live)[-n:]
        rows = {str(g): daily_live._live[g] for g in gs}
    return _no_store({'rows': rows})


@bp.post('/api/sentry')
def sentry_set():
    data = request.get_json(silent=True) or {}
    return _no_store(prediction_service.set_sentry(
        on=bool(data['on']) if 'on' in data else None,
        recv_stop=data.get('recv_stop'), norm_stop=data.get('norm_stop')))


@bp.get('/api/flow-report')
def flow_report():
    """현황 보고용(읽기 전용): 시간대별 정상·리시버 성적 + 지금 조합 상태."""
    from services.prediction import flow_report as fr
    ox = dict(((prediction_service.cached(False) or {}).get('ox_panels')) or {})
    lo = ((prediction_service.cached(True) or {}).get('ox_panels')) or {}
    for k in ('pick_why', 'sentry', 'receiver', 'daily_warmup_left'):
        if k in lo:
            ox[k] = lo[k]
    return _no_store(fr.build(ox))


@bp.post('/api/repick')
def repick_set():
    data = request.get_json(silent=True) or {}
    if data.get('kind') == 'auto':
        return _no_store(prediction_service.set_repick_auto())
    return _no_store(prediction_service.set_repick(str(data.get('kind') or 'normal')))


@bp.post('/api/rules')
def rules_set():
    """{rules: {키: true/false}} 또는 {reset: '섹션'|''(전부)}"""
    data = request.get_json(silent=True) or {}
    if 'reset' in data:
        return _no_store(prediction_service.set_rules(reset_section=str(data.get('reset') or '')))
    return _no_store(prediction_service.set_rules(patch=data.get('rules') or {}))


@bp.get('/api/flip-tune')
def flip_tune():
    """조합% 자동 전환 기준 분석 (읽기 전용): 최근 1000판으로 켜는·끄는 % 별 긴 연패 횟수."""
    from services.prediction import flip_tune as ft, rules
    ox = ((prediction_service.cached(False) or {}).get('ox_panels')) or {}
    return _no_store(ft.analyze(ox, rules.num('flip_on') / 100, rules.num('flip_off') / 100))


@bp.get('/api/patterns')
def patterns_get():
    """[사용자 요청] 모아 둔 '나쁜 그림'(둘 다 죽는 구간 · 화살표 왔다 갔다) 최근 n개."""
    from services.prediction import pattern_log
    return _no_store({'ok': True, 'events': pattern_log.events(request.args.get('n') or 50)})


@bp.post('/api/claude-report')
def claude_report_post():
    """[사용자 요청] Claude 예약 보고 → 텔레그램 (10분에 한 번 · 1,500자). 토큰은 응답에 안 넣는다."""
    from services import claude_report
    data = request.get_json(silent=True) or {}
    return _no_store(claude_report.send(data.get('text')))


@bp.get('/api/claude-report')
def claude_report_get():
    from services import claude_report
    return _no_store({'ok': True, 'rows': claude_report.recent(request.args.get('n', 20, type=int))})


@bp.get('/api/copy-watch')
def copy_watch_get():
    """[사용자 요청] 복사 분석기(감시용) 날짜별 적중: 전체·종류(same 같은 길이 줄 / chunk 덩어리)·줄 길이별."""
    from services.prediction import copy_watch, pattern_log
    return _no_store({'ok': True, 'days': copy_watch.stats(pattern_log.rounds(0, 20000))})


@bp.get('/api/prerun')
def prerun_get():
    """[사용자 요청 2026-12-23] 예비 채굴기 기록 (읽기 전용). ?since=회차&limit=N"""
    from services.prediction import prerun
    try:
        since = int(request.args.get('since') or 0)
    except ValueError:
        since = 0
    return _no_store({'ok': True, 'every': prerun.EVERY, 'life': prerun.LIFE,
                      'rows': prerun.rows(since, request.args.get('limit') or 20000)})


@bp.get('/api/combo-hist')
def combo_hist_get():
    """[2027-01-01 사용자] 모바일 조합 그래프를 눌렀을 때: 최근 n블록(기본 300)의 조합 % 흐름 + 채굴기 묶음별 성적."""
    from services.prediction import pattern_log
    return _no_store(dict(pattern_log.combo_long(request.args.get('n') or 300), ok=True))


@bp.get('/api/pattern-rounds')
def pattern_rounds_get():
    """회차별 그림 기록 (since 회차 이후). 긴 기간 다시 계산할 때 씀."""
    from services.prediction import pattern_log
    try:
        since = int(request.args.get('since') or 0)
    except ValueError:
        since = 0
    return _no_store({'ok': True, 'rows': pattern_log.rounds(since, request.args.get('limit') or 5000, request.args.get('until') or 0)})


@bp.get('/api/top-board')
def top_board_get():
    """상단 OX 한 줄 기록 (정상·리시버 합침, 실제 배팅 여부 포함). ?n=1000 까지."""
    ox = ((prediction_service.cached(False) or {}).get('ox_panels')) or {}
    try:
        n = int(request.args.get('n') or 1000)
    except ValueError:
        n = 1000
    try:
        return _no_store({'ok': True, 'board': prediction_service.top_board(ox, n)})
    except Exception as e:
        return _no_store({'ok': False, 'why': str(e)})


@bp.get('/api/option-reco')
def option_reco_get():
    """지금 상황에 맞춰 바꿔야 할 옵션만 (읽기 전용)."""
    from services.prediction import option_reco
    ox = ((prediction_service.cached(False) or {}).get('ox_panels')) or {}
    try:
        from services.prediction import line_mode
        return _no_store({'ok': True, 'changes': option_reco.build(ox),
                          'shape': line_mode.shape(ox.get('acts') or '', 30)})
    except Exception as e:
        return _no_store({'ok': False, 'why': str(e), 'changes': []})


@bp.post('/api/option-reco/apply')
def option_reco_apply():
    """'이렇게 셋팅' 버튼: 지금 다시 계산한 추천을 적용."""
    from services.prediction import option_reco
    ox = ((prediction_service.cached(False) or {}).get('ox_panels')) or {}
    done = option_reco.apply(option_reco.build(ox))
    try:
        from services import bet_log
        if done:
            bet_log.add_event('⚙️ 추천 옵션 적용: ' + ', '.join(f"{c['label']} {c['text']}" for c in done), 0)
    except Exception:
        pass
    return _no_store({'ok': True, 'done': done})


@bp.post('/api/manual')
def manual_set():
    """수동 모드: {on: true/false} 또는 {color: 'RED'|'BLACK'|null} (지금 회차 선택)."""
    data = request.get_json(silent=True) or {}
    if 'color' in data:
        c = data.get('color')
        return _no_store(prediction_service.manual_choose(c if c in ('RED', 'BLACK') else None))
    # [점검 2026-12-22] 수동이 저절로 켜진다는 제보 → 누가 켰는지(화면·기기) 기록에 남김
    ua = (request.headers.get('User-Agent') or '')
    dev = 'iPhone' if 'iPhone' in ua else 'Android' if 'Android' in ua else 'Windows' if 'Windows' in ua else 'Mac' if 'Mac' in ua else (ua[:20] or '알 수 없음')
    src = f"{data.get('from') or '버튼 정보 없음'} · {dev}"
    return _no_store(prediction_service.set_manual(bool(data.get('on')), src=src))


def _cash_entry(kind):
    """[사용자 규칙 2026-12-22] 입금·환전: {amount, at:'YYYY-MM-DDTHH:MM'(한국 시간, 안 주면 지금)}.
    장부에 그 시각으로 남기고, 그 시각이 든 판 손익에 반영 (환전은 손익에서 안 빼고, 입금은 이익으로 안 침)."""
    from datetime import datetime, timedelta, timezone
    from core.realtime import socketio
    from services import remote_desk
    data = request.get_json(silent=True) or {}
    try:
        amount = int(str(data.get('amount') or '0').replace(',', ''))
    except ValueError:
        amount = 0
    if amount <= 0:
        return _no_store({'ok': False, 'error': '금액을 적어 주세요'})
    at_s = None
    raw = str(data.get('at') or '').strip()
    if raw:
        try:
            dt = datetime.strptime(raw[:16], '%Y-%m-%dT%H:%M').replace(tzinfo=timezone(timedelta(hours=9)))
            at_s = dt.timestamp()
        except ValueError:
            return _no_store({'ok': False, 'error': '날짜·시간을 확인해 주세요'})
        if at_s > datetime.now().timestamp() + 60:
            return _no_store({'ok': False, 'error': '앞으로의 시간은 적을 수 없어요'})
    where, day = remote_desk.apply_cash(kind, amount, int(at_s * 1000) if at_s else None)
    name = '환전' if kind == 'out' else '입금'
    cash_ledger.add(kind, amount, name, at=at_s, applied=True)
    when = datetime.fromtimestamp(at_s or datetime.now().timestamp(), timezone(timedelta(hours=9))).strftime('%m-%d %H:%M')
    txt = {'live': '진행 중인 판 손익에 반영', 'session': f'{day} 그 판 손익에 반영', 'ledger': '판 사이 · 손익과 상관없음(장부에만)'}.get(where, '')
    try:
        bet_log.add_event(f"{name} {amount:,}원 · {when} ({txt})", 0)
    except Exception:
        pass
    socketio.emit('desk', remote_desk.public())
    return _no_store({'ok': True, 'where': where, 'day': day, 'amount': amount, 'text': txt})


@bp.post('/api/cashout')
def cashout():
    """손익 메뉴 '환전'."""
    return _cash_entry('out')


@bp.post('/api/deposit')
def deposit():
    """손익 메뉴 '입금'."""
    return _cash_entry('in')


@bp.get('/api/memos')
def memos_get():
    """[사용자 요청] 쪽지 보관함 (최신 먼저)."""
    from services import memo_log
    return _no_store({'ok': True, 'rows': memo_log.recent(request.args.get('n') or 50)})


@bp.post('/api/chop-rest')
def chop_rest_set():
    data = request.get_json(silent=True) or {}
    return _no_store(prediction_service.set_chop_rest(bool(data.get('on'))))


@bp.post('/api/receiver/release')
def receiver_release():
    return _no_store(prediction_service.release_pickoff())


@bp.post('/api/receiver')
def receiver_set():
    data = request.get_json(silent=True) or {}
    return _no_store(prediction_service.set_receiver(bool(data.get('on'))))


@bp.get('/api/daily-live')
def daily_live_audit():
    """종합 픽 기록 점검: 회차별로 픽이 언제 바뀌었는지, 마감·잠금 시각, 채점에 쓴 픽."""
    from services.prediction import daily_live
    return _no_store({'rows': daily_live.audit(request.args.get('n', 30, type=int))})


@bp.get('/api/cards')
def cards_dump():
    """[2026-12-29 연구용·읽기] 메모리에 있는 카드 전체(회차 오름차순): 회차·숫자·무늬·색·조커·hash·salt. ?limit=N (기본 20000)."""
    try:
        n = max(1, min(20000, int(request.args.get('limit') or 20000)))
    except ValueError:
        n = 20000
    rows = state.cards_ascending()[-n:]
    keys = ('gameID', 'number', 'suit_code', 'color', 'joker', 'hash', 'salt')
    return _no_store({'ok': True, 'rows': [{k: c.get(k) for k in keys} for c in rows]})


@bp.get('/api/prediction-history')
def prediction_history():
    """?before=회차(이 회차보다 이전) &limit=행 수 &live=1(실시간 예측만)."""
    return _no_store(prediction_service.history(
        before=request.args.get('before', type=int),
        limit=request.args.get('limit', type=int),
        live_only=request.args.get('live') == '1',
    ))


@bp.post('/api/research/run')
def research_run():
    return _no_store(prediction_service.research_now())


@bp.post('/api/picture-notes/lookup')
def picture_notes_lookup():
    body = request.get_json(silent=True) or {}
    return _no_store(picture_notes.lookup(state.cards_ascending(), body.get('text') or ''))


@bp.get('/api/picture-notes')
def picture_notes_list():
    return _no_store({'notes': picture_notes.list_notes()})


@bp.post('/api/picture-notes')
def picture_notes_save():
    body = request.get_json(silent=True) or {}
    out = picture_notes.save_note(body.get('text') or '', body.get('side') or '', body.get('why') or '')
    if out.get('ok'):
        prediction_service.refresh_pick()
    return _no_store(out)


@bp.delete('/api/picture-notes/<path:text>')
def picture_notes_delete(text):
    out = picture_notes.remove_note(text)
    if out.get('ok'):
        prediction_service.refresh_pick()
    return _no_store(out)


@bp.get('/api/cash-ledger')
def cash_ledger_get():
    return _no_store(cash_ledger.report())


@bp.post('/api/cash-ledger')
def cash_ledger_add():
    body = request.get_json(silent=True) or {}
    return _no_store(cash_ledger.add(body.get('kind'), body.get('amount'), body.get('memo') or ''))


def _parse_kst(raw):
    """'YYYY-MM-DDTHH:MM'(한국 시간) → 초. 비었으면 None, 틀리면 ValueError."""
    from datetime import datetime, timedelta, timezone
    raw = str(raw or '').strip()
    if not raw:
        return None
    dt = datetime.strptime(raw[:16], '%Y-%m-%dT%H:%M').replace(tzinfo=timezone(timedelta(hours=9)))
    return dt.timestamp()


@bp.put('/api/cash-ledger/<row_id>')
def cash_ledger_update(row_id):
    """[사용자 요청 2026-12-24] 입금·환전 고치기: {kind:'in'|'out', amount, at}. 예전 반영을 되돌리고 새 값으로 다시 반영."""
    import time as _t
    from core.realtime import socketio
    from services import remote_desk
    data = request.get_json(silent=True) or {}
    old = cash_ledger.get(row_id)
    if not old:
        return _no_store({'ok': False, 'error': '그 줄이 없습니다'})
    kind = 'out' if data.get('kind') == 'out' else 'in' if data.get('kind') == 'in' else old.get('kind')
    try:
        amount = int(str(data.get('amount') or '0').replace(',', ''))
    except ValueError:
        amount = 0
    if amount <= 0:
        return _no_store({'ok': False, 'error': '금액을 적어 주세요'})
    try:
        at_s = _parse_kst(data.get('at')) or float(old.get('at') or _t.time())
    except ValueError:
        return _no_store({'ok': False, 'error': '날짜·시간을 확인해 주세요'})
    if at_s > _t.time() + 60:
        return _no_store({'ok': False, 'error': '앞으로의 시간은 적을 수 없어요'})
    if cash_ledger.was_applied(old):
        remote_desk.unapply_cash(old.get('kind'), old.get('amount'), int(float(old.get('at') or 0) * 1000))
    where, day = remote_desk.apply_cash(kind, amount, int(at_s * 1000))
    out = cash_ledger.update(row_id, kind, amount, at_s)
    name = '환전' if kind == 'out' else '입금'
    try:
        bet_log.add_event(f"{name} 기록 고침 · {int(old.get('amount') or 0):,}원 → {amount:,}원", 0)
    except Exception:
        pass
    socketio.emit('desk', remote_desk.public())
    return _no_store({**out, 'where': where, 'day': day})


@bp.delete('/api/cash-ledger/<row_id>')
def cash_ledger_delete(row_id):
    """지우기: 판 손익에 반영했던 것도 되돌린다."""
    from core.realtime import socketio
    from services import remote_desk
    old = cash_ledger.get(row_id)
    if old and cash_ledger.was_applied(old):
        remote_desk.unapply_cash(old.get('kind'), old.get('amount'), int(float(old.get('at') or 0) * 1000))
    out = cash_ledger.remove(row_id)
    if old:
        try:
            bet_log.add_event(f"{'환전' if old.get('kind') == 'out' else '입금'} 기록 지움 · {int(old.get('amount') or 0):,}원", 0)
        except Exception:
            pass
        socketio.emit('desk', remote_desk.public())
    return _no_store(out)


@bp.get('/health')
def health():
    return jsonify({'ok': True})


# [사용자 요청 2026-12-28] 연습 모드 — 서버 연습 데스크 (돈 안 걸고 실제처럼)
@bp.get('/api/practice')
def practice_list():
    practice.ensure_defaults()
    live = practice.live_summary(request.args.get('lv') == 'all')
    if live.get('desk'):
        # [2026-12-29 사용자] 노란 박스에 '지금 신호'도: 다음 블록에 뭘 얼마나 걸지 / 왜 쉬는지
        try:
            p = prediction_service.cached(True) or {}
            live['signal'] = practice.live_signal((p.get('next') or {}).get('gameID'))
        except Exception as e:
            live['signal'] = {'desk': live['desk'], 'why': f'오류 {e}'}
    # [2027-01-01 사용자 "실전 연결기 위에 카드 15개 나오게"] 최근 카드 15장(최신이 맨 앞) — 숫자·무늬·색만 (해시·솔트는 안 보냄)
    try:
        from services.game_state import state as _gs
        live['cards'] = [{'gid': c.get('gameID'), 'label': c.get('label'), 'suit': c.get('suit'), 'color': c.get('color'),
                          'joker': bool(c.get('joker')), 'number': c.get('number')}
                         for c in reversed(_gs.cards_ascending()[-15:])]
    except Exception:
        live['cards'] = []
    return _no_store({'desks': practice.summary(), 'plans': practice.PLANS, 'presets': practice.presets(), 'live': live})


@bp.post('/api/practice/live')
def practice_live():
    """[2026-12-29 사용자] 실전 봇에 연결할 하이로우 데스크 고르기 ({name: '하이로우1.5만4단계'} · 빈 값이면 끊기)."""
    body = request.get_json(silent=True) or {}
    out = practice.set_live(body.get('name'), body.get('both'))
    if out.get('ok'):
        try:
            prediction_service.refresh_lite()
        except Exception:
            pass
    return _no_store(out)


@bp.post('/api/desk/action')
def desk_action():
    """[2026-12-29 사용자] 실전 카드 버튼: pause(지금 멈춤) · resume(재개) · begin(시작) · winStop(마틴 끝난 다음 정지 켬/끔).
    소켓 desk_set 과 같은 경로(remote_desk.command)라 봇이 바로 받는다."""
    from core.realtime import socketio
    from services import remote_desk
    body = request.get_json(silent=True) or {}
    action = body.get('action')
    if action not in ('pause', 'resume', 'begin', 'winStop'):
        return _no_store({'ok': False, 'error': 'action'}), 400
    payload = {'action': action}
    if action == 'winStop':
        payload['stopAfterWin'] = bool(body.get('stopAfterWin'))
    out = remote_desk.command(payload)
    socketio.emit('desk', out)
    return _no_store({'ok': True, 'running': out.get('running'), 'paused': out.get('paused'), 'stopAfterWin': out.get('stopAfterWin')})


@bp.get('/api/practice/<path:name>/rows')
def practice_rows(name):
    """[2026-12-30 사용자] 데스크 OX 전체 보기 — ?limit=N (기본 300)."""
    try:
        n = int(request.args.get('limit') or 300)
    except ValueError:
        n = 300
    rows = practice.desk_rows(name, n)
    keys = ('gid', 'kind', 'pick', 'actual', 'win', 'amount', 'delta', 'balance', 'step', 'down', 't', 'rate', 'prev', 'fav', 'rate_hi', 'rate_lo', 'hilo', 'lost', 'need',
            'dir', 'why')   # dir: 건 방향(r 역·n 정) · why: 쉰 이유 (kind 'rest' = 쉬느라 안 건 블록 — OX 에 흐린 칸)
    return _no_store({'ok': True, 'name': name, 'rows': [{k: r.get(k) for k in keys} for r in rows]})


@bp.post('/api/practice/<path:name>/clear-seq')
def practice_clear_seq(name):
    return _no_store(practice.clear_seq(name))


@bp.post('/api/practice/live/ctl')
def practice_live_ctl():
    """[2026-12-29 사용자] 실전 카드 버튼 = HL만 (봇 전체는 /api/desk/action)."""
    body = request.get_json(silent=True) or {}
    return _no_store(practice.live_ctl(body.get('action')))


@bp.post('/api/practice/live/cap')
def practice_live_cap():
    body = request.get_json(silent=True) or {}
    return _no_store(practice.set_live_cap(body.get('cap')))


@bp.post('/api/practice/live/reset')
def practice_live_reset():
    return _no_store(practice.live_reset())


@bp.post('/api/practice/live/unsent')
def practice_live_unsent():
    """[2026-12-31] 사이트에 실제로는 안 들어간 HL 판들을 못 걸음으로 바로잡기 (블록 번호 범위)."""
    body = request.get_json(silent=True) or {}
    return _no_store(practice.live_mark_unsent(body.get('from'), body.get('to'), body.get('note') or ''))


@bp.post('/api/practice/live/book')
def practice_live_book():
    """[2026-12-30 사용자] HL 수익 저장 — 지금 세션을 장부에 적고 집계 0부터."""
    body = request.get_json(silent=True) or {}
    return _no_store(practice.live_book(body.get('note') or ''))


@bp.post('/api/practice/live/goal')
def practice_live_goal():
    body = request.get_json(silent=True) or {}
    return _no_store(practice.live_goal(body.get('target'), body.get('limit')))


@bp.post('/api/hilo-bet')
def hilo_bet_log():
    """봇이 하이로우에 실제로 건 기록 (색 채굴 기록과 섞이지 않게 따로)."""
    row = practice.live_log(request.get_json(silent=True) or {})
    return _no_store({'ok': bool(row), 'row': row})


@bp.post('/api/practice')
def practice_create():
    body = request.get_json(silent=True) or {}
    return _no_store(practice.create(body.get('name'), body.get('start', 100), body.get('plan', 'home'), body.get('note', ''), body.get('preset', 'server')))


@bp.get('/api/practice/presets')
def practice_presets():
    return _no_store({'presets': practice.presets()})


@bp.post('/api/practice/reset-all')
def practice_reset_all():
    return _no_store(practice.reset_all())


@bp.post('/api/practice/run-all')
def practice_run_all():
    body = request.get_json(silent=True) or {}
    return _no_store(practice.run_all(body.get('on', True)))


@bp.post('/api/practice/<path:name>/reset')
def practice_reset(name):
    body = request.get_json(silent=True) or {}
    return _no_store(practice.reset(name, body.get('start'), body.get('plan')))


@bp.post('/api/practice/<path:name>/run')
def practice_run(name):
    body = request.get_json(silent=True) or {}
    return _no_store(practice.run(name, body.get('on', True)))


@bp.delete('/api/practice/<path:name>')
def practice_delete(name):
    return _no_store(practice.remove(name))


@bp.get('/api/daily-pool')
def daily_pool():
    """분석용(읽기 전용): 마지막 채굴기 고르기 때 후보 상위 60개 (최고 연패·4연패+%·고른 것)."""
    from services.prediction import daily_combo
    return _no_store(dict(daily_combo.LAST_POOL))


@bp.get('/api/timing')
def timing():
    """분석용(읽기 전용): 블록마다 예측 단계별 걸린 시간 (마지막 + 1초 넘은 것 30개)."""
    from services.prediction import service as _ps
    return _no_store(dict(_ps.TIMING))
