"""폰 메뉴가 보낸 시작·금액. 게임이 켜진 컴퓨터가 이 말을 받아서 배팅한다."""
import json
import os
import threading
import time
from datetime import datetime, timedelta, timezone

from config import DESK_FILE

_lock = threading.Lock()
_state = None

_COMMANDS = (
    'pickKey', 'betMode', 'betAmount', 'stopWin', 'stopLose',
    'streakStopOn', 'streakStopN', 'bookStart', 'running', 'paused',
)
_ACTIONS = {
    'begin': {'running': True, 'paused': False},
    'resume': {'running': True, 'paused': False},
    'pause': {'running': False, 'paused': True},
    'reset': {'running': False, 'paused': False},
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
        'bookStart': 0,
        'running': False,
        'paused': False,
        'stopAfterWin': False,
        'action': '',
        'actionId': 0,
        'betState': '',
        'sessionProfit': 0,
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
    global _state
    with _lock:
        _state = None
        _load()


def public():
    with _lock:
        _load()
        return dict(_state)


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


def _sessions(value):
    out = []
    for item in value[-120:]:
        if not isinstance(item, dict):
            continue
        date = str(item.get('date') or '')[:10]
        if len(date) != 10 or date[4] != '-' or date[7] != '-':
            continue
        start = _whole(item.get('start'), 0, 1000000000) or 0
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
            'end': start + profit if end is None else end,
            'elapsed': _whole(item.get('elapsed'), 0, 10 ** 12) or 0,
            'hit50': _whole(item.get('hit50'), 0, 10 ** 12) or 0,
            'hit100': _whole(item.get('hit100'), 0, 10 ** 12) or 0,
            'open': bool(item.get('open')),
        })
    return out


def _memos(value):
    out = []
    for item in value[:5]:
        if not isinstance(item, dict):
            continue
        out.append({
            'title': str(item.get('title') or '쪽지')[:40],
            'body': str(item.get('body') or '')[:200],
            'at': str(item.get('at') or '')[:40],
        })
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


def _finish_book(save_book):
    """초기화 때 손익 한 줄을 보유 금액으로 닫는다. 충전금액은 쓰지 않는다."""
    save = True if save_book is None else bool(save_book)
    rows = [row for row in (_state.get('sessions') or []) if not row.get('open')]
    started = int(_state.get('sessionStartedAt') or 0)
    if not save or not started:
        _state['sessions'] = rows
        if rows or _state.get('sessionsSet'):
            _state['sessionsSet'] = True
        return
    start = _state.get('sessionStart')
    money = _state.get('tableMoney')
    start_n = start if isinstance(start, int) else None
    money_n = money if isinstance(money, int) else None
    if start_n is None and money_n is None:
        _state['sessions'] = rows
        return
    if start_n is None:
        start_n = money_n
    if money_n is None:
        profit = int(_state.get('sessionProfit') or 0)
        end = start_n + profit
    else:
        end = money_n
        profit = end - start_n
    paused = int(_state.get('sessionPausedAt') or 0)
    end_at = paused if paused > started else int(time.time() * 1000)
    day = datetime.now(timezone(timedelta(hours=9))).strftime('%Y-%m-%d')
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
    })
    _state['sessions'] = rows[-120:]
    _state['sessionsSet'] = True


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
            _state['sessions'] = _sessions(data.get('sessions'))
            _state['sessionsSet'] = True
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
        elif 'stopAfterWin' in data and 'deskActionId' in data:
            sent = _whole(data.get('deskActionId'), 0, 10 ** 15)
            if sent is not None and sent >= int(_state.get('actionId') or 0):
                _state['stopAfterWin'] = bool(data.get('stopAfterWin'))
        if 'sessionStart' in data:
            if data.get('sessionStart') is None:
                started = _whole(data.get('sessionStartedAt'), 0, 10 ** 15)
                if data.get('action') == 'reset' or (started == 0 and data.get('running') is False):
                    _state['sessionStart'] = None
            else:
                n = _whole(data.get('sessionStart'), 0, 10 ** 15)
                if n is not None:
                    _state['sessionStart'] = n
        action = data.get('action') if data.get('action') in _ACTIONS else ''
        if action == 'begin':
            money = _state.get('tableMoney')
            if isinstance(money, int) and money >= 0:
                _state['sessionStart'] = money
        elif action == 'reset':
            _finish_book(data.get('saveBook'))
            _state['sessionStart'] = None
            _state['sessionStartedAt'] = 0
            _state['sessionPausedAt'] = 0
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
        return dict(_state)


def report(data):
    """게임이 켜진 컴퓨터가 지금 상태를 알린다."""
    data = data if isinstance(data, dict) else {}
    with _lock:
        _load()
        if 'betState' in data:
            _state['betState'] = str(data.get('betState') or '')[:80]
        for key in ('sessionProfit', 'sessionWagered', 'martinStep'):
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
            if n is not None:
                _state['sessionStartedAt'] = n
        if 'sessionPausedAt' in data:
            n = _whole(data.get('sessionPausedAt'), 0, 10 ** 15)
            if n is not None:
                _state['sessionPausedAt'] = n
        if 'tableMoney' in data and data.get('tableMoney') is not None:
            n = _whole(data.get('tableMoney'), 0, 10 ** 15)
            if n is not None:
                _state['tableMoney'] = n
        if isinstance(data.get('memos'), list):
            _state['memos'] = _memos(data.get('memos'))
        _state['computerAt'] = time.time()
        _save()
        return dict(_state)
