"""[2027-01-02 사용자 "2연승 이상 뒤 패는 1개만 먹었다고 생각하고 0.5C 부터 다시"] 봇 옵션 winKeepOn 이 서버 데스크를 거쳐 오가는지 + 봇 계산식."""
import re
from services import remote_desk as RD


def test_desk_key_roundtrip():
    assert 'winKeepOn' in RD._COMMANDS
    src = open('extension/game.js', encoding='utf-8').read()
    assert "prevStep === 0 && prevWins >= 2" in src and 'winStreak,' in src
    assert src.count('winKeepOn') >= 2 and 'winKeepOn' in open('extension/background.js', encoding='utf-8').read()
    assert 'desk-win-keep' in open('templates/mobile.html', encoding='utf-8').read()


def _sim(results, keep):
    """game.js settle 의 단계 계산을 그대로 옮긴 것."""
    step = 0; ws = 0; steps = []
    for w in results:
        steps.append(step)
        if w: step = 0; ws += 1
        else:
            if keep and step == 0 and ws >= 2: pass
            else: step += 1
            ws = 0
    return steps


def test_step_logic():
    O, X = True, False
    assert _sim([O, O, X, X, X, O], True) == [0, 0, 0, 0, 1, 2]      # 2연승 뒤 첫 실패는 0단계 그대로, 그다음부터 올라감
    assert _sim([O, O, X, X, X, O], False) == [0, 0, 0, 1, 2, 3]
    assert _sim([O, X, O, X, X], True) == [0, 0, 1, 0, 1]             # 맞·틀·맞·틀은 원래대로
    assert _sim([O, O, O, X, O, X, X], True) == [0, 0, 0, 0, 0, 0, 1]      # 봐준 뒤 1승만 하고 지면 원래대로 올라감
