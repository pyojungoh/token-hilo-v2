"""모바일 버튼 분석기 교체: 코드 REPICK 보다 나중에 누른 것이 이긴다."""
from datetime import datetime

from services.prediction import daily_combo as dc


def test_request_overrides_older_code_repick(monkeypatch, tmp_path):
    monkeypatch.setattr(dc, 'REQ_FILE', str(tmp_path / 'r.json'))
    monkeypatch.setattr(dc, 'REPICK', '2026-12-20 10:33')
    monkeypatch.setattr(dc, 'REPICK_KIND', 'lose')
    monkeypatch.setattr(dc, '_req', {'at': '', 'kind': ''})
    assert dc.current_repick() == ('2026-12-20 10:33', 'lose')
    dc.request_repick('normal', now=datetime(2026, 12, 20, 11, 0, 5, tzinfo=dc.KST))
    assert dc.current_repick() == ('2026-12-20 11:00:05', 'normal')
    monkeypatch.setattr(dc, 'REPICK', '2026-12-20 11:10')      # 나중에 코드로 바꾸면 코드가 이김
    assert dc.current_repick() == ('2026-12-20 11:10', 'lose')
    dc.request_repick('weird', now=datetime(2026, 12, 20, 11, 20, tzinfo=dc.KST))
    assert dc.current_repick()[1] == 'normal'
