# AI 연구 채점표 수정 (Cursor용) — 과적합 규칙이 채택되지 않게

## 배경
`services/research/` 가 채택한 규칙 21개가 전부 "검증 60~69% → 실전 49.7%"였다. 원인은 채점 방식:
세션마다 8개 조건을 캐고 하루 수십 세션이면 수백 가설 중 58% 넘는 것을 고르는데, 동전 던지기로도
2,000판 검증에서 58%를 넘는 가설은 수백 개 중 수십 개 나온다(다중비교). 검증 구간 하나(최근 34%)로는 못 거른다.
이번 작업은 채점을 엄격하게 바꾸고, 채택 뒤에도 바로 투표시키지 않고 실전에서 먼저 지켜보게 하는 것이다.
결과적으로 채택 규칙이 거의 0개가 되어도 그것이 정답이다. 테스트 전부 통과 유지.

## 작업 1. 검증 구간을 둘로 나눠 두 번 다 통과 (services/research/backtest.py)
- `split(rows)` → `(train, test_a, test_b)` 로 바꿔라. 검증 구간(`RESEARCH_TEST_SHARE`)을 **시간 순으로 앞/뒤 절반**으로 나눈다.
- `evaluate(rule, rows)` 는 `train`, `test_a`, `test_b` 세 점수와 각 검증의 p값을 돌려준다. 결과 dict 에 `test`(두 검증 합산)도 남겨 화면·기존 코드 호환을 유지한다.
- `verdict` 통과 조건 (config 상수로 두고 기본값은 아래):
  - 학습: `n ≥ RESEARCH_MIN_TRAIN_N`(30), `rate ≥ RESEARCH_MIN_TRAIN_RATE`(0.55) — 그대로
  - 검증 A·B **각각**: `n ≥ RESEARCH_MIN_TEST_N_HALF`(기본 **15**), `rate ≥ RESEARCH_MIN_TEST_RATE`(기본 **0.58 → 0.60**)
  - 검증 합산 p값: `RESEARCH_MAX_P` 기본 **0.10 → 0.01**
  - 두 검증의 적중률 차이가 `RESEARCH_MAX_TEST_GAP`(기본 **0.15**) 넘으면 탈락 (한쪽 구간에서만 맞은 것)
- 탈락 사유 문자열은 지금처럼 어느 조건에서 떨어졌는지 한국어로.

## 작업 2. 다중비교 보정 (services/research/service.py)
- 세션마다 AI가 낸 가설 수(probe + 최종)를 `n_hyp` 로 세고, `p_value` 판정에 **Bonferroni**: `p * n_hyp ≤ RESEARCH_MAX_P` 일 때만 통과.
  `n_hyp` 는 최소 `RESEARCH_MAX_PROBES + RESEARCH_MAX_RULES`(8+3=11) 로 잡는다(AI가 몇 개 냈든 그 세션에서 고를 수 있었던 수).
- 결과 로그(`research_log.jsonl`)에 `n_hyp` 와 보정된 p 를 기록.

## 작업 3. 그림자 모드 — 채택 후 바로 투표하지 않음 (registry.py, research_analyzer.py, service.py)
- `registry.adopt()` 로 들어온 규칙은 `status='shadow'` 로 시작. `refresh_live()` 가 실전 성적을 `live` 에 쌓는 건 지금과 같다.
- `refresh_live()` 에서: `live.n ≥ RESEARCH_SHADOW_N`(기본 **60**) 이고 `live.rate ≥ RESEARCH_SHADOW_MIN_RATE`(기본 **0.55**) 이면 `status='active'` 로 승격. `live.n ≥ RESEARCH_SHADOW_N` 인데 승격 못 하면 바로 퇴출(`retired_why='그림자 60판 55% 미달'`).
- 승격 뒤에는 기존 규칙(`RESEARCH_LIVE_CHECK_N`=30, `RESEARCH_LIVE_MIN_RATE`=0.50)으로 퇴출 판단하되, `live` 는 승격 시점부터 다시 센다(`promoted_gid` 저장, 승격 전 성적은 `shadow` 키에 보관).
- `services/prediction/research_analyzer.py` 의 `ai_research(ctx)` 는 **`status=='active'` 인 규칙만** 투표한다. shadow 규칙은 성적만 쌓인다.
- 기존 `research_rules.json` 의 `active` 항목은 로드할 때 `status` 가 없으면 `'shadow'` 로 취급하고 `promoted_gid` 는 `adopted_gid` 로 둔다(= 지금 활성 6개도 전부 그림자로 내려가 60판을 다시 증명해야 한다).

## 작업 4. 화면 (static/js/views/research-view.js)
- 규칙 목록에 상태 열 추가: `그림자 (n/60, rate)` / `활성` / `퇴출`. 그림자는 회색.
- 상단 상태 줄에 "검증: A·B 두 구간 각 60%+, p≤0.01(가설 수 보정), 그림자 60판 55%+ 후 투표" 한 줄.

## 작업 5. config.py
새 상수: `RESEARCH_MIN_TEST_N_HALF=15`, `RESEARCH_MAX_TEST_GAP=0.15`, `RESEARCH_SHADOW_N=60`, `RESEARCH_SHADOW_MIN_RATE=0.55`.
기본값 변경: `RESEARCH_MIN_TEST_RATE 0.58→0.60`, `RESEARCH_MAX_P 0.10→0.01`.
(`RESEARCH_EVERY_MIN=360`, `RESEARCH_DAILY_MAX=4`, `STREAK_RESEARCH_AT=99` 는 이미 바꿔 두었다. 건드리지 마라.)

## 작업 6. 테스트
- `tests/test_research.py` 기존 테스트를 새 split/verdict 에 맞게 고치고, 다음을 추가:
  (a) 검증 A 70%·B 50% 인 규칙은 탈락 (gap)  (b) p=0.02, n_hyp=11 이면 탈락, n_hyp=1 이면 통과
  (c) adopt 직후 `ai_research` 가 투표하지 않음  (d) live 60판 56% 면 active 로 승격, 52% 면 퇴출
- `python -m pytest tests -q` 전부 통과.

## 하지 말 것
- AI 프롬프트 문구(`services/research/prompt.py`)는 손대지 마라.
- 규칙 문법(`rules.py`)은 그대로.
- `data/research_rules.json` 을 손으로 고치지 마라. 로드 시 마이그레이션 코드로만.

## 완료 보고
1. 변경 파일 목록  2. pytest 결과  3. 로드 후 기존 활성 규칙 6개의 status 값  4. 새 verdict 로 기존 `research_log.jsonl` 의 과거 채택 21건을 다시 채점하면 몇 건이 통과하는지 (스크립트 한 번 돌려서 숫자만)
