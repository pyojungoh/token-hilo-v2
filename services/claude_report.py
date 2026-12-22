"""[사용자 요청 2026-12-22] Claude 예약 보고를 텔레그램으로 보낸다 (Claude 앱 알림은 같은 계정 친구 폰에도 가서).
- 텔레그램은 표가 안 보이니 받은 글은 그대로(한 줄씩) 보낸다. 자세한 건 Claude 에서 본다.
- 주소에 비밀번호가 없어서 함부로 쓰지 못하게: 10분에 한 번만 · 1,500자까지 · 맨 앞에 '🤖 Claude 보고'.
- 보낸 글은 data/claude_reports.jsonl 에 남긴다."""
import json, os, threading, time

import requests

from config import DATA_DIR

FILE = os.path.join(DATA_DIR, 'claude_reports.jsonl')
MIN_GAP = 600
MAX_LEN = 1500
QUIET = (0, 7)   # [사용자 요청] 한국 시간 0시~7시에는 안 보냄
_lock = threading.Lock()
_st = {'last': 0.0}


def send(text, now=None):
    """→ {'ok': bool, 'reason': str}. 텔레그램 토큰·대화번호는 데스크 설정에서 읽고 밖으로 내보내지 않는다."""
    now = time.time() if now is None else now
    text = str(text or '').strip()
    if not text:
        return {'ok': False, 'reason': '빈 글'}
    from datetime import datetime, timedelta, timezone
    h = datetime.fromtimestamp(now, timezone(timedelta(hours=9))).hour
    if QUIET[0] <= h < QUIET[1]:
        return {'ok': False, 'reason': '새벽(0~7시)엔 안 보내요'}
    with _lock:
        if now - _st['last'] < MIN_GAP:
            return {'ok': False, 'reason': f'{int(MIN_GAP - (now - _st["last"]))}초 뒤에 다시'}
        _st['last'] = now
    try:
        from services.mining_words import convert
        text = convert(text)
    except Exception:
        pass
    body = '🤖 Claude 보고\n' + text[:MAX_LEN]
    try:
        from services import remote_desk
        d = remote_desk.public() or {}
        token, chat = d.get('telegramToken'), d.get('telegramChat')
    except Exception:
        token = chat = None
    if not token or not chat:
        return {'ok': False, 'reason': '텔레그램 설정 없음'}
    try:
        r = requests.post(f'https://api.telegram.org/bot{token}/sendMessage', json={'chat_id': chat, 'text': body}, timeout=10)
        ok = r.status_code == 200
    except Exception as e:
        print(f'[claude_report] 텔레그램 실패: {type(e).__name__}')
        ok = False
    try:
        os.makedirs(os.path.dirname(FILE), exist_ok=True)
        with open(FILE, 'a', encoding='utf-8') as f:
            f.write(json.dumps({'t': round(now, 1), 'ok': ok, 'text': text[:MAX_LEN]}, ensure_ascii=False) + '\n')
    except OSError:
        pass
    return {'ok': ok, 'reason': '' if ok else '텔레그램 전송 실패'}


def recent(n=20):
    out = []
    try:
        with open(FILE, encoding='utf-8') as f:
            for x in f:
                if x.strip():
                    out.append(json.loads(x))
    except OSError:
        pass
    return out[-max(1, min(int(n or 20), 200)):]
