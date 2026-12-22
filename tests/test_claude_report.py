"""[사용자 요청] Claude 보고 → 텔레그램 (10분에 한 번)"""
import sys
import types

from services import claude_report as cr


def test_send_rate_limit_and_no_token_leak(monkeypatch, tmp_path):
    monkeypatch.setattr(cr, 'FILE', str(tmp_path / 'r.jsonl'))
    cr._st['last'] = 0.0
    sent = []
    rd = types.ModuleType('services.remote_desk')
    rd.public = lambda: {'telegramToken': 'SECRET', 'telegramChat': '1'}
    import services
    monkeypatch.setitem(sys.modules, 'services.remote_desk', rd)
    monkeypatch.setattr(services, 'remote_desk', rd, raising=False)

    class R:
        status_code = 200
    monkeypatch.setattr(cr.requests, 'post', lambda url, json, timeout: sent.append(json) or R())
    r = cr.send('화살표 추천: 7%', now=1797930000)
    assert r == {'ok': True, 'reason': ''}
    assert sent[0]['text'].startswith('🤖 Claude 보고\n화살표 추천')
    assert 'SECRET' not in str(r)
    assert cr.send('또', now=1797930100)['ok'] is False          # 10분 안에 또 → 막힘
    assert cr.send('또', now=1797930700)['ok'] is True
    assert cr.send('', now=1797940000)['ok'] is False
    assert [x['text'] for x in cr.recent()] == ['화살표 추천: 7%', '또']


def test_quiet_hours():
    # 2026-12-23 03:00 KST
    import datetime as dt
    t = dt.datetime(2026, 12, 23, 3, 0, tzinfo=dt.timezone(dt.timedelta(hours=9))).timestamp()
    assert cr.send('x', now=t) == {'ok': False, 'reason': '새벽(0~7시)엔 안 보내요'}
