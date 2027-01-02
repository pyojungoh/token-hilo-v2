"""폰 메뉴가 보낸 시작·금액. 게임이 켜진 컴퓨터가 이 말을 받아서 배팅한다."""
import json
import os
import threading
import time
from datetime import datetime, timedelta, timezone

from config import DESK_FILE

_lock = threading.Lock()
_state = None
_book_guard = None

_COMMANDS = (
    'pickKey', 'betMode', 'betAmount', 'stopWin', 'stopLose',
    'streakStopOn', 'streakStopN', 'winKeepOn', 'bookStart', 'running', 'paused',
)
_ACTIONS = {
    'begin': {'running': True, 'paused': False},
    'resume': {'running': True, 'paused': False},
    'pause': {'running': False, 'paused': True},
    'reset': {'running': False, 'paused': False},
    'takeover': {},   # [2026-12-28] 다른 컴퓨터가 이어받음 (상태는 그대로, 활성 컴퓨터만 바뀜)
    'martinReset': {},
}


def _blank():
    return {
        'pickKey': 'daily_mix',
        'betMode': 'fixed',
        'betAmount': 10000,
        'stopWin': 0,
        'stopLose': 0,
        'streakStopOn': False,
        'streakStopN': 4,
        'winKeepOn': False,   # [2027-01-02 사용자] 2연승 이상 뒤 첫 실패는 부스트를 안 올림
        'bookStart': 0,
        'running': False,
        'paused': False,
        'stopAfterWin': False,
        'action': '',
        'actionId': 0,
        'betState': '',
        'sessionProfit': 0,
        'hlProfit': 0,         # [2026-12-29] HL 만의 세션 수익 (색 sessionProfit 과 분리)
        'sessionWagered': 0,
        'martinStep': 0,
        'bettingNow': False,
        'color': None,
        'gameID': None,
        'label': '',
        'computerAt': 0,
        'nowBet': '',
        'nextBet': '',
        'sessionStartedAt': 0,
        'sessionPausedAt': 0,
        'sessionStart': None,
        'sessionCashout': 0,   # 이번 판 동안 환전한 돈 (손익에서 마이너스로 안 치게 다시 더함)
        'sessionDeposit': 0,   # [사용자 규칙] 이번 판 동안 입금한 돈 (손익에서 이익으로 안 치게 뺌)
        'tableMoney': None,
        'stopTimerOn': False,
        'stopTimerMin': 60,
        'martinCustom': False,
        'martinBookId': '',
        'martinPlan': [],
        'martinBooks': [],
        'martinBooksSet': False,
        'sessions': [],
        'sessionsSet': False,
        'telegramToken': '',
        'telegramChat': '',
        'telegramGoal': True,
        'telegramMiss': True,
        'telegramEmergency': True,
        'telegramSet': False,
        'memos': [],
        # [사용자 요청 2026-12-28] 한 번에 한 컴퓨터만 채굴: 활성 컴퓨터(아이디·이름·마지막 보고 시각)
        'activeComputer': '',
        'activeName': '',
        'activeAt': 0,
    }


def _load():
    global _state
    if _state is not None:
        return
    _state = _blank()
    try:
        with open(DESK_FILE, encoding='utf-8') as f:
            saved = json.load(f)
        if isinstance(saved, dict):
            _state.update({k: saved[k] for k in _state if k in saved})
    except (OSError, json.JSONDecodeError):
        pass


def _save():
    os.makedirs(os.path.dirname(DESK_FILE), exist_ok=True)
    tmp = DESK_FILE + '.tmp'
    with open(tmp, 'w', encoding='utf-8') as f:
        json.dump(_state, f, ensure_ascii=False)
    os.replace(tmp, DESK_FILE)


def force_reload():
    global _state, _book_guard
    with _lock:
        _state = None
        _book_guard = None
        _load()


def raw_state():
    """상태 사본 (HL 몫 계산 없이) — practice 가 되부를 때 씀."""
    with _lock:
        _load()
        return dict(_state)


def _hl_share_now():
    try:
        from services import practice as _pr
        return int(_pr.hl_pl_since(int(_state.get('sessionStartedAt') or 0), pending=True) or 0) if (_state.get('running') or _state.get('paused') or int(_state.get('sessionStartedAt') or 0)) else 0
    except Exception:
        return 0


def _reanchor_start(out):
    """[2027-01-01 사용자 "RB 메뉴 실시간 수익이 RB 만 계산되는 게 아닌 것 같아"]
    색 판을 시작(begin)할 때 '시작할 때 보유'를 그 순간 서버가 알던 보유로 찍는데, 그 값이 HL 이 움직이기 전 옛 값일 때가 있었다
    (09:18 시작: 141.68C 로 찍힘 · 실제 131.43C → 색은 +0.47C 인데 손익 칸은 −9.78C. 차이 10.25C = 09:02~09:17 HL 네 판).
    → 시작하고 90초 안이고, 색을 한 판도 안 걸었고 지금 걸어 둔 색도 없는 동안에는, 새 보유가 올 때마다 시작 보유를 '지금 보유 − 그 뒤 HL 몫'으로 다시 맞춘다.
    색을 한 판이라도 걸면 그때부터는 안 건드린다. remote_desk 잠금 밖에서 부를 것."""
    try:
        started = int(out.get('sessionStartedAt') or 0)
        if not started or not (0 <= time.time() * 1000 - started <= 90000):
            return   # 시작하고 90초 안에서만 (그 뒤에는 보유가 바뀐 게 색 때문일 수 있어 안 건드림)
        if int(out.get('sessionWagered') or 0) or int(out.get('sessionProfit') or 0) or out.get('bettingNow'):
            return
        if str(out.get('nowBet') or '') not in ('', '없음'):
            return
        money = out.get('tableMoney')
        if not isinstance(money, int) or money < 0:
            return
        want = money + int(out.get('sessionCashout') or 0) - int(out.get('sessionDeposit') or 0) - int(out.get('hlShare') or 0)
        if want < 0 or out.get('sessionStart') == want:
            return
        with _lock:
            if (int(_state.get('sessionStartedAt') or 0) == int(out.get('sessionStartedAt') or 0)
                    and not int(_state.get('sessionWagered') or 0) and not int(_state.get('sessionProfit') or 0)
                    and not _state.get('bettingNow') and _state.get('tableMoney') == money):
                _state['sessionStart'] = want
                out['sessionStart'] = want
                _save()
    except Exception as e:
        print(f'[remote_desk] 시작 보유 다시 맞추기 오류: {e}')


def _pub(out):
    """방송용 상태: hlShare(색 판 시작 뒤 HL 이 움직인 돈)를 붙인다. remote_desk 잠금 밖에서 부를 것(practice 잠금을 씀)."""
    out['hlShare'] = _hl_share_now()
    _reanchor_start(out)
    return out


def public():
    with _lock:
        _load()
        out = dict(_state)
    out['hlShare'] = _hl_share_now()   # [2026-12-29] 색 판 시작 뒤 HL 이 움직인 돈 — 화면·장부가 색 손익에서 뺀다
    return out




def _whole(value, low, high):
    try:
        n = int(value)
    except (TypeError, ValueError):
        return None
    if n < low or n > high:
        return None
    return n


def _plan(value):
    raw = value if isinstance(value, list) else []
    plan = []
    for i in range(10):
        n = _whole(raw[i], 0, 50000000) if i < len(raw) else 0
        plan.append(n if n and n >= 5000 else 0)
    return plan


SESSIONS_KEEP = 3000   # 손익 판 기록 보관 수 (예전 120 → 일별·전체 합산용으로 늘림)


def _sessions(value):
    out = []
    for item in value[-SESSIONS_KEEP:]:
        if not isinstance(item, dict):
            continue
        date = str(item.get('date') or '')[:10]
        if len(date) != 10 or date[4] != '-' or date[7] != '-':
            continue
        start = _whole(item.get('start'), 0, 1000000000)
        profit = _whole(item.get('profit'), -1000000000, 1000000000)
        wagered = _whole(item.get('wagered'), 0, 1000000000) or 0
        end = _whole(item.get('end'), -1000000000, 1000000000)
        if profit is None:
            continue
        out.append({
            'date': date,
            'start': start,
            'profit': profit,
            'wagered': wagered,
            'end': (0 if start is None else start) + profit if end is None else end,
            'elapsed': _whole(item.get('elapsed'), 0, 10 ** 12) or 0,
            'hit50': _whole(item.get('hit50'), 0, 10 ** 12) or 0,
            'hit100': _whole(item.get('hit100'), 0, 10 ** 12) or 0,
            'open': bool(item.get('open')),
            # 일별 정리용: 시작·끝 시각(ms), 그 판의 배팅 횟수·승·패·최장 연패
            'startedAt': _whole(item.get('startedAt'), 0, 10 ** 14) or 0,
            'endedAt': _whole(item.get('endedAt'), 0, 10 ** 14) or 0,
            'bets': _whole(item.get('bets'), 0, 10 ** 6) or 0,
            'wins': _whole(item.get('wins'), 0, 10 ** 6) or 0,
            'losses': _whole(item.get('losses'), 0, 10 ** 6) or 0,
            'maxLose': _whole(item.get('maxLose'), 0, 10 ** 6) or 0,
            'cashout': _whole(item.get('cashout'), 0, 10 ** 12) or 0,
            'deposit': _whole(item.get('deposit'), 0, 10 ** 12) or 0,
        })
    return out


_EXTRA = ('startedAt', 'endedAt', 'bets', 'wins', 'losses', 'maxLose', 'cashout', 'deposit')


def _keep_extra(incoming, old_rows):
    """게임 컴퓨터가 보낸 손익 목록엔 새 칸(시각·배팅 횟수)이 없을 수 있어, 같은 판이면 서버 값을 이어 붙인다."""
    idx = {}
    for row in old_rows or []:
        idx.setdefault((row.get('date'), row.get('start'), row.get('end'), row.get('profit')), row)
    for row in incoming:
        old = idx.get((row.get('date'), row.get('start'), row.get('end'), row.get('profit')))
        if not old:
            continue
        for k in _EXTRA:
            if not row.get(k) and old.get(k):
                row[k] = old[k]
    return incoming


def _bet_stats(started_ms, end_ms):
    """배팅 기록에서 그 판 시간 안의 배팅: (횟수, 승, 패, 최장 연패)."""
    try:
        from services import bet_log
        rows = bet_log.all_rows()
    except Exception:
        return 0, 0, 0, 0
    picked = []
    for r in rows:
        at = int(r.get('at') or 0)
        if at and at < 10 ** 12:
            at *= 1000   # 초 단위로 온 기록
        if not at or at < started_ms or at > end_ms + 60000 or not r.get('result') or r.get('kind') == 'event':
            continue
        picked.append((at, r.get('result') == r.get('color')))
    picked.sort()
    wins = sum(1 for _a, w in picked if w)
    cur = mx = 0
    for _a, w in picked:
        cur = 0 if w else cur + 1
        mx = max(mx, cur)
    return len(picked), wins, len(picked) - wins, mx


def _memos(value):
    out = []
    for item in value[:5]:
        if not isinstance(item, dict):
            continue
        row = {
            'title': str(item.get('title') or '쪽지')[:40],
            'body': str(item.get('body') or '')[:400],
            'at': str(item.get('at') or '')[:40],
        }
        if item.get('kind'):
            row['kind'] = str(item.get('kind'))[:20]
        out.append(row)
    return out


def _books(value):
    out = []
    for item in value[:30]:
        if not isinstance(item, dict):
            continue
        name = str(item.get('name') or '').strip()[:20]
        bid = str(item.get('id') or '').strip()[:40]
        token = bid.replace('-', '').replace('_', '')
        if not name or not bid or not token.isalnum():
            continue
        out.append({'id': bid, 'name': name, 'plan': _plan(item.get('plan'))})
    return out


def _same_close(rows, guard):
    for row in rows or []:
        if row.get('open'):
            continue
        if row.get('start') == guard.get('start') and row.get('end') == guard.get('end') and row.get('profit') == guard.get('profit'):
            return True
    return False


def _finish_book(save_book):
    """초기화 때 손익은 시작할 때 보유와 지금 보유만으로 닫는다. 충전금액과 배팅 합은 쓰지 않는다."""
    global _book_guard
    save = True if save_book is None else bool(save_book)
    rows = [row for row in (_state.get('sessions') or []) if not row.get('open')]
    started = int(_state.get('sessionStartedAt') or 0)
    _book_guard = None
    if not save or not started:
        _state['sessions'] = rows
        if rows or _state.get('sessionsSet'):
            _state['sessionsSet'] = True
        return
    start = _state.get('sessionStart')
    money = _state.get('tableMoney')
    start_n = start if isinstance(start, int) else None
    money_n = money if isinstance(money, int) else None
    if start_n is None or money_n is None:
        _state['sessions'] = rows
        if rows or _state.get('sessionsSet'):
            _state['sessionsSet'] = True
        return
    end = money_n
    # [사용자 규칙] 판 도중 환전한 돈은 잃은 게 아니므로 손익에 다시 더한다
    cashout = max(0, int(_state.get('sessionCashout') or 0))
    deposit = max(0, int(_state.get('sessionDeposit') or 0))   # 판 도중 입금한 돈은 번 게 아니므로 뺀다
    profit = end - start_n + cashout - deposit - _hl_share_now()   # [2026-12-29] HL 이 같은 보유금으로 번/잃은 돈(서버 HL 기록)은 색 손익에서 뺀다
    paused = int(_state.get('sessionPausedAt') or 0)
    end_at = paused if paused > started else int(time.time() * 1000)
    # 하루 기준 = 판을 시작한 날 (한국 시간, 자정)
    day = datetime.fromtimestamp(started / 1000, timezone(timedelta(hours=9))).strftime('%Y-%m-%d')
    nb, nw, nl, nmx = _bet_stats(started, end_at)
    rows.append({
        'date': day,
        'start': max(0, start_n),
        'profit': profit,
        'wagered': max(0, int(_state.get('sessionWagered') or 0)),
        'end': end,
        'elapsed': max(0, end_at - started),
        'hit50': 0,
        'hit100': 0,
        'open': False,
        'startedAt': started,
        'endedAt': end_at,
        'bets': nb,
        'wins': nw,
        'losses': nl,
        'maxLose': nmx,
        'cashout': cashout,
        'deposit': deposit,
    })
    _state['sessions'] = rows[-SESSIONS_KEEP:]
    _state['sessionsSet'] = True
    _book_guard = dict(_state['sessions'][-1])


def command(data):
    """폰이나 컴퓨터 메뉴가 바꾼 설정. action 이 있으면 한 번만 올라간다."""
    data = data if isinstance(data, dict) else {}
    with _lock:
        _load()
        if data.get('pickKey'):
            key = str(data['pickKey'])[:40]
            if key.replace('_', '').isalnum():
                _state['pickKey'] = key
        if data.get('betMode') in ('fixed', 'martin'):
            _state['betMode'] = data['betMode']
        amount = _whole(data.get('betAmount'), 5000, 50000000) if 'betAmount' in data else None
        if amount is not None:
            _state['betAmount'] = amount
        for key, high in (('stopWin', 1000000000), ('stopLose', 1000000000), ('bookStart', 1000000000)):
            if key in data:
                n = _whole(data.get(key), 0, high)
                if n is not None:
                    _state[key] = n
        if 'streakStopN' in data:
            n = _whole(data.get('streakStopN'), 1, 30)
            if n is not None:
                _state['streakStopN'] = n
        if 'streakStopOn' in data:
            _state['streakStopOn'] = bool(data.get('streakStopOn'))
        if 'winKeepOn' in data:
            _state['winKeepOn'] = bool(data.get('winKeepOn'))
        if 'stopTimerOn' in data:
            _state['stopTimerOn'] = bool(data.get('stopTimerOn'))
        if 'stopTimerMin' in data:
            n = _whole(data.get('stopTimerMin'), 1, 10080)
            if n is not None:
                _state['stopTimerMin'] = n
        if 'martinCustom' in data:
            _state['martinCustom'] = bool(data.get('martinCustom'))
        if 'martinBookId' in data:
            _state['martinBookId'] = str(data.get('martinBookId') or '')[:40]
        if isinstance(data.get('martinPlan'), list):
            _state['martinPlan'] = _plan(data.get('martinPlan'))
        if isinstance(data.get('martinBooks'), list):
            _state['martinBooks'] = _books(data.get('martinBooks'))
            _state['martinBooksSet'] = True
        if isinstance(data.get('sessions'), list):
            incoming = _sessions(data.get('sessions'))
            # 컴퓨터가 예전 시작 금액으로 방금 닫은 손익을 덮지 않게 한다.
            if _book_guard and data.get('deskActionId') is not None and not _same_close(incoming, _book_guard):
                incoming = None
            if incoming is not None:
                incoming = _keep_extra(incoming, _state.get('sessions'))
                _state['sessions'] = incoming
                _state['sessionsSet'] = True
                if _book_guard and _same_close(incoming, _book_guard):
                    globals()['_book_guard'] = None
        if 'telegramToken' in data:
            _state['telegramToken'] = str(data.get('telegramToken') or '').strip()[:120]
            _state['telegramSet'] = True
        if 'telegramChat' in data:
            _state['telegramChat'] = str(data.get('telegramChat') or '').strip()[:32]
            _state['telegramSet'] = True
        for key in ('telegramGoal', 'telegramMiss', 'telegramEmergency'):
            if key in data:
                _state[key] = bool(data.get(key))
                _state['telegramSet'] = True
        # 컴퓨터가 예전에 읽어 둔 멈춤을 나중에 보내면, 폰에서 누른 시작을 끄지 않는다.
        if 'deskActionId' in data and ('running' in data or 'paused' in data):
            sent = _whole(data.get('deskActionId'), 0, 10 ** 15)
            if sent is not None and sent >= int(_state.get('actionId') or 0):
                if 'running' in data:
                    _state['running'] = bool(data.get('running'))
                if 'paused' in data:
                    _state['paused'] = bool(data.get('paused'))
        if data.get('action') == 'winStop':
            _state['stopAfterWin'] = bool(data.get('stopAfterWin'))
            try:
                from services import practice as _pr   # [2026-12-29 사용자] HL만 모드면 'STOP ON WIN' = HL 회수 끝나면 정지
                _pr.mirror_winstop(bool(data.get('stopAfterWin')))
            except Exception:
                pass
        elif 'stopAfterWin' in data and 'deskActionId' in data:
            sent = _whole(data.get('deskActionId'), 0, 10 ** 15)
            if sent is not None and sent >= int(_state.get('actionId') or 0):
                _state['stopAfterWin'] = bool(data.get('stopAfterWin'))
        tk = data.get('takeover')
        if isinstance(tk, dict) and str(tk.get('id') or '').strip():
            # [사용자 요청 2026-12-28] "여기서 이어받기": 이 컴퓨터를 활성으로. 진행 상태(부스트 단계·이번 판)는 서버 값 그대로 넘겨준다.
            _state['activeComputer'] = str(tk.get('id'))[:40]
            _state['activeName'] = str(tk.get('name') or '')[:30]
            _state['activeAt'] = time.time()
            data = dict(data, action='takeover')
        action = data.get('action') if data.get('action') in _ACTIONS else ''
        live = bool(_state.get('running') or _state.get('paused') or int(_state.get('sessionStartedAt') or 0))
        frozen = isinstance(_state.get('sessionStart'), int)
        if 'sessionStart' in data and data.get('action') != 'reset':
            if data.get('sessionStart') is None:
                started = _whole(data.get('sessionStartedAt'), 0, 10 ** 15)
                if started == 0 and data.get('running') is False and not live:
                    _state['sessionStart'] = None
            elif not (live and frozen):
                n = _whole(data.get('sessionStart'), 0, 10 ** 15)
                bets = int(_state.get('sessionWagered') or 0) or int(_state.get('sessionProfit') or 0)
                if n is not None and (not live or not bets):
                    _state['sessionStart'] = n
        if action == 'begin':
            money = _state.get('tableMoney')
            _state['sessionStart'] = money if isinstance(money, int) and money >= 0 else None
            _state['sessionStartedAt'] = int(time.time() * 1000)
            _state['sessionPausedAt'] = 0
            _state['sessionCashout'] = 0
            _state['sessionDeposit'] = 0
        elif action == 'reset':
            _finish_book(data.get('saveBook'))
            _state['sessionCashout'] = 0
            _state['sessionDeposit'] = 0
            _state['sessionStart'] = None
            _state['sessionStartedAt'] = 0
            _state['sessionPausedAt'] = 0
            _state['resetAt'] = int(time.time() * 1000)   # [2026-12-25] 이 시각보다 옛날 판 시작 시각은 다시 받지 않음
            _state['martinStep'] = 0   # [2026-12-31 사용자] 초기화하면 '부스트 중'도 바로 풀린다 (자동 교체 미룸·부스트 대기가 봇 보고를 기다리지 않게)
        elif action == 'martinReset':
            _state['martinStep'] = 0
        if action:
            _state.update(_ACTIONS[action])
            if action in ('begin', 'pause', 'reset'):
                _state['stopAfterWin'] = False
            _state['action'] = action
            _state['actionId'] = int(_state.get('actionId') or 0) + 1
        elif data.get('action') == 'winStop':
            _state['action'] = 'winStop'
            _state['actionId'] = int(_state.get('actionId') or 0) + 1
        _save()
        out = dict(_state)
    return _pub(out)   # [2026-12-30] 명령 뒤 상태도 hlShare 를 붙여 보냄 — 안 붙이면 폰 손익이 보유−시작(HL 포함)으로 튐


def add_cashout(amount, apply_last=False):
    """[사용자 규칙] 손익 메뉴 '환전': 판이 진행 중이면 이번 판 환전액에 더하고(초기화 때 손익에 더해짐),
    판이 없을 땐 apply_last(방금 끝난 판 도중에 환전함)일 때만 마지막 판 손익에 더한다.
    판 사이에 환전한 건 손익과 상관없으니 장부에만 남긴다. → (어디에 넣었나, 지금 상태)"""
    amount = _whole(amount, 1, 10 ** 12)
    if not amount:
        return None, None
    with _lock:
        _load()
        if int(_state.get('sessionStartedAt') or 0):
            _state['sessionCashout'] = int(_state.get('sessionCashout') or 0) + amount
            where = 'live'
        elif not apply_last:
            return 'ledger', dict(_state)
        else:
            rows = [r for r in (_state.get('sessions') or []) if not r.get('open')]
            if not rows:
                return 'none', dict(_state)
            last = rows[-1]
            last['cashout'] = int(last.get('cashout') or 0) + amount
            last['profit'] = int(last.get('profit') or 0) + amount
            where = 'last'
        _save()
        return where, dict(_state)


def apply_cash(kind, amount, at_ms=None):
    """[사용자 규칙 2026-12-22] 입금·환전을 적은 날짜·시간 기준으로 그 판 손익에 넣는다.
    - 지금 진행 중인 판(시작 시각 이후)이면 이번 판 입금/환전에 더함 (초기화 때 손익에 반영)
    - 끝난 판의 시작~끝 사이 시각이면 그 판 손익을 바로 고침 (환전 +, 입금 -)
    - 판 사이 시각이면 손익과 상관없으니 장부에만 (그날 입출금 줄에는 나옴)
    → (어디에: 'live'|'session'|'ledger', 그 판 날짜)"""
    amount = _whole(amount, 1, 10 ** 12)
    if not amount or kind not in ('in', 'out'):
        return None, None
    now = int(time.time() * 1000)
    at_ms = int(at_ms or now)
    with _lock:
        _load()
        started = int(_state.get('sessionStartedAt') or 0)
        if started and at_ms >= started:
            key = 'sessionCashout' if kind == 'out' else 'sessionDeposit'
            _state[key] = int(_state.get(key) or 0) + amount
            _save()
            return 'live', None
        hit = None
        for r in _state.get('sessions') or []:
            if r.get('open'):
                continue
            st, en = int(r.get('startedAt') or 0), int(r.get('endedAt') or 0)
            if st and en and st <= at_ms <= en:
                hit = r
        if hit is None:
            return 'ledger', None
        if kind == 'out':
            hit['cashout'] = int(hit.get('cashout') or 0) + amount
            hit['profit'] = int(hit.get('profit') or 0) + amount
        else:
            hit['deposit'] = int(hit.get('deposit') or 0) + amount
            hit['profit'] = int(hit.get('profit') or 0) - amount
        _save()
        return 'session', hit.get('date')


def unapply_cash(kind, amount, at_ms):
    """[사용자 요청 2026-12-24] 입금·환전 기록을 고치거나 지울 때: apply_cash 로 넣었던 것을 같은 시각 기준으로 되돌린다.
    → 'live'|'session'|'ledger'"""
    amount = _whole(amount, 1, 10 ** 12)
    if not amount or kind not in ('in', 'out'):
        return None
    at_ms = int(at_ms or 0)
    with _lock:
        _load()
        started = int(_state.get('sessionStartedAt') or 0)
        if started and at_ms >= started:
            key = 'sessionCashout' if kind == 'out' else 'sessionDeposit'
            _state[key] = max(0, int(_state.get(key) or 0) - amount)
            _save()
            return 'live'
        hit = None
        for r in _state.get('sessions') or []:
            if r.get('open'):
                continue
            st, en = int(r.get('startedAt') or 0), int(r.get('endedAt') or 0)
            if st and en and st <= at_ms <= en:
                hit = r
        if hit is None:
            return 'ledger'
        if kind == 'out':
            hit['cashout'] = max(0, int(hit.get('cashout') or 0) - amount)
            hit['profit'] = int(hit.get('profit') or 0) - amount
        else:
            hit['deposit'] = max(0, int(hit.get('deposit') or 0) - amount)
            hit['profit'] = int(hit.get('profit') or 0) + amount
        _save()
        return 'session'


def _last_reset_ms():
    """마지막 초기화 시각: 초기화 기록, 없으면 마지막으로 닫은 판의 끝 시각."""
    cut = int(_state.get('resetAt') or 0)
    for r in _state.get('sessions') or []:
        if not r.get('open'):
            cut = max(cut, int(r.get('endedAt') or 0))
    return cut


ACTIVE_STALE = 600   # 활성 컴퓨터가 이만큼(초) 소식이 없으면 다른 컴퓨터가 자동으로 이어받을 수 있음


def _pub_later(out):
    out['_pub'] = True
    return out


_stop_alerts = []


def report(data):
    out = _report(data)
    while _stop_alerts:
        try:
            from services import stop_alert
            stop_alert.rb_stopped(_stop_alerts.pop(0))
        except Exception as e:
            print(f'[desk] 멈춤 알림 오류: {e}')
    if isinstance(out, dict) and out.pop('_pub', False):
        out = _pub(out)   # 잠금 밖에서 hlShare 붙임
    return out


def _report(data):
    """게임이 켜진 컴퓨터가 지금 상태를 알린다.
    [사용자 요청 2026-12-28] 활성 컴퓨터의 보고만 받는다. 다른 컴퓨터(대기)는 소식만 남기고 상태는 안 덮는다."""
    data = data if isinstance(data, dict) else {}
    with _lock:
        _load()
        cid = str(data.get('computer') or '')[:40]
        if cid:
            now = time.time()
            active = _state.get('activeComputer') or ''
            # 처음이거나, 활성 컴퓨터가 오래 조용하거나, 서버는 멈춤인데 이 컴퓨터가 실제로 돌고 있으면 이 컴퓨터가 활성
            running_here = bool(data.get('running'))
            if not active or active == cid or now - float(_state.get('activeAt') or 0) > ACTIVE_STALE or (running_here and not _state.get('running')):
                if active != cid:
                    print(f"[desk] 활성 컴퓨터 → {data.get('computerName') or cid} ({'처음' if not active else '이전 컴퓨터 소식 없음'})")
                _state['activeComputer'] = cid
                _state['activeName'] = str(data.get('computerName') or '')[:30]
                _state['activeAt'] = now
            else:
                out = dict(_state)   # 대기 컴퓨터: 상태 안 덮음
                return _pub_later(out)
        if 'betState' in data:
            _was = _state.get('betState')
            _state['betState'] = str(data.get('betState') or '')[:80]
            # [2026-12-31 사용자] '성공 뒤 멈춤'으로 실제 멈춘 순간(봇이 '맞춰서 멈춤'을 처음 알려 온 때) 텔레그램 알림
            if _state['betState'] == '맞춰서 멈춤' and _was != '맞춰서 멈춤':
                # 알림은 잠금 밖에서 보낸다 (stop_alert 가 public() 으로 이 잠금을 다시 잡음 — 안에서 부르면 서버가 멈춤: 2026-12-31 17:06 실제 발생)
                _stop_alerts.append(data.get('sessionProfit', _state.get('sessionProfit')))
        for key in ('sessionProfit', 'sessionWagered', 'martinStep', 'hlProfit'):   # hlProfit: HL 만의 수익 (색과 분리, 2026-12-29)
            if key in data:
                n = _whole(data.get(key), -1000000000, 1000000000)
                if n is not None:
                    _state[key] = n
        if 'bettingNow' in data:
            _state['bettingNow'] = bool(data.get('bettingNow'))
        color = data.get('color')
        _state['color'] = color if color in ('RED', 'BLACK', None, '') else _state.get('color')
        if color == '':
            _state['color'] = None
        if 'gameID' in data:
            n = _whole(data.get('gameID'), 0, 10**15)
            _state['gameID'] = n
        if 'label' in data:
            _state['label'] = str(data.get('label') or '')[:40]
        if 'nowBet' in data:
            _state['nowBet'] = str(data.get('nowBet') or '')[:120]
        if 'nextBet' in data:
            _state['nextBet'] = str(data.get('nextBet') or '')[:120]
        if 'sessionStartedAt' in data:
            n = _whole(data.get('sessionStartedAt'), 0, 10 ** 15)
            # [사용자 지적 2026-12-25] 초기화했는데 진행 시간이 안 지워짐: 초기화 직후 봇이 아직 옛 판 시작 시각을 보내면
            # 그 값이 다시 들어가고, 그 뒤 봇이 0을 보내도 '판 진행 중'으로 보여 무시되던 문제.
            # → 마지막 초기화(또는 마지막으로 닫은 판의 끝) 전에 시작한 시각은 옛 판이라 받지 않고, 남아 있으면 지운다.
            cut = _last_reset_ms()
            cur = int(_state.get('sessionStartedAt') or 0)
            stale_now = bool(cur and cut and cur < cut)
            live = bool(_state.get('running') or _state.get('paused') or (cur and not stale_now))
            if n is not None:
                if n and cut and n < cut:
                    if stale_now and not _state.get('running') and not _state.get('paused'):
                        _state['sessionStartedAt'] = 0
                elif not (live and n == 0):
                    _state['sessionStartedAt'] = n
        if 'sessionPausedAt' in data:
            n = _whole(data.get('sessionPausedAt'), 0, 10 ** 15)
            if n is not None:
                _state['sessionPausedAt'] = n
        if 'tableMoney' in data and data.get('tableMoney') is not None:
            n = _whole(data.get('tableMoney'), 0, 10 ** 15)
            if n is not None:
                _state['tableMoney'] = n
                # 시작할 때 보유를 못 읽었고 아직 한 판도 안 걸었으면, 처음 읽은 보유를 시작으로 둔다.
                if (
                    _state.get('sessionStart') is None
                    and int(_state.get('sessionStartedAt') or 0)
                    and int(_state.get('sessionWagered') or 0) == 0
                    and int(_state.get('sessionProfit') or 0) == 0
                    and not _state.get('bettingNow')
                ):
                    _state['sessionStart'] = n
        if isinstance(data.get('memos'), list):
            _state['memos'] = _memos(data.get('memos'))
            try:   # [사용자 요청] 쪽지는 보관함에 계속 쌓아 둠 (상태엔 최근 5개만)
                from services import memo_log
                memo_log.save(_state['memos'])
            except Exception as e:
                print(f'[memo_log] 오류: {e}')
        _state['computerAt'] = time.time()
        _save()
        out = dict(_state)
    return _pub(out)   # [2026-12-30] 봇 보고 뒤 상태(가장 자주 방송됨)에도 hlShare
