"""리시버를 끄면 그 다음 회차부터 오늘 조합의 연패·사망을 0에서 다시 센다."""
from services.prediction import receiver
from services.prediction.daily_combo import streak_masks


def test_streak_reset_next_round():
    cols = [[1, 1, 1], [-1, -1, -1]]
    acts = [-1, -1, -1]          # 조합0 3연패, 조합1 3연승
    _, now = streak_masks(cols, acts)
    assert now == {0}
    _, now = streak_masks(cols, acts, reset_at=len(acts))
    assert now == set()          # 끈 직후 첫 픽: 전부 사용


def test_streak_reset_midway_then_rule_keeps():
    cols = [[1, 1, 1, 1, 1]]
    acts = [-1, -1, -1, -1, -1]
    masks, now = streak_masks(cols, acts, reset_at=3)
    assert 0 in masks[2]         # 끄기 전엔 원래대로 제외
    assert masks[3] == set()     # 끈 회차부터 0패
    assert now == {0}            # 다시 2연패하면 규칙대로 제외


def test_receiver_off_sets_reset_gid(tmp_path, monkeypatch):
    monkeypatch.setattr(receiver, 'FILE', str(tmp_path / 'r.json'))
    receiver.set_on(True, 100)
    assert receiver.get()['reset_gid'] in (0, None) or receiver.get()['reset_gid'] < 100
    receiver.set_on(False, 120)
    assert receiver.get()['reset_gid'] == 120
    receiver.set_on(False, 130)  # 이미 꺼진 상태에서 또 끄면 그대로
    assert receiver.get()['reset_gid'] == 120
    receiver.release(140)
    assert receiver.get()['reset_gid'] == 141
