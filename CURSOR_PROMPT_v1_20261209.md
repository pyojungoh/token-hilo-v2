# token-hilo-v2 구조 수정 작업 지시 (Cursor용)

이 저장소는 토큰 하이로우 카드 색 예측 Flask 서버다. 아래 작업을 **순서대로** 하고, 각 단계마다 `python -m pytest tests -q`를 돌려 결과를 보고해라.
코드 스타일은 기존 그대로(한국어 docstring·주석, config.py에 상수 집중). 기능을 새로 추가하지 말고, 아래에 적힌 것만 고쳐라.

## 배경 (왜 고치는지)

`tests/test_prediction.py::test_tracker_predict_then_resolve`가 실패한다. RRBB 반복 데이터를 넣으면 분석기 10개와 종합·다수결·best_single·ml이 전부 100% 맞히는데, 메인 픽은 50%다.
원인은 `services/prediction/tracker.py`의 `_use_final()`이 메인 픽을 22단계로 순서대로 **덮어쓰기** 때문이다(마지막에 말하는 쪽이 이김). 특히 `wave`가 100% 맞는 픽을 받아 0/85로 뒤집는다.
이 사슬을 **투표 구조**로 바꾸고, 잡음을 쫓는 장치를 끄고, 로그 중복을 없애는 것이 이번 작업이다.

---

## 작업 1. `_use_final` 덮어쓰기 사슬 → 가중 투표

### 1-1. 덮어쓰기 소스를 "제안(proposal)"으로 수집
`tracker._use_final()` 안에서 지금 `pick, method = X['pick'], 'X'` 형태로 메인 픽을 덮는 모든 소스를 **덮지 말고** 리스트에 모아라. 대상(순서대로):
`final(switch)`, `supervise`, `orchestra`, `intervene`, `recency(recency_pull)`, `picture/run(_apply_regime)`, `ride`, `rhythm`, `streak_response`, `similar`, `flow`, `wave`, `exact`, `picture_note`, `flow_exit`, `tail`, `streak_hot`, `balance_grow`, `balance_opp_line`, `pong_short_surge`, `line_hold`, `wide_flow`, `color_line`.

각 제안은 `{'name': str, 'pick': 'RED'|'BLACK', 'why': str}`.
`rec['proposals'] = [...]`에 전부 저장해라(픽이 없는 소스는 넣지 않는다).

### 1-2. 새 모듈 `services/prediction/final_vote.py`
```
def decide(proposals, past, fallback_pick) -> {'pick', 'method', 'weights': {name: w}, 'score', 'used': [...]}
```
- 소스별 최근 적중률을 `past`에서 계산한다. `past` 항목에는 `proposals`와 `actual`이 있다(아래 1-4). 창은 `config.FINAL_VOTE_RECENT`(기본 60), 감쇠 `config.FINAL_VOTE_DECAY`(기본 0.97), 표본이 적으면 0.5로 당기는 prior `config.FINAL_VOTE_PRIOR`(기본 8) — `services/prediction/ensemble.py`의 `_rate`와 같은 방식.
- 가중치 = `ln(p/(1-p))`. 표본이 `config.FINAL_VOTE_MIN_N`(기본 20) 미만인 소스는 가중치 0(투표 불참).
- **반전(invert)은 하지 않는다.** 승률이 낮으면 그냥 가중치 0.
- 레드 +, 블랙 − 합산. 0이면 `fallback_pick`(= `rec['final']['pick']`, 즉 switch 픽).
- `method`는 가중치 합이 가장 큰 소스 이름. 기록용이며, 어느 소스가 결정적이었는지 보여주는 용도다.

### 1-3. `_use_final` 재작성
- 1-1에서 모은 제안으로 `final_vote.decide()`를 호출해 `pick, method`를 정한다.
- 기존의 "wave/exact가 지금 줄을 꺾으면 무시하고 지금 색" 같은 사후 보정 블록은 **모두 삭제**한다.
- `ultra` 플래그 계산은 유지하되, `exact`·`recency`의 ultra는 그 소스가 최종 `method`일 때만 True.
- `rec['confidence']`, `rec['skip_info']`, `rec['skip']`, `rec.update(pick=..., method=..., grade=..., prob=...)`는 기존대로.

### 1-4. `_past_entry` 확장
`tracker._past_entry(rec)`에 `'proposals': rec.get('proposals') or []`를 추가해라. `final_vote`가 소스별 적중률을 셀 때 쓴다.
`services/storage/prediction_log.py`가 저장하는 필드에 `proposals`를 넣어라(이름·픽만, why는 저장하지 않아도 된다).

### 1-5. CALC_VERSION
`tracker.CALC_VERSION`을 10으로 올려 기존 회차가 재계산되게 하되, **결과가 이미 나온 회차의 `pick`/`method`/`hit`는 바꾸지 마라**(지금 `_fill_missing`의 규칙 그대로).

### 1-6. 검증
- `tests/test_prediction.py`의 `test_tracker_predict_then_resolve`가 통과해야 한다(`p['all']['rate'] >= 0.8`).
- 기존 테스트 221개 전부 통과.
- `tests/test_final_vote.py`를 새로 만들어라: (a) 소스 A가 과거 60판 100%, B가 0%면 A 쪽이 뽑힘 (b) 표본 20 미만 소스는 가중치 0 (c) 제안이 없으면 fallback.

---

## 작업 2. 잡음 추종 장치 끄기 (삭제가 아니라 설정으로)

`config.py`에 아래 상수를 추가하고 기본값을 적용해라. 모듈은 남기고 호출부에서 분기한다.

| 상수 | 기본 | 효과 |
|---|---|---|
| `ENS_INVERT` | **0** (현재 1) | 승률 47% 미만 분석기를 반대로 뒤집지 않음 |
| `ENS_PAIR_BONUS` | **0** (신규) | `ensemble._pair_bonus` 호출 안 함 |
| `STREAK_HOT_AT` | **99** (현재 3) | streak_hot 사실상 비활성 |
| `TAIL_MIN_N` | **20** (현재 4) | 표본 4개로 픽 내지 않음 |
| `TAIL_SHARE` | **0.60** (현재 0.54) | |
| `LLM_ENABLED` | **0** (현재 1) | Cursor 감독 호출 중단 (`ok` 21%, 나머지 버려짐) |
| `SWITCH_METHODS` | `'adaptive,best_single,ml'` (현재 6개) | `adaptive_rev`, `follow`, `flip` 제외 — 반대쌍이 항상 "잘 맞는 후보"를 만들어 전환을 유발함 |

`switcher.INVERSE` 로직은 그대로 두되, `SWITCH_METHODS`에 반대쌍이 없으면 자연히 안 타게 된다.

---

## 작업 3. 로그 중복·비대 수정

### 3-1. `services/storage/prediction_log.py`
`data/predictions.jsonl`에 같은 gameID가 평균 3.4번 기록된다(71,200줄 / 고유 20,823). 원인을 찾아 **회차당 최종 상태 1줄**만 남게 해라. 방법은 둘 중 하나:
- (a) 판정 전에는 저장하지 않고, `actual`이 채워질 때 한 번만 append
- (b) 지금처럼 매번 append하되 서버 시작 시 `load()`에서 gameID별 마지막 줄만 남기고 파일을 다시 쓴다(compaction)
(b)를 추천한다. 복구 호환이 깨지지 않게 `load()`는 기존 중복 파일도 읽을 수 있어야 한다.

### 3-2. `services/storage/llm_log.py` / `analyzer_votes.jsonl`
`data/analyzer_votes.jsonl`이 300MB다. 회차당 기록 크기를 확인하고, `votes`를 `{이름: 색}` 한 줄로만 저장하게 줄여라. `why` 문자열은 메모리/화면용이지 파일에 넣지 마라.

### 3-3. `_fill_missing`
매 회차마다 `self._records` 전체(2만 개)를 `sorted()`로 순회한다. `calc == CALC_VERSION`이고 빠진 분석기가 없는 회차는 집합 `self._complete`에 넣어 두고 건너뛰어라.

---

## 작업 4. 등급 보정표 (화면)

`services/prediction/summary.py`의 payload에 `calibration`을 추가해라:
```
{'by_grade': {'초강': {'n':..,'hits':..,'rate':..}, '강':..., '중':..., '약':...},
 'by_method': {method: {'n','hits','rate'}},   # 최근 FINAL_VOTE_RECENT*4 판
 'by_source': {proposal name: {'n','hits','rate'}}}
```
`static/js/views/prediction-view.js`의 상단 성적 영역 아래에 표 하나로 보여줘라. 50% 미만이면 회색, 55% 이상이면 굵게. 새 CSS 파일 만들지 말고 `static/css/main.css`에 넣어라.

---

## 하지 말 것
- 새 분석기 추가 금지.
- 분석기 모듈 삭제 금지(설정으로만 끈다).
- `data/` 안 파일을 손으로 지우지 말 것. compaction은 코드로.
- `.env`, `requirements.txt`, `runtime.txt` 수정 금지.

## 완료 보고 형식
1. 단계별 변경 파일 목록
2. `pytest` 결과 (통과/실패 수)
3. 작업 1 후 `test_tracker_predict_then_resolve`의 `p['all']['rate']` 값
4. 작업 3-1 후 `predictions.jsonl` 줄 수 (전/후)
