"""환경변수·상수. 다른 모듈은 값을 여기서만 가져온다."""
import os

try:
    from dotenv import load_dotenv
    load_dotenv()
except ImportError:
    pass


def _float(name, default):
    try:
        return float(os.getenv(name, default))
    except (TypeError, ValueError):
        return float(default)


def _int(name, default):
    try:
        return int(os.getenv(name, default))
    except (TypeError, ValueError):
        return int(default)


PORT = _int('PORT', 5000)

# 원본 사이트 (토큰하이로우)
SOURCE_BASE_URL = os.getenv('SOURCE_BASE_URL', 'http://tgame365.com').rstrip('/')
RESULT_JSON_PATH = os.getenv('RESULT_JSON_PATH', '/frame/hilo/result.json')
RESULT_FETCH_TIMEOUT_SEC = _float('RESULT_FETCH_TIMEOUT_SEC', 2.0)
# 다음 결과 예상 시각 주변은 빠르게, 그 외에는 느리게 조회 (원본 파일은 약 1초마다 다시 기록됨)
POLL_FAST_SEC = _float('POLL_FAST_SEC', 0.1)
POLL_SLOW_SEC = _float('POLL_SLOW_SEC', 0.5)
POLL_FAST_BEFORE_SEC = _float('POLL_FAST_BEFORE_SEC', 2.0)
POLL_FAST_AFTER_SEC = _float('POLL_FAST_AFTER_SEC', 3.0)

# 원본 Socket.IO (v2, Engine.IO 3). 로그인 후 게임 페이지가 hilo.ready()에 넘기는 주소. 비우면 사용 안 함.
UPSTREAM_SOCKET_URL = os.getenv('UPSTREAM_SOCKET_URL', '').strip()
UPSTREAM_SOCKET_SERVICE = os.getenv('UPSTREAM_SOCKET_SERVICE', 'hilo')
UPSTREAM_RECONNECT_MAX_SEC = _float('UPSTREAM_RECONNECT_MAX_SEC', 10.0)

# 게임 규칙
DEFAULT_ROUND_SEC = 21.03    # 결과→다음 결과 실측(43회차 21.033초). 추정이 모이기 전 임시값
ROUND_CLOCK_WINDOW = _int('ROUND_CLOCK_WINDOW', 40)   # 주기 추정에 쓰는 최근 회차 수
# 카드 오픈은 새 카드 수신 시각으로 자동 측정.
# 배팅 마감은 카드 오픈 N초 전, 배팅 시작은 카드 오픈 M초 뒤. 화면 버튼으로 다시 잴 수 있음.
BET_CLOSE_BEFORE_CARD_OPEN_SEC = _float('BET_CLOSE_BEFORE_CARD_OPEN_SEC', 3.0)
BET_START_AFTER_CARD_OPEN_SEC = _float('BET_START_AFTER_CARD_OPEN_SEC', 8.0)
EVENT_CALIBRATION_SAMPLES = _int('EVENT_CALIBRATION_SAMPLES', 10)
COMPARE_OFFSET = 15          # 정/꺽: 회차 N 카드 vs 회차 N-15 카드

# 회차 기록 보관 (JSON Lines, 무제한). Railway에서는 볼륨을 DATA_DIR에 붙여야 재배포 후에도 남는다
DATA_DIR = os.getenv('DATA_DIR', os.path.join(os.path.dirname(os.path.abspath(__file__)), 'data'))
ROUND_LOG_FILE = os.path.join(DATA_DIR, 'rounds.jsonl')
LEGACY_RESULTS_FILE = os.path.join(DATA_DIR, 'results.json')
MEMORY_MAX = _int('MEMORY_MAX', 20000)           # 서버 메모리에 올려 두는 최근 회차 수 (파일은 전부 보관)
SEND_RESULTS = _int('SEND_RESULTS', 300)         # 브라우저로 보내는 카드 수
FLOW_SEND_MAX = _int('FLOW_SEND_MAX', 2000)      # 브라우저로 보내는 정/꺽 흐름 칸 수
ANALYSIS_WINDOW = _int('ANALYSIS_WINDOW', 300)   # 실시간 줄·덩어리·퐁당 표시에 쓰는 최근 회차 수

# 줄 높이 분석
HEIGHT_PHASE_RUNS = _int('HEIGHT_PHASE_RUNS', 8)              # 국면 판단에 쓰는 최근 완료 구간 수
HEIGHT_HIGH_LINE_RATIO = _float('HEIGHT_HIGH_LINE_RATIO', 0.5)  # 그중 줄(2개 이상) 비율이 이 이상이면 '줄 나오는 구간'
HEIGHT_TREND_LINES = _int('HEIGHT_TREND_LINES', 6)            # 길어짐/짧아짐 추세에 쓰는 최근 줄 수 (퐁당 제외)
HEIGHT_SEND_RUNS = _int('HEIGHT_SEND_RUNS', 60)               # 화면 높이 그래프에 보내는 구간 수

# 색 줄 → 정/꺽 영향 분석
RUN_IMPACT_WINDOW = _int('RUN_IMPACT_WINDOW', 3000)   # 통계에 쓰는 최근 회차 수
RUN_IMPACT_LENGTH_CAP = _int('RUN_IMPACT_LENGTH_CAP', 6)  # 이 길이 이상 색 줄은 한 묶음(N+)으로 센다
RUN_IMPACT_RECENT = _int('RUN_IMPACT_RECENT', 12)     # 화면에 보여주는 최근 같은 길이 색 줄 수

# 최근 N판 패턴 찾기·검증
PATTERN_WINDOW = _int('PATTERN_WINDOW', 100)          # 패턴을 찾는 최근 회차 수
PATTERN_TEST_ROUNDS = _int('PATTERN_TEST_ROUNDS', 100)  # 검증하는 최근 회차 수 (각 칸은 직전 PATTERN_WINDOW 회차로만 예측)
PATTERN_MAX_CONTEXT = _int('PATTERN_MAX_CONTEXT', 4)  # 규칙 문맥 최대 길이 (직전 k개)
PATTERN_MIN_SUPPORT = _int('PATTERN_MIN_SUPPORT', 4)  # 규칙으로 인정하는 최소 표본 수
PATTERN_MIN_CONF = _float('PATTERN_MIN_CONF', 0.7)    # 규칙으로 인정하는 최소 쏠림 비율
PATTERN_RULE_LIMIT = _int('PATTERN_RULE_LIMIT', 6)    # 화면에 보여주는 규칙 수
PATTERN_MAX_PERIOD = _int('PATTERN_MAX_PERIOD', 6)    # 확인하는 반복 주기 최대 칸 수
PATTERN_LENGTH_CAP = _int('PATTERN_LENGTH_CAP', 4)    # 줄 길이 기호 상한 (4 이상은 '4+')
PATTERN_MIN_TESTS = _int('PATTERN_MIN_TESTS', 15)     # 판정에 필요한 최소 검증 수
PATTERN_EDGE = _float('PATTERN_EDGE', 0.08)           # 검증 적중률이 기준보다 이만큼 높으면 '패턴 있음'

# 색 예측 (분석기 투표)
PREDICTION_LOG_FILE = os.path.join(DATA_DIR, 'predictions.jsonl')      # 메인 예측 픽만
ANALYZER_VOTES_FILE = os.path.join(DATA_DIR, 'analyzer_votes.jsonl')   # 분석기별 투표
PREDICT_WINDOW = _int('PREDICT_WINDOW', 100)            # 분석기가 보는 직전 회차 수
PREDICT_MIN_HISTORY = _int('PREDICT_MIN_HISTORY', 30)   # 이만큼 기록이 쌓여야 예측 시작
PREDICT_MIN_SAMPLES = _int('PREDICT_MIN_SAMPLES', 3)    # 분석기가 판단하는 최소 과거 사례 수
PREDICT_BACKFILL = _int('PREDICT_BACKFILL', 1000)       # 실시간 예측이 없던 최근 회차를 재현해 채우는 범위
PREDICT_TIEBREAK_RECENT = _int('PREDICT_TIEBREAK_RECENT', 30)  # 동점일 때 보는 분석기 최근 투표 수
PREDICT_STATS_RECENT = _int('PREDICT_STATS_RECENT', 100)  # '최근 승률' 계산 회차 수
PREDICT_RECENT_SEND = _int('PREDICT_RECENT_SEND', 40)   # 화면에 보내는 최근 예측 결과 수
BET_RECENT_N = _int('BET_RECENT_N', 50)                # 상단 '최근 N판 성적' (쉼 제외, 조커 = 패)
PREDICT_HISTORY_SEND = _int('PREDICT_HISTORY_SEND', 50)  # 예측 히스토리 표 한 번에 보내는 행 수
PREDICT_HISTORY_MAX = _int('PREDICT_HISTORY_MAX', 500)   # 히스토리 API 한 번 요청 최대 행 수

# 줄 높이 모양 분석 (퐁당 사이 줄 높이들)
SHAPE_WINDOW = _int('SHAPE_WINDOW', 3000)        # 모양 사전을 만드는 최근 회차 수 (예시가 많을수록 좋음)
SHAPE_MIN_SAMPLES = _int('SHAPE_MIN_SAMPLES', 3)  # 같은 모양 최소 사례 수
SHAPE_EXAMPLES = _int('SHAPE_EXAMPLES', 8)        # 화면에 보여주는 같은 모양 예시 수
SHAPE_LIBRARY_TOP = _int('SHAPE_LIBRARY_TOP', 12)  # 화면에 보여주는 자주 나온 모양 수

# 줄·덩어리 흐름 예측 (묶음 = 퐁당 사이 줄들)
GROUP_WINDOW = _int('GROUP_WINDOW', 600)          # 묶음 순서를 보는 최근 회차 수 (최근 흐름 위주)
GROUP_CONTEXT_MAX = _int('GROUP_CONTEXT_MAX', 4)  # 비교하는 직전 묶음 수 최대
GROUP_MIN_SAMPLES = _int('GROUP_MIN_SAMPLES', 3)  # 최소 사례 수
GROUP_RECENT = _int('GROUP_RECENT', 12)           # 화면에 보여주는 최근 묶음 수

# 그림 반복 (레드·블랙이 만든 모양 = 색 구분 없는 구간 길이 순서가 최근에 되풀이됐는지)
PICTURE_WINDOW = _int('PICTURE_WINDOW', 300)      # 최근 몇 회차 안에서 찾을지 (같은 날 반복 위주)
PICTURE_K_MAX = _int('PICTURE_K_MAX', 5)          # 그림 최대 길이 (끝난 구간 수)
PICTURE_K_MIN = _int('PICTURE_K_MIN', 2)          # 그림 최소 길이
PICTURE_CAP = _int('PICTURE_CAP', 3)              # 이 길이 이상 구간은 같게 봄 (3 = 3개·4개·5개 줄을 '3+'로)
PICTURE_MIN_N = _int('PICTURE_MIN_N', 3)          # 같은 그림 최소 반복 수
PICTURE_MIN_RATE = _float('PICTURE_MIN_RATE', 0.75)  # 한쪽(이어짐/꺾임) 쏠림 최소 비율
# [사용자 요청 2026-12-25] 전환 그림 (덩어리↔퐁당) 채굴기
TURN_HISTORY = _int('TURN_HISTORY', 6000)        # 같은 그림을 찾는 직전 회차 수
TURN_K = _int('TURN_K', 2)                       # 그림 = 끝난 줄 K개 + 지금 줄
TURN_CAP = _int('TURN_CAP', 5)                   # 이 길이 이상 줄은 같게 봄 (덩어리)
TURN_WINDOW = _int('TURN_WINDOW', 80)            # 같은 그림 최근 몇 번까지 셀지
TURN_MIN_N = _int('TURN_MIN_N', 12)              # 표본 최소
TURN_MIN_RATE = _float('TURN_MIN_RATE', 0.62)    # 한쪽(이어감/꺾임) 쏠림 최소 비율
PICTURE_LIB_K = _int('PICTURE_LIB_K', 4)          # '자주 나온 그림' 목록의 그림 길이
PICTURE_LIB_TOP = _int('PICTURE_LIB_TOP', 10)     # '자주 나온 그림' 목록 수
PICTURE_EXAMPLES = _int('PICTURE_EXAMPLES', 8)    # 화면에 보여주는 같은 그림 예시 수
# 초강은 오늘 나온 특정 그림만. 끝난 줄 4개 이상. 짧은 조각과 어제 그림은 넣지 않는다.
EXACT_K_MIN = _int('EXACT_K_MIN', 4)
# 쏠림이 75%에 못 닿아도, 오늘 이 그림(왼쪽 = 최신 길이)이 이 번째로 나오면 지금 색. 초강은 아니다.
EXACT_RIDE_PICTURES = ((2, 1, 2, 1, 1),)
EXACT_RIDE_FROM = _int('EXACT_RIDE_FROM', 3)
# 내가 적은 그림: 왼쪽=최신. 오늘 + 최근 N장에서 이어짐/꺾임을 세고, 저장한 그림만 픽에 반영.
PICTURE_NOTE_RECENT = _int('PICTURE_NOTE_RECENT', 800)
PICTURE_NOTES_FILE = os.path.join(DATA_DIR, 'picture_notes.json')
DESK_FILE = os.path.join(DATA_DIR, 'remote_desk.json')
CASH_LEDGER_FILE = os.path.join(DATA_DIR, 'cash_ledger.jsonl')
BET_LOG_FILE = os.path.join(DATA_DIR, 'bet_log.jsonl')

# 실시간 감지: 그림(모양 위주) · 규칙 · 연속줄. 그림 픽의 75% 문턱보다 앞서 흐름을 알아챈다.
REGIME_TAIL = _int('REGIME_TAIL', 4)                  # 지금 그림으로 보는 끝난 줄 개수
REGIME_SEARCH = _int('REGIME_SEARCH', 48)            # 그 그림을 찾는 최근 끝난 줄 수
REGIME_RULE_PAST = _int('REGIME_RULE_PAST', 5)       # 같은 그림이 이 횟수 이상 먼저 나왔으면 규칙. 길면 과거 표본이 적어 자동 제외 → 강 남발 방지
REGIME_USE_N = _int('REGIME_USE_N', 4)               # 그림으로 색을 바꿀 최소 표본 (적으면 우연이라 색 안 바꿈)
REGIME_USE_RATE = _float('REGIME_USE_RATE', 0.60)    # 이어짐/꺾임이 이 비율 이상이면 그 색을 쓴다
REGIME_RUN_LEN = _int('REGIME_RUN_LEN', 3)           # 지금 줄이 이 길이 이상이면 연속줄 후보
REGIME_RUN_OF = _int('REGIME_RUN_OF', 3)             # 직전 몇 구간을 보는지
REGIME_RUN_NEED = _int('REGIME_RUN_NEED', 2)         # 그중 이 개수 이상이 긴 줄이면 연속줄

# 15장 색 밸런스 (화면에 보이는 15장 = 정/꺽 비교 범위)
BALANCE_WINDOW = _int('BALANCE_WINDOW', 15)
BALANCE_PIVOT = _int('BALANCE_PIVOT', 7)          # 최근에서 이 번째 카드 가중치 = 가장 최근 카드의 절반
BALANCE_PHASE_DIFF = _int('BALANCE_PHASE_DIFF', 3)    # 빨강-검정 차이가 이 이상이면 빨강판/검정판
BALANCE_TREND_BACK = _int('BALANCE_TREND_BACK', 5)    # 몇 장 전 15장과 비교해 늘었는지/줄었는지
BALANCE_TREND_MIN = _int('BALANCE_TREND_MIN', 2)      # 한 색 개수가 이만큼 줄면 '줄어드는 색'
BALANCE_LONG = _int('BALANCE_LONG', 4)                # 이 길이 이상이면 장줄 (기울기가 유지된 상태)
BALANCE_DECAY = _float('BALANCE_DECAY', 0.5)          # 이 간격마다 과거 장줄 가중치가 반이 됨
BALANCE_DECAY_SPAN = _int('BALANCE_DECAY_SPAN', 400)  # 가중치가 반이 되는 회차 간격
BALANCE_TURN_MIN_N = _int('BALANCE_TURN_MIN_N', 4)    # 장줄·가운데 표본이 이보다 적으면 이탈 판단 안 함
BALANCE_MIDDLE_GAP = _int('BALANCE_MIDDLE_GAP', 1)    # 빨강·검정 차이가 이 이하면 가운데 (7:8, 8:7)
BALANCE_MIDDLE_ASK = _int('BALANCE_MIDDLE_ASK', 4)    # 가운데가 이 장수 이상이면 AI 가 흐름을 읽는다
BALANCE_SERIES = _int('BALANCE_SERIES', 40)           # 화면에 보여줄 밸런스 흐름 길이
BALANCE_VERIFY_WINDOW = _int('BALANCE_VERIFY_WINDOW', 3000)  # 밸런스 규칙 검증에 쓰는 회차 수
BALANCE_GROW_HISTORY = _int('BALANCE_GROW_HISTORY', 600)  # 늘어나는 색 덮기가 보는 최근 회차 (길면 수집·시계가 밀림)
BALANCE_OPP_LOOK = _int('BALANCE_OPP_LOOK', 5)            # 반대색 줄/낱개 버릇을 볼 끝난 반대 줄 수
BALANCE_OPP_LINE_EDGE = _int('BALANCE_OPP_LINE_EDGE', 2)  # 줄 횟수가 낱개보다 이만큼 많으면 줄 버릇
PONG_SHORT_WINDOW = _int('PONG_SHORT_WINDOW', 200)        # 짧은 퐁당·갑자기 김을 볼 최근 카드 수
PONG_SHORT_LOOK = _int('PONG_SHORT_LOOK', 4)              # 최근 끝난 퐁당 몇 개를 볼지
PONG_SHORT_MAX = _int('PONG_SHORT_MAX', 3)                # 이 이하면 '짧게 가는 국면'

# 최근 줄/퐁당 추세 (같은 색이 이어지는 비율)
MOMENTUM_WINDOW = _int('MOMENTUM_WINDOW', 20)
MOMENTUM_HIGH = _float('MOMENTUM_HIGH', 0.6)          # 이 이상이면 줄 추세 → 같은 색
MOMENTUM_LOW = _float('MOMENTUM_LOW', 0.4)            # 이 이하면 퐁당 추세 → 색 바뀜

# 흐름 로테이션 (긴 퐁당 → 짧은 퐁당 → 짧은 줄 → 긴 줄 같은 흐름 조각의 순서)
ROT_PONG_LONG = _int('ROT_PONG_LONG', 4)      # 1개짜리가 이만큼 연속이면 긴 퐁당
ROT_LINE_LONG = _int('ROT_LINE_LONG', 4)      # 같은 색이 이만큼 이상이면 긴 줄
ROT_CONTEXT = _int('ROT_CONTEXT', 2)          # 직전 몇 개 조각의 순서로 찾을지 (표본 부족하면 줄여 감)
ROT_MIN_SAMPLES = _int('ROT_MIN_SAMPLES', 3)  # 판단에 필요한 최소 사례 수
ROT_RECENT = _int('ROT_RECENT', 24)           # 화면에 보여줄 최근 조각 수

# 종합 픽 (유리한 분석기만 골라 가중 합산)
ENS_RECENT = _int('ENS_RECENT', 60)            # 분석기 승률에 쓰는 최근 판단 수
ENS_LOOKBACK = _int('ENS_LOOKBACK', 400)       # 거슬러 보는 최대 회차 수
ENS_DECAY = _float('ENS_DECAY', 0.97)          # 한 판 오래될 때마다 곱하는 가중치 (최근 추세 우선)
ENS_PRIOR = _float('ENS_PRIOR', 8)             # 표본이 적을 때 50%(또는 전체 승률) 쪽으로 당기는 세기
ENS_MIN_RATE = _float('ENS_MIN_RATE', 0.53)    # 이 승률 이상인 분석기만 '유리'로 사용
ENS_MIN_N = _int('ENS_MIN_N', 10)              # 유리 판정에 필요한 최소 판단 수
ENS_PAIR_MIN_RATE = _float('ENS_PAIR_MIN_RATE', 0.58)  # 교집합 보너스 최소 승률
ENS_PAIR_MIN_N = _int('ENS_PAIR_MIN_N', 10)    # 교집합 보너스 최소 일치 수
# 확신 = 픽이 지금 색을 따르고, 그 픽을 낸 방식의 최근 적중률이 기준 이상이면 높음
CONF_METHOD_WINDOW = _int('CONF_METHOD_WINDOW', 30)  # 방식별 최근 몇 판을 볼지
CONF_METHOD_MIN_N = _int('CONF_METHOD_MIN_N', 12)    # 이보다 적으면 높음으로 올리지 않음
CONF_METHOD_RATE = _float('CONF_METHOD_RATE', 0.52)  # 따라가기 + 이 적중률 이상 → 높음
# 화면 등급 = 같은 묶음(방식·표차)의 최근 실적 적중률
GRADE_WINDOW = _int('GRADE_WINDOW', 300)
GRADE_MIN_N = _int('GRADE_MIN_N', 120)   # 강/하 판정에 필요한 최소 표본. 적으면 우연이라 중 유지 → 강 남발 방지
GRADE_STRONG = _float('GRADE_STRONG', 0.56)
GRADE_WEAK = _float('GRADE_WEAK', 0.45)
GRADE_REBOUND_STRONG = _float('GRADE_REBOUND_STRONG', 0.53)  # 3·4연패 반등 자리에서만 강 (검증된 엣지 ~54%)
GRADE_HYST = _float('GRADE_HYST', 0.02)
GRADE_PONG_HIGH = _float('GRADE_PONG_HIGH', 0.6)  # 직전 20장 끝난 구간 중 1짜리(퐁당) 비율
GRADE_PONG_LOW = _float('GRADE_PONG_LOW', 0.3)
PONG_WATCH_MIN = _int('PONG_WATCH_MIN', 6)   # 긴 퐁당 감시(시험용): 번갈아 이만큼 나오면 꺾기를 기록만 한다
# 지문 대비 감시(시험용, 기록만). 최근 끝난 줄 K개+현재 줄이 최근 LOOKBACK 안에서 MIN_N번 이상 나오고 SHARE 이상 쏠리면 그쪽
FLOW_K = _int('FLOW_K', 4)
FLOW_CAP = _int('FLOW_CAP', 5)
FLOW_WIN = _int('FLOW_WIN', 60)
FLOW_LOOKBACK = _int('FLOW_LOOKBACK', 300)
FLOW_MIN_N = _int('FLOW_MIN_N', 5)
FLOW_SHARE = _float('FLOW_SHARE', 0.75)
# 동적 꺾기 기준(시험용): 최근 N개 끝난 줄 평균 길이를 기준으로, 지금 줄이 미만이면 따라가기 이상이면 꺾기
DYN_CUT_WINDOW = _int('DYN_CUT_WINDOW', 30)
DYN_CUT_MIN_RUNS = _int('DYN_CUT_MIN_RUNS', 8)
# 복사구간 감시(시험용, 기록만): 최근 COPY_LEN장 색배열이 최근 COPY_LOOKBACK장에서 COPY_MIN_N번 이상 똑같이 나오고 COPY_SHARE 이상 쏠리면 그 다음 색
COPY_LEN = _int('COPY_LEN', 6)
COPY_LOOKBACK = _int('COPY_LOOKBACK', 400)
COPY_MIN_N = _int('COPY_MIN_N', 4)
COPY_SHARE = _float('COPY_SHARE', 0.70)
# 줄높이배열 감시(시험용, 기록만): 끝난 줄 HSEQ_K개가 등차수열이면 다음 줄 예상높이로 지금 줄 미만이면 따라가기 이상이면 꺾기
HSEQ_K = _int('HSEQ_K', 3)
HSEQ_MAX = _int('HSEQ_MAX', 8)
# 현재 모양 읽기+과거 기억(예측 아님, 표시용): 최근 SHAPE_K개 끝난 줄+현재 줄 지문이 과거에 몇 번 나왔고 다음이 이어짐/꺾임이었는지
SHAPE_K = _int('SHAPE_K', 3)
SHAPE_CAP = _int('SHAPE_CAP', 5)
SHAPE_LOOKBACK = _int('SHAPE_LOOKBACK', 3000)
SHAPE_MIN_N = _int('SHAPE_MIN_N', 8)
SHAPE_RECENT = _int('SHAPE_RECENT', 30)   # 같은 모양의 '가장 최근' 발생분만 이만큼 써서 통계 (패턴이 바뀌므로 최근 위주)
SHAPE_COLOR = _int('SHAPE_COLOR', 1)   # 1=줄 색깔도 구분(빨강 줄/검정 줄 따로), 0=색 무시하고 길이만
# 예전 순위형 확신(참고·보정용 상수 — 메인 픽 확신에는 안 씀)
CONF_STRONG_TOP = _float('CONF_STRONG_TOP', 0.10)
CONF_MID_TOP = _float('CONF_MID_TOP', 0.35)
CONF_MIN_N = _int('CONF_MIN_N', 30)
CONF_WINDOW = _int('CONF_WINDOW', 300)
# 쉬기: 1위·2위 방식 점수차가 SKIP_GAP 미만인 판끼리, 그 이상인 판끼리 이전 적중률만 본다.
# 그 묶음이 SKIP_MIN_N 판을 넘고 적중률이 SKIP_MAX_RATE 미만일 때만 쉼. 다음 판에서 다시 센다.
# 50%에 붙으면 좁은 점수차 판이 계속 쉬어 게임이 진행되지 않는다. 47% 미만일 때만 쉰다.
# 연패 횟수, 확신 등급, 보류 비율로는 쉬지 않는다.
SKIP_ENABLED = _int('SKIP_ENABLED', 0)   # 쉼은 적중률을 못 올리고 판만 줄여 끔(쉰 판도 50%). 다시 켜려면 1
SKIP_GAP = _float('SKIP_GAP', 0.03)
SKIP_MIN_N = _int('SKIP_MIN_N', 80)
SKIP_MAX_RATE = _float('SKIP_MAX_RATE', 0.47)
SKIP_WINDOW = _int('SKIP_WINDOW', 20)                    # 화면에 보여줄 최근 쉼 횟수 창
# 참고 표시: 점수가 비슷했던 과거 회차의 실제 적중률
CONF_NEIGHBORS = _int('CONF_NEIGHBORS', 60)          # 점수가 가장 가까운 과거 회차 몇 개로 볼지
CONF_PRIOR = _int('CONF_PRIOR', 10)                  # 표본이 적을수록 50% 쪽으로 당김

ENS_INVERT = _int('ENS_INVERT', 0)             # 1 = 계속 틀리는 분석기(승률 ≤ 1-ENS_MIN_RATE)는 반대 색으로 사용
ENS_PAIR_BONUS = _int('ENS_PAIR_BONUS', 0)     # 1 = 교집합 보너스 사용
# 메인 픽 가중 투표 (덮어쓰기 사슬 대신)
FINAL_VOTE_RECENT = _int('FINAL_VOTE_RECENT', 60)
FINAL_VOTE_DECAY = _float('FINAL_VOTE_DECAY', 0.97)
FINAL_VOTE_PRIOR = _float('FINAL_VOTE_PRIOR', 8)
FINAL_VOTE_MIN_N = _int('FINAL_VOTE_MIN_N', 20)

# 방식 자동 전환 (틀리면 최근 잘 맞는 방식으로 바꿈)
SWITCH_RECENT = _int('SWITCH_RECENT', 20)          # 방식별 최근 성적에 쓰는 회차 수
SWITCH_DECAY = _float('SWITCH_DECAY', 0.9)         # 최근 회차일수록 크게
SWITCH_PRIOR = _float('SWITCH_PRIOR', 4)           # 표본 적을 때 50% 쪽 보정
SWITCH_LOSE_STREAK = _int('SWITCH_LOSE_STREAK', 3)  # 지금 방식이 이만큼 연패하면 전환
SWITCH_MARGIN = _float('SWITCH_MARGIN', 0.08)      # 다른 방식이 이만큼 앞서면 전환
# 연패 직후 종합↔종합반대, 따라가기↔꺾기처럼 자기 반대로 갈아타면 맞던 쪽이 바로 틀린다
SWITCH_BLOCK_INVERSE = _int('SWITCH_BLOCK_INVERSE', 1)
# 줄이 쏟아지는 구간: 최근 끝난 줄 중 긴 줄이 많으면, 진행 중인 줄은 꺾지 않고 따라간다
RIDE_RECENT = _int('RIDE_RECENT', 4)             # 1장짜리를 뺀 최근 줄 몇 개
RIDE_LONG = _int('RIDE_LONG', 3)                 # 이 길이 이상이면 긴 줄
RIDE_NEED = _int('RIDE_NEED', 2)                 # 그중 긴 줄이 이 개수 이상이면 쏟아지는 판
RIDE_MIN_RUN = _int('RIDE_MIN_RUN', 2)           # 지금 줄이 이 길이 이상일 때만 따라감
RIDE_AFTER = _int('RIDE_AFTER', 4)               # 이 길이 이상이면 장줄. 직후 줄은 과거 길이를 따른다
# 낮게 구간이 이어지다 장줄이 나오고, 장줄 뒤에는 다시 낮아지는 하루 리듬. 오늘 것을 과거보다 먼저 본다.
RHYTHM_LONG = _int('RHYTHM_LONG', 4)             # 이 길이 이상이면 장줄
RHYTHM_LOW_MAX = _int('RHYTHM_LOW_MAX', 2)       # 이 길이 이하는 낮게
RHYTHM_DUE = _float('RHYTHM_DUE', 0.75)          # 낮게가 보통 길이의 이 비율에 닿으면 장줄이 나올 수 있다
RHYTHM_MIN_LOW = _int('RHYTHM_MIN_LOW', 3)       # 이보다 짧은 낮게는 아직 '어느정도'가 아니다
# 15장 흐름에서 앞뒤가 같이 메인보다 나은 분석기만 메인 픽에 앉힌다.
# 긴 줄 떨어짐 → 색 줄 이어짐 (앞 +13, 뒤 +7). 보통 → 줄·덩어리 흐름 정/꺽 (앞 +19, 뒤 +7).
# 긴 줄 붙임·퐁당 줄·낮은 줄 연속은 뒤에서 부호가 뒤집혀 픽을 유지한다.
FLOW_ASSIGN = {
    'long_drop': 'color_run',
    'plain': 'group_match',
}
# 15장을 먼저 보고 30장까지 넓힌다. 뒤쪽(예전 15)이 긴 줄인데 앞 15가 짧은 줄·퐁당이면 지금 색.
WIDE_FLOW_NEAR = _int('WIDE_FLOW_NEAR', 15)
WIDE_FLOW_FAR = _int('WIDE_FLOW_FAR', 30)
WIDE_FLOW_LONG = _int('WIDE_FLOW_LONG', 4)       # 이 길이 이상이면 긴 줄
WIDE_FLOW_LOW = _int('WIDE_FLOW_LOW', 2)         # 이 길이 이하면 짧은 줄
WIDE_FLOW_LOOK = _int('WIDE_FLOW_LOOK', 6)       # 구간마다 끝난 줄 몇 개로 흐름을 볼지
# 검정/빨강 줄 위주. 15→30→50으로 넓혀 기록하고, 15 위주가 50과 안 싸우면 지금 그 색을 탄다.
COLOR_LINE_WINDOWS = (15, 30, 50)
COLOR_LINE_LONG = _int('COLOR_LINE_LONG', 3)     # 이 길이 이상 줄은 온전히 셈
COLOR_LINE_RATIO = _float('COLOR_LINE_RATIO', 1.5)  # 한쪽이 다른 쪽의 이 배 이상이면 위주
COLOR_LINE_MIN = _float('COLOR_LINE_MIN', 4.0)   # 위주로 보려면 점수 하한
# 조커 위험 표시. 자동 쉼은 하지 않고, 최근 창에 더 무게를 둔다.
JOKER_NEAR = _int('JOKER_NEAR', 50)
JOKER_MID = _int('JOKER_MID', 150)
JOKER_FAR = _int('JOKER_FAR', 800)
JOKER_W_NEAR = _float('JOKER_W_NEAR', 4.0)
JOKER_W_MID = _float('JOKER_W_MID', 2.0)
JOKER_W_FAR = _float('JOKER_W_FAR', 1.0)
JOKER_CLUSTER_GAP = _int('JOKER_CLUSTER_GAP', 3)  # 이 칸 안에 조커가 두 번이면 뭉침
JOKER_WARN_RATIO = _float('JOKER_WARN_RATIO', 1.5)   # 가중 비율이 전체의 이 배면 주의
JOKER_HIGH_RATIO = _float('JOKER_HIGH_RATIO', 2.5)   # 이 배면 높음
# 길게-짧게가 반복되면 그 길이까지 줄을 따라가고, 채워지면 색을 바꾼다.
# 끊김 길이는 최근 WAVE_BREAK_WINDOW 판의 끝난 줄로 잡고, 최근 줄일수록 WAVE_BREAK_WEIGHT 배.
WAVE_READS = _int('WAVE_READS', 10)            # 오늘 2장 덩어리용 시간 칸 수
WAVE_MIN_LINE = _int('WAVE_MIN_LINE', 3)       # 이 길이부터 끊김 표본 줄. 한 장짜리는 넣지 않는다
WAVE_NEAR = _int('WAVE_NEAR', 6)               # 주변에 보여 줄 끝난 줄 수
WAVE_CHUNK = _int('WAVE_CHUNK', 2)             # 낮은 덩어리의 줄 길이. 2222 는 이 길이가 이어진 것
WAVE_CHUNK_NEED = _int('WAVE_CHUNK_NEED', 3)   # 오늘 이 길이 줄이 이만큼 이어지면 그 덩어리를 탄다
WAVE_HOLD_RUNS = _int('WAVE_HOLD_RUNS', 6)     # 끝난 줄이 이만큼 모두 2장 이상이면 줄만 이어지는 덩어리
WAVE_HOLD_FROM = _int('WAVE_HOLD_FROM', 1)     # 그 덩어리에서는 첫 장부터 끊지 않고 지금 색
WAVE_BREAK_WINDOW = _int('WAVE_BREAK_WINDOW', 50)  # 끊김 길이를 볼 최근 카드 수
WAVE_BREAK_MIN_N = _int('WAVE_BREAK_MIN_N', 3)     # 끝난 줄 표본이 이보다 적으면 끊김 없음
WAVE_BREAK_WEIGHT = _float('WAVE_BREAK_WEIGHT', 1.2)  # 최근 줄일수록 이만큼씩 더 무겁게
# 퐁당 6줄이 방금 끝난 줄 하나로 긴 줄 6줄이 되면, 진행 중인 그 줄은 지금 색.
FLOW_EXIT_WINDOW = _int('FLOW_EXIT_WINDOW', 6)
FLOW_EXIT_LONG = _int('FLOW_EXIT_LONG', 3)         # 이 길이 이상이면 긴 줄
FLOW_EXIT_LONG_NEED = _int('FLOW_EXIT_LONG_NEED', 3)  # 최근 6줄 중 긴 줄이 이만큼이고 한 장보다 많으면 긴 줄 흐름
FLOW_EXIT_CHOP_NEED = _int('FLOW_EXIT_CHOP_NEED', 4)  # 6줄 중 한 장이 이만큼이고 긴 줄보다 많으면 퐁당
# 끝난 줄이 줄 위주인데 지금 줄도 이미 길면, 꺾지 않고 지금 색.
LINE_HOLD_RUN = _int('LINE_HOLD_RUN', 3)           # 진행 중 줄이 이만큼이면 유지
LINE_HOLD_LOOK = _int('LINE_HOLD_LOOK', 6)         # 최근 끝난 줄 몇 개를 볼지
LINE_HOLD_MIN_DONE = _int('LINE_HOLD_MIN_DONE', 3)  # 끝난 줄이 이만큼은 있어야 함
LINE_HOLD_NEED = _int('LINE_HOLD_NEED', 3)         # 그중 2장 이상 줄이 이만큼이면 줄 국면
TAIL_MIN_N = _int('TAIL_MIN_N', 20)              # 14·15 같은색 규칙 최소 표본
TAIL_SHARE = _float('TAIL_SHARE', 0.60)          # 이 비율 이상일 때만 정/꺽 규칙을 쓴다
# 나올 픽: 최근 50회 > 최근 100회 > 전체. 오늘 > 어제, 같은 오전/오후 > 다른 쪽.
RECENT_NEAR = _int('RECENT_NEAR', 50)
RECENT_MID = _int('RECENT_MID', 100)
RECENT_HISTORY = _int('RECENT_HISTORY', 9000)    # 어제까지 보려는 카드 수 (하루 약 4100회)
RECENT_W_NEAR = _float('RECENT_W_NEAR', 4.0)
RECENT_W_MID = _float('RECENT_W_MID', 2.0)
RECENT_W_ALL = _float('RECENT_W_ALL', 1.0)
RECENT_W_TODAY = _float('RECENT_W_TODAY', 2.0)
RECENT_W_YESTERDAY = _float('RECENT_W_YESTERDAY', 1.0)
RECENT_W_OLDER_DAY = _float('RECENT_W_OLDER_DAY', 0.5)
RECENT_W_SAME_HALF = _float('RECENT_W_SAME_HALF', 2.0)
RECENT_W_OTHER_HALF = _float('RECENT_W_OTHER_HALF', 1.0)
RECENT_MIN_NEAR = _int('RECENT_MIN_NEAR', 6)
RECENT_MIN_MID = _int('RECENT_MIN_MID', 8)
RECENT_MIN_ALL = _int('RECENT_MIN_ALL', 8)
RECENT_CLEAR = _float('RECENT_CLEAR', 0.06)      # 창 가중 평균이 이만큼 한쪽으로 기울면 픽에 반영
# 색이 막 바뀐 직후(왼쪽 1칸). 비슷한 15장으로 올릴지 멈출지 정한다. 완전히 같지 않아도 된다.
SIMILAR_HISTORY = _int('SIMILAR_HISTORY', 42000)  # 10일 안쪽을 보려고 보는 카드 수
SIMILAR_MIN = _float('SIMILAR_MIN', 0.72)         # 15장 가중 겹침이 이 이상이면 비슷한 그림
SIMILAR_MARGIN = _float('SIMILAR_MARGIN', 0.55)   # 올림/멈춤 가중이 이 비율 이상일 때만 색을 바꿈
SIMILAR_MIN_WEIGHT = _float('SIMILAR_MIN_WEIGHT', 3.0)
SIMILAR_NEAR_DAYS = _int('SIMILAR_NEAR_DAYS', 5)  # 이 날수까지가 10일보다 무겁다
SIMILAR_FAR_DAYS = _int('SIMILAR_FAR_DAYS', 10)
SIMILAR_W_NEAR_DAYS = _float('SIMILAR_W_NEAR_DAYS', 2.0)
SIMILAR_W_FAR_DAYS = _float('SIMILAR_W_FAR_DAYS', 1.0)
SIMILAR_W_OLDER_DAYS = _float('SIMILAR_W_OLDER_DAYS', 0.5)
DAY_MIN_N = _int('DAY_MIN_N', 6)                 # 하루 패턴으로 보려면 오늘 이 횟수 이상
DAY_SHARE = _float('DAY_SHARE', 0.62)
DAY_MIN_HOURS = _float('DAY_MIN_HOURS', 4.0)     # 이 시간 이상 벌어져 있거나 오전·오후 둘 다
KST_OFFSET_HOURS = _int('KST_OFFSET_HOURS', 9)
# 메인 픽으로 고를 수 있는 방식 (다수결·다수결 반대는 비교 표에만 표시)
SWITCH_METHODS = tuple(os.environ.get('SWITCH_METHODS', 'adaptive,best_single,ml').split(','))

# AI 모델 (로지스틱 회귀, 회차마다 직전 기록으로 다시 학습)
ML_WINDOW = _int('ML_WINDOW', 300)          # 학습에 쓰는 최근 회차 수
ML_MIN_TRAIN = _int('ML_MIN_TRAIN', 50)     # 이보다 적으면 픽 보류
ML_EPOCHS = _int('ML_EPOCHS', 3)            # 학습 반복 횟수
ML_LR = _float('ML_LR', 0.05)               # 학습률
ML_L2 = _float('ML_L2', 0.02)               # 가중치를 0 쪽으로 당기는 세기 (과적합 방지)
ML_TOP_FEATURES = _int('ML_TOP_FEATURES', 5)  # 화면에 보여줄 영향 큰 입력 수

# Cursor AI 감독. 색을 따로 묻지 않는다. 메인 픽이 SUPERVISOR_STREAK 연패면
# 최근에 잘 맞는 분석기를 골라 다음 판 색을 바꾸고, AI 에게는 그 분석기 이름만 묻는다.
CURSOR_API_KEY = os.getenv('CURSOR_API_KEY', '').strip()
LLM_ENABLED = _int('LLM_ENABLED', 0)              # 0 = 감독 질문 끄기 (승률 표로 고르는 즉시 교체는 유지)
LLM_MODEL = os.getenv('LLM_MODEL', 'composer-2.5')
LLM_EVERY = _int('LLM_EVERY', 3)                  # 예전 주기 픽용. 지금은 쓰지 않는다
LLM_DAILY_MAX = _int('LLM_DAILY_MAX', 0)          # 0 = 질문 횟수 제한 없음
LLM_TIMEOUT = _float('LLM_TIMEOUT', 25)           # 이 시간 안에 답이 없으면 그 회차는 승률 표 결과를 유지
LLM_FLOW_LEN = _int('LLM_FLOW_LEN', 40)           # 질문에 넣는 최근 카드 수
SUPERVISOR_STREAK = _int('SUPERVISOR_STREAK', 2)  # 이 연패부터는 질문 없이 최근 성적 좋은 분석기로 바꾼다
SUPERVISOR_ASK = _int('SUPERVISOR_ASK', 3)        # 이 연패 이상이면 이번 연패에서 한 번 분석기를 묻는다
SUPERVISOR_WINDOW = _int('SUPERVISOR_WINDOW', 40) # 분석기 최근 성적 창
SUPERVISOR_MIN_N = _int('SUPERVISOR_MIN_N', 8)    # 이보다 적게 투표한 분석기는 후보에서 제외
SUPERVISOR_MIN_RATE = _float('SUPERVISOR_MIN_RATE', 0.55)
SUPERVISOR_TOP = _int('SUPERVISOR_TOP', 3)        # 한 번에 맡길 분석기 수
# 지휘: 자리마다 분석기 하나. 최근 50회 > 최근 100회. AI 는 승률이 낮거나 3연패, 또는 최근 30판의 연패 반복이면 자리를 다시 앉힌다.
ORCHESTRA_NEAR = _int('ORCHESTRA_NEAR', 50)
ORCHESTRA_MID = _int('ORCHESTRA_MID', 100)
ORCHESTRA_W_NEAR = _float('ORCHESTRA_W_NEAR', 4.0)
ORCHESTRA_W_MID = _float('ORCHESTRA_W_MID', 2.0)
ORCHESTRA_MIN_N = _int('ORCHESTRA_MIN_N', 6)
ORCHESTRA_MIN_RATE = _float('ORCHESTRA_MIN_RATE', 0.52)   # 이 승률 이상인 분석기만 자리에 앉음
ORCHESTRA_AI_FLOOR = _float('ORCHESTRA_AI_FLOOR', 0.45)   # AI 가 앉힌 분석기가 이보다 낮으면 최근 승률로 교체
ORCHESTRA_WATCH = _int('ORCHESTRA_WATCH', 40)             # 승률을 보는 최근 참여 회차
ORCHESTRA_ASK_RATE = _float('ORCHESTRA_ASK_RATE', 0.48)   # 이보다 낮으면 지휘에게 자리 재배치를 물음
ORCHESTRA_GAP = _int('ORCHESTRA_GAP', 25)                 # 재배치 질문 사이 최소 회차
ORCHESTRA_BURST_WATCH = _int('ORCHESTRA_BURST_WATCH', 30) # 연패가 반복되는지 보는 최근 참여 회차
ORCHESTRA_BURST_EPISODES = _int('ORCHESTRA_BURST_EPISODES', 2)  # 그 창에서 3연패가 이 횟수 이상이면 방법을 빨리 바꿈
ORCHESTRA_BURST_GAP = _int('ORCHESTRA_BURST_GAP', 5)      # 그때의 재배치 간격
# 연패(2패 이상) 다음 한 번 승이 이 횟수만큼 반복되면 자리를 다시 찾는다. 픽 색은 바꾸지 않는다.
CYCLE_NEED = _int('CYCLE_NEED', 3)
CYCLE_MIN_LOSSES = _int('CYCLE_MIN_LOSSES', 2)
ORCHESTRA_FILE = os.path.join(DATA_DIR, 'orchestra_roster.json')
LLM_USAGE_FILE = os.path.join(DATA_DIR, 'llm_usage.json')
# AI 연구: AI 가 가설(규칙)을 내고 서버가 AI 가 안 본 최근 기록으로 검증 → 통과한 규칙만 분석기로 채택
RESEARCH_ENABLED = _int('RESEARCH_ENABLED', 1)
RESEARCH_EVERY_MIN = _int('RESEARCH_EVERY_MIN', 360)         # 연구 세션 간격 (분). 30분마다 85판으로는 새 가설이 안 생겨 6시간으로
RESEARCH_DAILY_MAX = _int('RESEARCH_DAILY_MAX', 4)           # 하루 최대 연구 세션 수 (정기 4회. 연패 긴급 연구는 streak_gate 가 따로 셈)
RESEARCH_TIMEOUT = _float('RESEARCH_TIMEOUT', 180)           # 연구 답 대기 (초)
RESEARCH_MIN_CARDS = _int('RESEARCH_MIN_CARDS', 150)         # 이보다 기록이 적으면 연구 안 함
RESEARCH_DATA_MAX = _int('RESEARCH_DATA_MAX', 6000)          # 검증에 쓰는 최근 회차 수
RESEARCH_TEST_SHARE = _float('RESEARCH_TEST_SHARE', 0.34)    # 최근 이 비율은 AI 에게 안 보여주고 검증에만 사용
RESEARCH_MAX_RULES = _int('RESEARCH_MAX_RULES', 3)           # 세션당 최종 가설 수
RESEARCH_MAX_PROBES = _int('RESEARCH_MAX_PROBES', 8)         # 1단계에서 AI 가 세어 달라고 할 수 있는 조건 수 (학습 구간에서만 셈)
RESEARCH_MIN_TRAIN_N = _int('RESEARCH_MIN_TRAIN_N', 30)      # 학습 구간 최소 적용 횟수
RESEARCH_MIN_TEST_N = _int('RESEARCH_MIN_TEST_N', 20)        # 검증 합산 참고(프롬프트 문구용)
RESEARCH_MIN_TEST_N_HALF = _int('RESEARCH_MIN_TEST_N_HALF', 15)  # 검증 A·B 각각 최소 적용 횟수
RESEARCH_MIN_TRAIN_RATE = _float('RESEARCH_MIN_TRAIN_RATE', 0.55)
RESEARCH_MIN_TEST_RATE = _float('RESEARCH_MIN_TEST_RATE', 0.60)  # 검증 A·B 각각 최소 적중률
RESEARCH_MAX_P = _float('RESEARCH_MAX_P', 0.01)              # 검증 합산 p(가설 수 보정 후) 상한
RESEARCH_MAX_TEST_GAP = _float('RESEARCH_MAX_TEST_GAP', 0.15)  # 검증 A·B 적중률 차이 상한
RESEARCH_MAX_ACTIVE = _int('RESEARCH_MAX_ACTIVE', 8)         # 동시에 쓰는 규칙 수. 줄·퐁당·모양·밸런스를 한 종류로 몰지 않는다
RESEARCH_LIVE_CHECK_N = _int('RESEARCH_LIVE_CHECK_N', 30)    # 승격 후 이만큼 적용되면 실전 성적 점검
RESEARCH_LIVE_MIN_RATE = _float('RESEARCH_LIVE_MIN_RATE', 0.50)   # 실전 성적이 이 아래면 퇴출
RESEARCH_SHADOW_N = _int('RESEARCH_SHADOW_N', 60)            # 채택 후 투표 전 그림자 최소 판수
RESEARCH_SHADOW_MIN_RATE = _float('RESEARCH_SHADOW_MIN_RATE', 0.55)  # 그림자 승격 최소 적중률
RESEARCH_JOURNAL_SEND = _int('RESEARCH_JOURNAL_SEND', 5)     # 화면·다음 질문에 넣는 최근 세션 수
RESEARCH_FEATURE_CARDS = 200                                  # 규칙 특징 계산에 쓰는 직전 카드 수
RESEARCH_LOG_FILE = os.path.join(DATA_DIR, 'research_log.jsonl')
RESEARCH_RULES_FILE = os.path.join(DATA_DIR, 'research_rules.json')
RESEARCH_USAGE_FILE = os.path.join(DATA_DIR, 'research_usage.json')
LLM_LOG_FILE = os.path.join(DATA_DIR, 'llm_log.jsonl')       # 호출마다 질문·답·상태 기록
LLM_LOG_KEEP = _int('LLM_LOG_KEEP', 200)                     # 메모리에 들고 있을 최근 호출 수
LLM_LOG_SEND = _int('LLM_LOG_SEND', 20)                      # 화면에 보낼 최근 호출 수
LLM_SANDBOX_DIR = os.path.join(DATA_DIR, 'llm_sandbox')   # Cursor AI 작업 폴더 (비어 있음, 도구도 끔)

# 연패 복기 · AI 개입: 메인 픽(참여 회차)이 REVIEW_STREAK 연패하면 그 구간 모양을 저장하고 AI 가 원인 분석,
# 연패가 이어지는 동안 메인 픽을 '흐름 기억 픽'(같은 모양 다음에 실제로 나온 쪽)으로 바꾼다
REVIEW_STREAK = _int('REVIEW_STREAK', 4)
# 3연패부터는 최근 창에서 제일 잘 맞춘 분석기 색으로 마지막에 덮는다 (종합만 끼우면 더 짐).
STREAK_HOT_AT = _int('STREAK_HOT_AT', 99)
STREAK_HOT_WINDOW = _int('STREAK_HOT_WINDOW', 40)
STREAK_HOT_MIN_N = _int('STREAK_HOT_MIN_N', 12)
# 4연패면 30분·하루 한도와 상관없이 연구를 한 번 연다. 연구 중에만 쉼. 끝나면(또는 막히면) 바로 다시 친다.
# 같은 연패에서는 연구를 다시 열지 않는다. 한 번 이기고 연패가 리셋된 뒤에야 다시 연다.
STREAK_RESEARCH_AT = _int('STREAK_RESEARCH_AT', 99)   # 4연패 긴급 연구는 하루 97회(12/9)나 열려 비용·쉼만 늘려 끔. 다시 켜려면 4
STREAK_RESEARCH_PICTURES = _int('STREAK_RESEARCH_PICTURES', 50)  # 예전 길이 요약용(호환)
STREAK_RESEARCH_GRAPH = _int('STREAK_RESEARCH_GRAPH', 30)  # 연패 연구가 먼저 보는 색·정/꺽 칸 수
STREAK_RESEARCH_MAX_SEC = _float('STREAK_RESEARCH_MAX_SEC', 600)  # 이 시간 넘으면 연구 중 멈춘 것으로 보고 참여 재개
STREAK_SNAP_LOOK = _int('STREAK_SNAP_LOOK', 40)  # 연패 연구 '지금' 줄·퐁당 숫자를 셀 끝난 칸 수

REVIEW_ANALYZE_STREAK = _int('REVIEW_ANALYZE_STREAK', 5)     # 이 길이 이상이면 근처 모양을 AI가 보고 규칙을 다시 넣는다
REVIEW_INTERVENE = _int('REVIEW_INTERVENE', 1)               # 0 = 개입 안 함 (비교 기록만)
REVIEW_MEMORY_MIN_N = _int('REVIEW_MEMORY_MIN_N', 15)        # 같은 모양 과거 횟수가 이보다 적으면 흐름대로 (줄이면 유지, 퐁당이면 꺾임)
REVIEW_LESSON_WEIGHT = _float('REVIEW_LESSON_WEIGHT', 2)     # 연패 구간에서 저장한 모양은 과거 기록보다 이만큼 무겁게
REVIEW_AI = _int('REVIEW_AI', 1)                             # 0 = AI 원인 분석 끄기
REVIEW_TIMEOUT = _float('REVIEW_TIMEOUT', 180)
REVIEW_DAILY_MAX = _int('REVIEW_DAILY_MAX', 20)
REVIEW_SEND = _int('REVIEW_SEND', 8)                         # 화면에 보낼 최근 연패 구간 수
REVIEW_FILE = os.path.join(DATA_DIR, 'loss_reviews.json')
# 승률 건강검진 + 작업 일지: 큰 창(WINRATE_BIG판) 상한선이 WINRATE_BAD 미만이면 '진짜 저하'로 보고 원인 진단을 일지에 남긴다
WINRATE_BIG = _int('WINRATE_BIG', 300)
WINRATE_BAD = _float('WINRATE_BAD', 0.485)
WINRATE_LOG_MAX = _int('WINRATE_LOG_MAX', 100)
WINRATE_LOG = os.path.join(DATA_DIR, 'winrate_log.json')

# 분석기 교집합 (두 분석기가 같은 색을 낼 때)
AGREE_MIN_SAMPLES = _int('AGREE_MIN_SAMPLES', 8)  # 화면에 보여줄 최소 일치 횟수
AGREE_TOP = _int('AGREE_TOP', 12)                 # 화면에 보여주는 조합 수

# 퐁당 다음 줄 분석
POST_PONG_WINDOW = _int('POST_PONG_WINDOW', 100)   # 화면 분석에 쓰는 최근 회차 수
POST_PONG_RECENT = _int('POST_PONG_RECENT', 12)    # 화면에 보여주는 최근 퐁당 뒤 줄 수
