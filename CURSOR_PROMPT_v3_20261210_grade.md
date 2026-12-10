# 확신 등급을 '규칙'이 아니라 '실적'으로 매긴다 (Cursor용)

## 배경
지금 등급(초강·강·중·약 / 높음·낮음)은 규칙으로 붙이는데 실제 적중률이 거꾸로다
(실전 20,631판: 초강 48.8%, 강 50.1%, 약 50.7%, 중 52.4%). 투표 표차·종합 확률·방식 어느 것으로 묶어도 묶음별 적중률이 갈라지지 않는다.
그래서 등급을 **"이 묶음이 최근에 실제로 얼마나 맞았나"** 로만 정한다. 결과적으로 대부분 '중'이 나와도 그것이 맞는 표시다.
기존 테스트 전부 통과 유지. 새 모듈 하나 + 호출부 교체.

## 작업 1. 새 모듈 `services/prediction/grade_calib.py`

```
def bucket_key(rec) -> str
def grade(rec, past) -> {'grade': '강'|'중'|'하', 'rate': float|None, 'n': int, 'key': str, 'why': str}
```

### bucket_key(rec)
픽 하나를 묶음 하나에 넣는 키. 두 요소를 합친다:
- `method`: `rec['method']` (final_vote 가 고른 결정 소스 이름. 없으면 'switch')
- `margin`: 투표 표차 `abs(tally.RED - tally.BLACK)` 를 0 / 1-2 / 3-5 / 6+ 네 단계로
→ 예: `"color_line|3-5"`. 묶음이 너무 잘게 쪼개져 표본이 안 모이면 `method` 만으로 2차 폴백(아래).

### grade(rec, past)
- `past` = 대상 회차 이전, 판정 끝난(레드/블랙) 회차 목록 (tracker 의 `_Past.before()` 결과. 각 항목에 `pick_method`, `hit`, `tally` 가 있어야 함 — `_past_entry` 에 `tally` 를 추가해라).
- 같은 `bucket_key` 인 최근 `GRADE_WINDOW`(기본 300)판의 적중률 `rate`, 표본 `n` 을 센다. 조커(hit=False 인데 actual=JOKER)는 **제외**하고 센다(등급은 색 맞춤 확률이지 조커 운이 아니다).
- `n < GRADE_MIN_N`(기본 50) 이면 `method` 만으로 다시 센다(폴백). 그래도 `< GRADE_MIN_N` 이면 **'중'**, `why='표본 부족 (n판)'`.
- `rate >= GRADE_STRONG`(기본 0.55) → **'강'**, `rate <= GRADE_WEAK`(기본 0.45) → **'하'**, 그 외 **'중'**.
- 히스테리시스: 직전 판 등급이 '강'이었으면 0.53 까지는 '강' 유지, '하'였으면 0.47 까지 '하' 유지 (`GRADE_HYST` 기본 0.02). 등급이 매 판 깜빡이지 않게. 직전 등급은 `past[-1]` 의 `grade` 를 본다.
- `why` 예: `"색·정꺽 줄 · 표차 3-5 묶음, 최근 312판 56.1%"`.

### config.py 상수
`GRADE_WINDOW=300`, `GRADE_MIN_N=50`, `GRADE_STRONG=0.55`, `GRADE_WEAK=0.45`, `GRADE_HYST=0.02`.

## 작업 2. tracker.py 호출부 교체
- `_use_final()` 마지막에서 `main_grade(...)` 로 `rec['confidence']` 를 만들고 `grade=c['grade']` 를 쓰는 부분을 `grade_calib.grade(rec, past)` 결과로 바꿔라:
  `rec['grade'] = g['grade']`, `rec['prob'] = g['rate']`, `rec['grade_info'] = g`.
- `rec['confidence']` 는 기존 구조(`signals.follow`, `method_rate`, `method_n`)를 화면이 쓰니 **그대로 두되** `confidence['grade']` 도 새 등급으로 덮어라.
- `rec['ultra']` 계산은 남겨도 되지만 등급에는 더 이상 쓰지 않는다.
- `_past_entry` 에 `'tally': rec.get('tally')`, `'grade': rec.get('grade')` 추가.
- `services/storage/prediction_log.py` `pick_record` 에 `grade_info` 의 `key`, `rate`, `n` 을 저장 (`grade_key`, `grade_rate`, `grade_n`).
- `CALC_VERSION` 은 올리지 마라(옛 회차 등급은 그대로 둔다. 재계산 금지 — 어젯밤 시작 지연 사고 참고).

## 작업 3. 화면
- `static/js/views/prediction-view.js`
  - 히어로 등급 칩: `확신 강 (최근 312판 56.1%)` 처럼 근거를 붙인다. 표본 부족이면 `확신 중 (표본 부족)`.
  - `.pd-grade` 클래스는 `g-강`, `g-중`, `g-하` 세 개로. `main.css` 의 `g-초강/g-약/g-높음/g-낮음` 규칙은 `g-강/g-하` 로 정리.
  - '확신 등급별 적중률' 카드(`pd-grades`)는 강/중/하 세 장.
- `services/prediction/summary.py`: `CAL_GRADES = ('강','중','하')`, `_grade_bucket` 은 `rec['grade']` 그대로. 옛 기록의 '초강/약/높음/낮음' 은 `'중'` 으로 접어서 센다.
- `hi` 설명 블록(`heroInfo` 의 `confGauge`)은 그대로 둔다(방식별 최근 성적 게이지).

## 작업 4. 테스트 `tests/test_grade_calib.py`
(a) 같은 키 300판 중 170판 적중(56.7%) → '강'  (b) 130판(43.3%) → '하'  (c) 49판뿐이면 '중' + 표본 부족
(d) 키별 표본 부족이지만 method 만으로 60판 58% 면 '강'(폴백)  (e) 직전 '강'이고 이번 54% 면 '강' 유지, 52% 면 '중'
(f) 조커 판은 분모에서 빠짐.
`python -m pytest tests -q` 전부 통과.

## 하지 말 것
- `main_confidence.py`, `confidence.py`, `recency.stamp_ultra` 삭제 금지 (호출만 등급에서 뺀다).
- 서버 시작 시 전체 재계산을 유발하는 변경 금지.

## 완료 보고
1. 변경 파일  2. pytest 결과  3. 로컬 기동 후 `/api/state` 의 `prediction.next.grade_info` 한 개 예시  4. 등급 분포: 최근 1,000판을 새 규칙으로 매기면 강/중/하가 각각 몇 판인지 (스크립트로 한 번 세서 숫자만)
