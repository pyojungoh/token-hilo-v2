"""승률감지: 리시버 ON 55% 초과 / OFF 45% 이하면 지금 마틴만 마저 하고 멈춤."""
from services.prediction import sentry


def _fresh(tmp_path, monkeypatch):
    monkeypatch.setattr(sentry, 'FILE', str(tmp_path / 's.json'))
    sentry.set_on(True)


def test_off_does_nothing(tmp_path, monkeypatch):
    monkeypatch.setattr(sentry, 'FILE', str(tmp_path / 's.json'))
    sentry.set_on(False)
    assert sentry.step(0.9, True, 'X') == (True, None)


def test_recv_on_finish_then_stop_then_resume(tmp_path, monkeypatch):
    _fresh(tmp_path, monkeypatch)
    assert sentry.step(0.50, True, 'X')[0] is True          # 55% 이하: 계속
    ok, ev = sentry.step(0.58, True, 'X')                   # 넘음 + 직전 짐 → 마저
    assert ok and sentry.get()['state'] == 'finish' and ev
    assert sentry.step(0.58, True, 'X')[0] is True          # 아직 승 안 나옴
    ok, _ = sentry.step(0.60, True, 'O')                    # 승 → 멈춤
    assert not ok and sentry.get()['state'] == 'stop'
    assert sentry.step(0.56, True, 'O')[0] is False
    assert sentry.step(0.55, True, 'O')[0] is True          # 55% 이하 → 다시


def test_recv_on_stop_right_away_after_win(tmp_path, monkeypatch):
    _fresh(tmp_path, monkeypatch)
    ok, _ = sentry.step(0.60, True, 'O')
    assert not ok and sentry.get()['state'] == 'stop'


def test_recv_off_threshold(tmp_path, monkeypatch):
    _fresh(tmp_path, monkeypatch)
    assert sentry.step(0.46, False, 'X')[0] is True
    assert sentry.step(0.45, False, 'X')[0] is True and sentry.get()['state'] == 'finish'
    assert sentry.step(0.40, False, 'O')[0] is False
    assert sentry.step(0.46, False, 'O')[0] is True


def test_unknown_rate_keeps_state(tmp_path, monkeypatch):
    _fresh(tmp_path, monkeypatch)
    sentry.step(0.60, True, 'O')
    assert sentry.step(None, True, 'O')[0] is False
    assert '멈춤' in sentry.describe(0.6, True)


def test_custom_levels(tmp_path, monkeypatch):
    _fresh(tmp_path, monkeypatch)
    sentry.set_levels(recv_stop=60, norm_stop=40)
    assert sentry.step(0.58, True, 'O')[0] is True           # 60% 기준: 58%는 계속
    assert sentry.step(0.61, True, 'O')[0] is False
    assert '60%' in sentry.describe(0.61, True)
    sentry.set_on(True)
    assert sentry.step(0.42, False, 'O')[0] is True          # 40% 기준: 42%는 계속
    assert sentry.step(0.40, False, 'O')[0] is False
    sentry.set_levels(recv_stop=99, norm_stop=5)              # 범위 밖은 30~70 으로
    assert sentry.get()['recv_stop'] == 0.70 and sentry.get()['norm_stop'] == 0.30
    sentry.set_levels(recv_stop=55, norm_stop=45)
