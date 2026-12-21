from services import bet_log


def test_placed_index(tmp_path, monkeypatch):
    monkeypatch.setattr(bet_log, 'BET_LOG_FILE', str(tmp_path / 'b.jsonl'))
    assert bet_log.placed(999) is None
    bet_log.add({'id': 'b-999', 'gameID': 999, 'amount': 5000, 'color': 'BLACK', 'result': ''})
    assert bet_log.placed(999) == 'BLACK'
