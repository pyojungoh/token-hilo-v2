"""[사용자 규칙] 메뉴 > 규칙: 픽을 쉬게 하거나 바꾸는 규칙을 켜고 끈다 (1차: 켜기/끄기만).
기본값 = 지금까지의 동작 그대로. 서버 파일에 저장해서 폰·PC·배팅 컴퓨터가 같은 규칙을 쓴다.
바꾸면 다음 계산(다음 픽)부터 바로 적용된다."""
import json
import os
import threading

from config import DATA_DIR

FILE = os.path.join(DATA_DIR, 'rules.json')

# 키: (기본값, 섹션, 이름, 설명)
SPEC = {
    'n_skip21': (True, 'normal', '2:1이면 쉼', '픽이 3개만 나오고 2:1로 갈리면 쉼'),
    'n_all_same': (True, 'normal', '5개 전부 같으면 쉼', '조합 5개가 전부 같은 색이면 쉼'),
    'n_cold': (True, 'normal', '연패 조합 빼기', '자기 픽 기준 연패 중인 조합은 종합에서 뺌 (몇 연패부터는 아래 숫자 · 이기면 다시 넣음)'),
    'n_dead': (True, 'normal', '사망 조합 빼기', '고른 뒤 자기 최고 연패를 넘긴 조합은 종합에서 뺌'),
    'n_regime': (True, 'normal', '2장 줄 구간 꼴찌≤39 빼기', '2장 줄이 반복되는 구간엔 꼴찌≤39가 든 조합을 뺌'),
    'r_bet21': (True, 'recv', '2:1에도 걸기', '끄면 픽 3개가 2:1로 갈릴 때 리시버도 쉼'),
    'r_bet_all_same': (True, 'recv', '5개 전부 같아도 걸기', '끄면 5개가 전부 같은 색일 때 리시버도 쉼'),
    'r_pong_rest': (True, 'recv', '긴 퐁당(4장 번갈아) 쉼', '리시버 ON 중 직전 4장이 번갈아 나오면 쉼'),
    'r_off_reset': (True, 'recv', '리시버 끄면 사망·연패 초기화', '리시버를 끈 다음 판부터 조합 사망·연패를 0에서 다시 셈'),
    'r_flip': (False, 'recv', '조합% 자동 전환', '조합 %가 아래 숫자 이하로 내려가면 리시버 ON, 위 숫자 이상으로 오르면 OFF (그 사이는 그대로) · 켜면 기존 자동 리시버는 꺼짐'),
    'r_arrow': (True, 'recv', '조합 화살표 전환 (정상 분석기)', '정상 분석기일 때: 조합 %가 100판 평균보다 아래 % 넘게 떨어지면(↘) 리시버 ON, 넘게 오르면(↗) OFF, 그 사이는 그대로. 켜면 모양 전환·조합 % 전환 대신 이걸 씀'),
    'r_lose_recv': (True, 'recv', '연패·퐁당 분석기는 리시버 고정', '연패·퐁당 분석기일 때는 조합 %로 바꾸지 않고 리시버를 계속 씀'),
    'r_shape': (True, 'recv', '모양 따라 전환 (정상 분석기)', '정상 분석기일 때: 같은 색이 아래 장수 이상 이어지면 정상, 아니면(퐁당·줄 끊김) 리시버. 켜면 정상 분석기에선 조합 % 전환 대신 이걸 씀'),
    'r_flip_line': (False, 'recv', '조합전환: 긴 줄 많으면 정상', '직전 30장에 긴 줄(5장+)이 많으면 조합 %와 상관없이 리시버 OFF · 퐁당 나오거나 최근 15장에 긴 줄 없으면 바로 해제 (3·4장은 짧은 줄)'),
    'r_pyo': (False, 'recv', '표마왕 규칙 (화살표 ON 일 때)', '[2027-01-01] 화살표는 바탕, 표마왕 규칙이 주: ① 방향 — 최근 15·25블록 정·역방향 성적 + 최근 5블록 + 조합 % + 지금 방향이 지는 중이면 전환 · 조합 % 가 3블록에 15%p 튀면 바로 전환 ② 퐁당 3회 이상 진행 중 쉼(긴 퐁당 구간이거나 연패 중) ③ 조커 뒤 같은 색/다른 색. 화살표가 켜져 있고 정상 분석기일 때만 돈다. 손으로 역방향 버튼을 누르면 그 방향이 먼저고, 규칙은 아래 블록 수만큼 건드리지 않은 뒤 거기서부터 다시 읽는다. 끄면 화살표만으로 예전과 똑같이.'),
    'pyo_pong_run': (True, 'recv', '표마왕 규칙: 연패 중에도 퐁당 쉼', '[2027-01-02] 켜면(기본) 2연패 이상에서 퐁당이 3회 넘게 이어지는 동안 쉼 · 끄면 연패 중(1번 이상 틀린 상태)에는 퐁당 때문에 쉬지 않고 그대로 검 (긴 퐁당 구간 쉼은 새로 시작하는 판에서만). 표마왕 규칙이 켜져 있을 때만 쓰임'),
    'pyo_turn_rest': (False, 'recv', '표마왕 규칙: 꺾임 대기 (방향 잡힐 때까지 쉼)', '[2027-01-02] 한 방향으로 쭉 가다(최근 건 10번이 같은 방향) 2번 연달아 실패하면 쉬고, 조합 OX 에서 패가 많다가 승이 올라오며 조합 % 와 그래프가 같이 오르는 반등(역방향은 반대 모양)이 지금 방향으로 보이면 다시 들어감 · 조합이 48~53% 면 더 기다림 · 부스트 단계는 그대로 이어감. 표마왕 규칙이 켜져 있을 때만 쓰임 (연습기 표마왕규칙2 로 먼저 지켜보는 중)'),
    'pyo_jk_skip': (False, 'recv', '표마왕 규칙: 조커 뒤 한 블록 건너뜀', '[2027-01-02] 조커가 나온 바로 다음 블록은 걸지 않음(조커 뒤 같은 색/다른 색 신호도 내지 않음) · 부스트 단계는 그대로 이어감. 표마왕 규칙이 켜져 있을 때만 쓰임'),
    'pyo_turn_swap': (True, 'recv', '표마왕 규칙: 꺾임 대기가 길면 분석기 자동 교체', '[2027-01-02] 꺾임 대기 중 아래 블록 수째에도 방향이 안 잡히면 정상 분석기를 다시 골라 새 분석기의 과거 그래프·OX 로 방향을 다시 읽음 · 대기 중에만 작동(채굴 중에는 분석기를 안 건드림) · 교체 뒤 같은 블록 수 동안은 다시 안 바꿈. 꺾임 대기가 켜져 있을 때만 쓰임'),
    'r_arrow_hold': (False, 'recv', '화살표 전환 미루기 (낸 신호가 연승 중)', '화살표가 방향을 바꾸라고 해도, 실제로 낸 신호가 아래 횟수만큼 연달아 맞은 상태면 미루고 한 번 지면 그때 바꿈 (쉬는 사이 가상 성적만으로 방향이 바뀌는 것 방지)'),
    'r_flip_shake': (False, 'recv', '조합전환 흔들림 쉼', '최근 아래 판 수 안에 리시버 전환이 아래 횟수 이상이 되면, 그때부터 아래 판 수만큼만 쉬고 다시 걸기'),
    'r_flip_auto': (False, 'recv', '조합 % 기준 자동 조정', '10분마다 최근 1000판으로 다시 계산해서 5연패가 확실히 줄 때만 켜는 %·끄는 %를 바꿈 (바꾸면 아래 시간 동안 유지)'),
    'r_flip_swap': (True, 'recv', '사망 많으면 자동 교체', '사망 조합이 아래 숫자 이상이면 추천대로 교체를 자동으로 (조합전환과 상관없이 · 10분에 한 번까지)'),
    'c_warmup': (True, 'common', '연패 교체 직후 쉼', '연패 분석기로 바꾼 직후 아래 판 수만큼 쉼 (픽이 나오든 말든 1판 = 1번)'),
    'c_martin_rest': (True, 'common', '마틴 중 연패면 잠깐 쉼', '마틴이 아래 연패까지 가면 쉬면서 픽이 맞는지만 보다가, 가상으로 아래 횟수만큼 맞으면(또는 최대 판 수가 지나면) 같은 마틴을 이어서 걸기 · 마틴 끝나면 다시 준비'),
    'martin_rest_jk': (False, 'common', '부스트 대기: 조커 실패도 연속 실패에 넣기', '[2027-01-02] 끄면(기본) 조커로 진 판은 "몇 연속 실패 뒤 대기" 셈에서 뺌 · 켜면 조커 실패도 넣어서 부스트가 그만큼 올라갔으면 바로 대기 (예: 실패·조커·실패·실패 = 4번으로 셈)'),
    'c_warmup_norm': (True, 'common', '정상 교체 직후 쉼', '정상 분석기로 바뀐 직후(자동 교체 포함) 아래 판 수만큼 쉬고 흐름을 본 뒤 걸기'),
    'c_pong_only': (True, 'common', '퐁당 분석기는 퐁당일 때만', '퐁당 분석기일 때 직전 3장이 번갈아 나온 판만 픽'),
    'c_timed_swap': (False, 'common', 'N분마다 분석기 자동 교체', '마지막 교체에서 아래 분이 지나면 흐름 보고 추천대로 전체 분석기 교체 (손으로 바꾸면 그때부터 다시 셈)'),
    'c_swap_martin_wait': (True, 'common', '마틴 중엔 자동 교체 미룸', '자동 교체(30분 · 사망) 때가 돼도 마틴이 진행 중이면 미루고, 마틴이 끝나면 바로 교체'),
    'c_timed_keep': (True, 'common', '잘 되면 자동 교체 미룸', '시간이 돼도 지금 분석기가 최근 30번 최장 연패가 아래 숫자 이하이고 사망이 없으면 교체를 미룸 (평균 수명의 1.5배를 넘으면 교체)'),
    'c_one_flow': (True, 'common', '분석기 한 흐름으로 고르기', '화살표 전환을 쓸 때 정상 분석기는 서로 같은 색을 많이 내는(한 흐름으로 움직이는) 것끼리 고름 (자동 교체 포함). 연패 기준(최고 연패·최근 연패)은 그대로 먼저 봄'),
    'c_line_ride': (True, 'normal', '분석기 각각 줄 타기', '정상 분석기 5개 각각: 지금 줄을 꺾으려다(반대 색) 졌고 줄이 아래 장수 이상이면 그 분석기는 줄 끝날 때까지 줄 색으로 (리시버는 원래 픽 그대로)'),
    'c_short_zone': (True, 'common', '짧은 줄 구간: 1등 채굴기만', '[2026-12-28] 최근 아래 블록 안에 아래 장수 이상 줄이 하나도 없으면(짧은 줄만 붙어 나오는 엇갈림 구간) 종합 대신 그 구간 최근 20번 성적 1등 채굴기 픽만 따라감 (모드 0=쉼 · 1=1등 채굴기 · 2=역방향만)'),
    'c_line_guard': (True, 'common', '줄 역배팅 쉼', '같은 색 줄이 이어지는데 픽이 반대 색(줄 끊는 쪽)이면 줄이 끝날 때까지 쉼 (정상·리시버 모두)'),
    'c_long_line': (True, 'common', '장줄 쉼', '같은 색이 길게 이어지면 줄을 타든 꺾든 안 걸고, 줄이 끝난 뒤 몇 장(교차 구간)까지 더 쉼 · 쉬는 동안은 마틴 쉼의 가상 승도 안 셈'),
    'c_time_rest_am': (True, 'common', '시간 쉼 · 아침 08:00~09:00', '지난 실제 채굴에서 가장 나빴던 한 시간 · 끝나면 이어서'),
    'c_time_rest_noon': (True, 'common', '시간 쉼 · 낮 12:00~12:30', '지난 실제 채굴에서 나빴던 30분 · 끝나면 이어서'),
    'c_time_rest_eve': (True, 'common', '시간 쉼 · 저녁 18:00~19:00', '[2026-12-28] 12일 기록에서 가장 나빴던 시간(−265.9C · 다운 2번) · 끝나면 이어서'),
    'c_time_rest_night': (True, 'common', '시간 쉼 · 밤 23:30~00:00', '지난 실제 채굴에서 나빴던 30분 · 끝나면 이어서'),
    'c_time_rest_after_martin': (True, 'common', '시간 쉼은 부스트 끝난 뒤', '쉬는 시간이 돼도 부스트(마틴) 중이면 그 부스트가 끝날 때까지 채굴하고 그다음에 쉼'),
    'c_whip_rest': (False, 'common', '엇박자 쉼', '최근 몇 블록 안에 정방향↔역방향이 여러 번 바뀌면(엇박자) 쉼 · 바뀐 횟수가 줄면 부스트 단계 그대로 다시'),
    'c_prerun': (False, 'common', '예비 채굴기 기록', '8블록마다 새 채굴기 묶음을 미리 골라 기록만 함(실제 신호엔 안 씀) · 켜면 서버가 바빠져 신호가 늦을 수 있음'),
    'c_whip_cold': (True, 'common', '엇박자 강화 쉼', '최근 몇 번 가상 신호(화살표가 고른 쪽) 중 성공이 정한 수 이하면 쉼 · 성공이 늘면 부스트 단계 그대로 다시'),
    'c_pong_zone': (False, 'common', '긴 교차 쉼', '1~2장짜리 짧은 줄만 이어지면(주의 표시는 항상) 켜 두면 정한 블록 수만큼 쉼 · 지난 흐름에선 쉬면 수익이 줄어서 기본은 꺼 둠'),
}
# 2차: 숫자 규칙. 키: (기본값, 최소, 최대, 섹션, 이름, 설명, 단위, 붙는 켜기/끄기 규칙)
NUM_SPEC = {
    'n_cold_n': (2, 1, 6, 'normal', '몇 연패면 빼기', '자기 픽 기준 이만큼 연패 중인 조합을 종합에서 뺌', '연패', 'n_cold'),
    'r_pong_k': (4, 3, 8, 'recv', '긴 퐁당 기준', '직전 이만큼이 번갈아 나오면 쉼 (3장 = 분석기의 퐁당 진행 중)', '장', 'r_pong_rest'),
    'c_warmup_n': (10, 1, 30, 'common', '연패 교체 직후 쉬는 판 수', '연패 분석기로 바꾼 직후 이만큼 쉼 (픽이 나오든 말든 1판 = 1번)', '판', 'c_warmup'),
    'martin_rest_k': (3, 2, 7, 'common', '마틴 쉼: 몇 연패에서', '마틴이 이만큼 연패하면 쉼', '연패', 'c_martin_rest'),
    'martin_rest_n': (10, 3, 40, 'common', '마틴 쉼: 최대 몇 판', '가상으로 못 맞혀도 이만큼 판이 지나면 같은 마틴을 이어서 걸기 (약 20초에 1판)', '판', 'c_martin_rest'),
    'martin_rest_win': (2, 0, 5, 'common', '마틴 쉼: 가상 몇 승이면 복귀', '쉬는 동안 픽이 이만큼 맞으면 바로 이어서 걸기 (0 = 최대 판 수까지 무조건 쉼)', '승', 'c_martin_rest'),
    'c_warmup_norm_n': (15, 3, 40, 'common', '정상 교체 직후 쉬는 판 수', '정상 분석기로 바뀐 뒤 이만큼 지날 때까지 쉼 (약 20초에 1판)', '판', 'c_warmup_norm'),
    'c_pong_k': (3, 3, 6, 'common', '퐁당 분석기 퐁당 기준', '직전 이만큼이 번갈아 나온 판만 픽 (고르기는 다음 교체부터)', '장', 'c_pong_only'),
    'timed_swap_min': (30, 10, 180, 'common', '자동 교체 간격', '마지막 교체에서 이만큼 지나면 자동 교체', '분', 'c_timed_swap'),
    'timed_keep_max': (3, 1, 6, 'common', '미루는 기준 연패', '최근 30번 최장 연패가 이만큼 이하면 잘 되는 중', '연패', 'c_timed_keep'),
    'line_ride_k': (3, 2, 8, 'normal', '줄 타기: 몇 장부터', '꺾기가 실패해서 줄이 이만큼 이상이면 줄 타기', '장', 'c_line_ride'),
    'short_zone_n': (30, 15, 60, 'common', '짧은 줄 구간: 최근 몇 블록', '이 블록 수 안의 최장 줄을 봄', '블록', 'c_short_zone'),
    'short_zone_k': (5, 4, 8, 'common', '짧은 줄 구간: 몇 장 미만이면', '최장 줄이 이 장수 미만이면 짧은 줄 구간', '장', 'c_short_zone'),
    'short_zone_mode': (1, 0, 4, 'common', '짧은 줄 구간: 모드', '0 쉼 · 1 그 구간 1등 채굴기만 · 2 역방향만 · 3 자동(최근 성적 좋은 쪽) · 4 1등 채굴기, 없으면 역방향', '', 'c_short_zone'),
    'short_zone_auto_n': (20, 5, 100, 'common', '짧은 줄 구간 자동: 최근 몇 구간 블록 성적', '[2026-12-29] 역방향·1등 가상 성적을 비교할 구간 블록 수', '블록', 'c_short_zone'),
    'short_zone_auto_m': (2, 0, 10, 'common', '짧은 줄 구간 자동: 역방향이 몇 개 앞서면', '[2026-12-29] 역방향이 1등보다 이만큼 더 맞춰야 역방향 · 아니면 1등(안전)', '개', 'c_short_zone'),
    'short_zone_lose': (2, 0, 5, 'common', '짧은 줄 구간: 1등이 몇 연패 중이면 안 따라감', '[2026-12-28 사용자] 1등 채굴기가 최근 이 횟수 연속 실패 중이면 따라가지 않고 쉼 (0=끔) · 재현 사흘 +351→+391C, 7연속+ 7→3', '연패', 'c_short_zone'),
    'line_guard_k': (4, 2, 10, 'common', '줄 역배팅: 몇 장 줄부터', '같은 색이 이만큼 이상 이어지면 줄로 봄', '장', 'c_line_guard'),
    'long_line_k': (6, 3, 15, 'common', '장줄 쉼: 몇 장 줄부터', '같은 색이 이만큼 이상 이어지면 장줄로 봄', '장', 'c_long_line'),
    'long_line_after': (2, 0, 6, 'common', '장줄 쉼: 끝난 뒤 몇 장 더', '장줄이 끝난 뒤 이만큼 더 쉼 (교차 구간)', '장', 'c_long_line'),
    'whip_n': (20, 10, 40, 'common', '엇박자 쉼: 최근 몇 블록', '이 블록 수 안에서 방향 바뀐 횟수를 셈', '블록', 'c_whip_rest'),
    'whip_k': (2, 2, 4, 'common', '엇박자 쉼: 몇 번 바뀌면', '방향이 이만큼 이상 바뀌면 쉼', '번', 'c_whip_rest'),
    'whip_cold_n': (20, 10, 40, 'common', '엇박자 강화: 최근 몇 번', '최근 이만큼의 가상 신호를 봄', '번', 'c_whip_cold'),
    'whip_cold_k': (7, 2, 20, 'common', '엇박자 강화: 몇 번 이하 성공이면', '성공이 이 수 이하면 쉼', '번', 'c_whip_cold'),
    'pong_zone_n': (12, 8, 24, 'common', '긴 교차: 짧은 줄 몇 장이면', '1~2장짜리 줄만 이만큼 이어지면 긴 교차로 봄 (주의 6장 + 확인 1분쯤)', '장', 'c_pong_zone'),
    'pong_zone_rest': (15, 3, 30, 'common', '긴 교차: 몇 블록 쉬기', '긴 교차로 확인되면 이만큼 쉼 (15블록 ≈ 5분)', '블록', 'c_pong_zone'),
    'flip_on': (45, 30, 60, 'recv', '리시버 켜는 조합 %', '조합 %가 이만큼 이하로 내려가면 리시버 ON', '%', 'r_flip'),
    'flip_off': (52, 40, 70, 'recv', '리시버 끄는 조합 %', '조합 %가 이만큼 이상으로 오르면 리시버 OFF', '%', 'r_flip'),
    'arrow_pct': (5, 1, 50, 'recv', '화살표 기준 %', '조합 %가 100판 평균보다 이만큼 넘게 떨어지거나 오르면 전환', '%', 'r_arrow'),
    'pyo_turn_swap_n': (40, 10, 200, 'recv', '표마왕 규칙: 꺾임 대기 몇 블록째에 분석기 교체', '꺾임 대기가 이 블록 수째에도 방향이 안 잡히면 분석기를 자동 교체 (40블록 = 14분쯤)', '블록', 'pyo_turn_swap'),
    'pyo_man_hold': (3, 1, 40, 'recv', '표마왕 규칙: 손으로 바꾼 뒤 몇 번 걸 때까지 그대로', '손으로 방향을 바꾸면 그 방향으로 실제로 이 횟수만큼 걸 때까지는 규칙·화살표가 방향을 안 건드림 (쉬는 블록은 안 셈 · 40블록이 지나면 풀림 · 그 뒤엔 바꾼 자리부터의 결과로 다시 읽음)', '번', 'r_pyo'),
    'arrow_hold_n': (3, 1, 6, 'recv', '전환 미루기: 몇 연승이면', '실제로 낸 신호가 이만큼 연달아 맞은 상태면 화살표 전환을 미룸', '연승', 'r_arrow_hold'),
    'shape_k': (2, 2, 4, 'recv', '모양 전환: 몇 장 줄부터 정상', '같은 색이 이만큼 이어지면 정상', '장', 'r_shape'),
    'line_n': (30, 15, 60, 'recv', '긴 줄: 최근 몇 장', '이만큼의 카드에서 긴 줄 비율을 봄', '장', 'r_flip_line'),
    'line_len': (5, 4, 8, 'recv', '긴 줄: 몇 장부터', '이만큼 이상 이어진 줄만 긴 줄 (3·4장 = 짧은 줄)', '장', 'r_flip_line'),
    'line_pct': (30, 15, 70, 'recv', '긴 줄: 비율', '긴 줄에 속한 카드가 이만큼 이상이면 긴 줄 모드', '%', 'r_flip_line'),
    'line_recent': (15, 8, 30, 'recv', '긴 줄: 해제 확인 장수', '최근 이만큼 안에 긴 줄이 없으면 해제', '장', 'r_flip_line'),
    'shake_n': (30, 10, 60, 'recv', '흔들림: 최근 몇 판', '이만큼 안의 전환 횟수를 셈', '판', 'r_flip_shake'),
    'shake_k': (3, 2, 6, 'recv', '흔들림: 전환 몇 번', '전환이 이만큼 이상이면 쉼', '번', 'r_flip_shake'),
    'shake_rest': (3, 1, 30, 'recv', '흔들림: 몇 판 쉬기', '흔들림이 걸리면 이만큼만 쉬고 다시 걸기', '판', 'r_flip_shake'),
    'flip_auto_hold': (60, 30, 240, 'recv', '자동 조정 후 유지 시간', '조합 %를 바꾸면 이만큼은 그대로 둠', '분', 'r_flip_auto'),
    'flip_swap_n': (3, 1, 5, 'recv', '자동 교체할 사망 수', '사망 조합이 이만큼 이상이면 자동 교체', '개', 'r_flip_swap'),
    'chop_n': (15, 10, 50, 'common', '쉬는 구간: 최근 몇 번', '최근 이만큼의 픽 안에서', '번', None),
    'chop_k': (4, 3, 8, 'common', '쉬는 구간: 둘 다 몇 연패', '정상·리시버가 둘 다 이만큼 이상 연패면 쉬는 구간 (텔레그램·구간쉼)', '연패', None),
}
_lock = threading.Lock()
_st = {}


def _load():
    try:
        with open(FILE, encoding='utf-8') as f:
            d = json.load(f)
        if isinstance(d, dict):
            for k, v in d.items():
                if k in SPEC and isinstance(v, bool):
                    _st[k] = v
                elif k in NUM_SPEC and isinstance(v, int) and not isinstance(v, bool):
                    _st[k] = max(NUM_SPEC[k][1], min(NUM_SPEC[k][2], v))
    except (OSError, ValueError):
        pass


_load()


def _save():
    try:
        os.makedirs(os.path.dirname(FILE), exist_ok=True)
        tmp = FILE + '.tmp'
        with open(tmp, 'w', encoding='utf-8') as f:
            json.dump(_st, f)
        os.replace(tmp, FILE)
    except OSError as e:
        print(f'[rules] 저장 실패: {e}')


def get():
    """지금 규칙 {키: True/False} (안 바꾼 것은 기본값)."""
    with _lock:
        return {k: _st.get(k, spec[0]) for k, spec in SPEC.items()}


def on(key):
    return get().get(key, True)


def num(key):
    """숫자 규칙 지금 값 (안 바꿨으면 기본값)."""
    with _lock:
        return int(_st.get(key, NUM_SPEC[key][0]))


def set_rules(patch):
    """{키: True/False} 중 아는 키만 반영. 바뀐 것 목록을 돌려준다 [(키, 새 값)]."""
    changed = []
    with _lock:
        for k, v in (patch or {}).items():
            if k in SPEC and isinstance(v, bool):
                old = _st.get(k, SPEC[k][0])
                if old != v:
                    changed.append((k, v))
                _st[k] = v
            elif k in NUM_SPEC and not isinstance(v, bool):
                try:
                    n = int(v)
                except (TypeError, ValueError):
                    continue
                n = max(NUM_SPEC[k][1], min(NUM_SPEC[k][2], n))
                old = _st.get(k, NUM_SPEC[k][0])
                if old != n:
                    changed.append((k, n))
                _st[k] = n
        _save()
    return changed


def reset(section=None):
    """기본값으로 (section 이 있으면 그 섹션만)."""
    changed = []
    with _lock:
        for k, spec in SPEC.items():
            if section and spec[1] != section:
                continue
            if _st.get(k, spec[0]) != spec[0]:
                changed.append((k, spec[0]))
            _st.pop(k, None)
        for k, spec in NUM_SPEC.items():
            if section and spec[3] != section:
                continue
            if _st.get(k, spec[0]) != spec[0]:
                changed.append((k, spec[0]))
            _st.pop(k, None)
        _save()
    return changed


def public():
    """화면용: 섹션·이름·설명·지금 값·기본값."""
    cur = get()
    out = [{'key': k, 'section': s[1], 'name': s[2], 'desc': s[3], 'on': cur[k], 'default': s[0]}
           for k, s in SPEC.items()]
    for k, s in NUM_SPEC.items():
        out.append({'key': k, 'type': 'num', 'section': s[3], 'name': s[4], 'desc': s[5], 'unit': s[6],
                    'value': num(k), 'default': s[0], 'min': s[1], 'max': s[2], 'parent': s[7]})
    return out


def label(key):
    """배팅 로그용 이름."""
    if key in SPEC:
        return SPEC[key][2]
    return NUM_SPEC[key][4] if key in NUM_SPEC else key
