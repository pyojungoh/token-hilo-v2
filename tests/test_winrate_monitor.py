"""실행: python -m pytest tests/test_winrate_monitor.py -q"""
import os
import sys
import tempfile

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from services.prediction.winrate_monitor import WinrateMonitor  # noqa: E402


def _recs(n, win_rate, method='rhythm', state='pong'):
    wins = int(round(n * win_rate))
    out = []
    for i in range(n):
        out.append({'gameID': i, 'hit': i < wins, 'skip': False,
                    'method': method, 'shape': {'state': state}})
    return out


def _mon():
    return WinrateMonitor(path=tempfile.mktemp(suffix='.json'))


def test_warming_when_few():
    m = _mon()
    assert m.check(_recs(100, 0.5)) == 'warming'


def test_ok_at_coin():
    m = _mon()
    assert m.check(_recs(300, 0.5)) == 'ok'
    rep = m.report()
    assert rep['windows'][300]['n'] == 300


def test_bad_when_real_drop():
    m = _mon()
    v = m.check(_recs(300, 0.38))
    assert v == 'bad'
    log = m.report()['log'][0]
    assert log['verdict'] == 'bad'
    assert log['cause']['method'] is not None    # 원인(방식) 진단이 남는다
    assert log['action']                         # 권장 조치가 남는다


def test_skip_and_pending_excluded():
    m = _mon()
    recs = _recs(300, 0.5)
    recs += [{'gameID': 999, 'hit': None, 'skip': False, 'method': 'x', 'shape': {}}]  # 미결
    recs += [{'gameID': 998, 'hit': False, 'skip': True, 'method': 'x', 'shape': {}}]  # 쉼
    assert m.check(recs)
    assert m.report()['windows'][300]['n'] == 300
