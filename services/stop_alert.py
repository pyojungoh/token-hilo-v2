"""[사용자 요청 2026-12-31] '부스트(마틴) 후 멈춤'을 걸어 뒀다가 실제로 멈추면 텔레그램으로 알린다 — 색(RB)·HL 둘 다.
토큰은 데스크 설정에서 읽고 어디에도 찍지 않는다. 같은 글은 60초 안에 한 번만."""
import threading
import time

_last = {}


def notify(text):
    now = time.time()
    if now - _last.get(text, 0) < 60:
        return False
    _last[text] = now
    try:
        from services import remote_desk
        d = remote_desk.public() or {}
        token, chat = d.get('telegramToken'), d.get('telegramChat')
    except Exception:
        token = chat = None
    if not token or not chat:
        return False

    def run():
        try:
            import requests
            requests.post(f'https://api.telegram.org/bot{token}/sendMessage', json={'chat_id': chat, 'text': text}, timeout=10)
        except Exception:
            print('[stop_alert] 텔레그램 실패')
    threading.Thread(target=run, daemon=True).start()
    return True


def _c(won):
    try:
        return f"{int(won) / 10000:+.1f}C"
    except (TypeError, ValueError):
        return '-'


def rb_stopped(session_profit=None):
    return notify('⏹ RB 멈춤: 걸어 둔 "성공 뒤 멈춤"대로 부스트가 성공으로 끝나서 멈췄어요'
                  + (f' · 이번 판 수익 {_c(session_profit)}' if session_profit is not None else ''))


def hl_stopped(desk=None):
    return notify('⏹ HL 멈춤: 걸어 둔 "회수 끝나면 정지"대로 회수가 끝나서 멈췄어요' + (f' · {desk}' if desk else ''))
