"""[사용자 요청] 쪽지 보관함: 같은 쪽지는 한 번만, 최신 먼저"""
from services import memo_log as ml


def test_save_dedupe_and_recent(tmp_path, monkeypatch):
    monkeypatch.setattr(ml, 'FILE', str(tmp_path / 'm.jsonl'))
    monkeypatch.setattr(ml, '_seen', None)
    assert ml.save([{'title': '공지', 'body': '점검 안내', 'at': '12-22 11:00'}]) == 1
    assert ml.save([{'title': '공지', 'body': '점검 안내', 'at': '12-22 11:00'}, {'title': '이벤트', 'body': '충전 보너스'}]) == 1
    rows = ml.recent()
    assert [r['title'] for r in rows] == ['이벤트', '공지']
