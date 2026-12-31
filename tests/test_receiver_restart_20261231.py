"""[2026-12-31 20:55 발견] 서버가 다시 켜지면 화살표 방향이 처음부터 다시 정해지던 버그.
arrow_since · flip_hold 가 _st 기본값에 없어 _load 가 파일에서 읽지 않았다 → 재시작 뒤 첫 arrow_step 이 '채굴기 바뀜'으로 처리."""
import copy
import importlib
import json

from services.prediction import receiver


BASE = {}


def _fresh(monkeypatch, tmp_path):
    """코드에 적힌 기본 상태(_st 기본값)를 그대로 받아 둔다 — 재시작 때 메모리는 이 값으로 돌아간다."""
    monkeypatch.setattr(receiver, 'FILE', str(tmp_path / 'none.json'))
    importlib.reload(receiver)                       # 모듈 기본값으로 (파일 없음)
    monkeypatch.setattr(receiver, 'FILE', str(tmp_path / 'receiver.json'))
    BASE.clear(); BASE.update(copy.deepcopy(receiver._st))
    BASE.update(on=False, stage='idle', pickoff=False)


def _restart():
    """파일만 남기고 메모리 상태를 코드 기본값으로 되돌린 뒤 파일에서 다시 읽음 — 서버 재시작과 같음."""
    receiver._st.clear(); receiver._st.update(copy.deepcopy(BASE))
    receiver._load()


def test_arrow_direction_survives_restart(monkeypatch, tmp_path):
    _fresh(monkeypatch, tmp_path)
    th = 0.13
    assert receiver.arrow_step(100, 0.40, 0.55, th, since=777)[0] == 'on'     # 차이 −15 → 역방향 ON
    assert receiver._st['on'] and receiver._st['arrow_since'] == 777
    assert json.load(open(receiver.FILE))['arrow_since'] == 777
    _restart()
    assert receiver._st['on'] and receiver._st['arrow_since'] == 777            # 재시작 뒤에도 그대로
    # 12-31 20:24 와 같은 상황: 차이 −10.4 (기준 13 안쪽) · 같은 채굴기 → 방향 그대로여야 한다 (전엔 정방향으로 뒤집혔다)
    assert receiver.arrow_step(101, 0.446, 0.55, th, since=777) is None
    assert receiver._st['on'] is True
    # 기준을 넘게 오르면 그때 정방향
    assert receiver.arrow_step(102, 0.69, 0.55, th, since=777)[0] == 'off'
    # 채굴기가 정말 바뀌면 새로 정한다
    assert receiver.arrow_step(103, 0.40, 0.55, th, since=888)[0] == 'on'


def test_flip_hold_survives_restart(monkeypatch, tmp_path):
    _fresh(monkeypatch, tmp_path)
    receiver.set_flip_hold(True)
    _restart()
    assert receiver.flip_hold() is True
