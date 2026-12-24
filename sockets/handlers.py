"""브라우저 Socket.IO 이벤트. 접속 즉시 전체 스냅샷을 보낸다."""
import time

from flask import request
from flask_socketio import emit, join_room

from services import bet_log, cash_ledger, remote_desk
from services.analysis import picture_notes
from services.prediction import service as prediction_service
from services.timing.event_offsets import calibration, with_events


def _snapshot(state):
    snap = state.snapshot()
    snap['picture_notes'] = {'notes': picture_notes.list_notes()}
    snap['cash_ledger'] = cash_ledger.report()
    return snap


def register(socketio, state):
    @socketio.on('connect')
    def on_connect(auth=None):
        lite = bool((auth or {}).get('lite')) if isinstance(auth, dict) else False
        join_room('lite' if lite else 'full')
        if not lite:   # [2026-12-24] 전체 판을 보는 화면이 없으면 무거운 전체 판 계산을 건너뛰려고 셈
            prediction_service.FULL_SIDS.add(request.sid)
        emit('prediction', prediction_service.cached(lite))
        emit('snapshot', _snapshot(state))
        emit('desk', remote_desk.public())

    @socketio.on('disconnect')
    def on_disconnect(*_a):
        prediction_service.FULL_SIDS.discard(request.sid)

    @socketio.on('desk_set')
    def on_desk_set(data=None):
        emit('desk', remote_desk.command(data or {}), broadcast=True)

    @socketio.on('bet_log')
    def on_bet_log(data=None):
        row = bet_log.add(data or {})
        if row:
            emit('bet_log', row, broadcast=True)
            if row.get('result'):   # [사용자 요청 2026-12-24] 6연속 실패부터 결과·보유·다음 금액 텔레그램
                try:
                    from services.prediction import mood_alerts
                    mood_alerts.boost_alert(row, remote_desk.public())
                except Exception as e:
                    print(f'[boost_alert] 오류: {e}')

    @socketio.on('bet_log_drop')
    def on_bet_log_drop(data=None):
        row_id = str((data or {}).get('id') or '')
        bet_log.remove(row_id)
        emit('bet_log_drop', {'id': row_id}, broadcast=True)

    @socketio.on('desk_report')
    def on_desk_report(data=None):
        before = (remote_desk.public() or {}).get('martinStep')
        out = remote_desk.report(data or {})
        emit('desk', out, broadcast=True)
        # [2026-12-24] 마틴 단계가 바뀌면(결과 뒤 봇이 알려 옴) 마틴 쉼 판단이 바뀔 수 있어 픽을 다시 보고, 바뀌었으면 봇에 보냄
        if (out or {}).get('martinStep') != before:
            prediction_service.refresh_lite()

    @socketio.on('request_snapshot')
    def on_request_snapshot(_data=None):
        lite = bool((_data or {}).get('lite')) if isinstance(_data, dict) else False
        emit('snapshot', _snapshot(state))
        emit('prediction', prediction_service.cached(lite))

    @socketio.on('calibrate_event')
    def on_calibrate(data=None):
        """data = {event: 'card_open'|'bet_start'|'bet_close', at: 브라우저가 서버 시계로 환산한 클릭 시각}."""
        data = data or {}
        at = data.get('at')
        click_at = at if isinstance(at, (int, float)) else time.time()
        event = data.get('event')
        sample = calibration.add_click(event, click_at, state.get_timing())
        emit('calibration_result', {'event': event, 'sample': sample, 'events': calibration.info(state.get_timing())})
        state.set_timing(with_events(state.get_timing(), calibration))

    @socketio.on('reset_calibration')
    def on_reset(data=None):
        calibration.reset((data or {}).get('event'))
        emit('calibration_result', {'event': None, 'sample': None, 'events': calibration.info(state.get_timing())})
        state.set_timing(with_events(state.get_timing(), calibration))
