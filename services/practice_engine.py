"""[사용자 요청 2026-12-28] 연습 데스크 3단계 — 설정 묶음(프로필)마다 "그 설정이었다면 이번 블록에 무엇을 걸었나"를
서버 블록 기록(pattern_log 의 snap: normal·recv·combo·daily1~5·actual)으로 실시간 계산한다.
스킬 재현 계산기(replay_lab)와 같은 규칙을 쓴다 — 화살표·부스트 대기·줄 역배팅·장줄·엇박자 쉼·강화 쉼·시간 쉼·짧은 줄 구간·성적 전환·1등 채굴기.
한 데스크 = 한 프로필. 블록마다 최근 WINDOW 개 기록으로 다시 돌려 마지막 블록의 픽만 쓴다(상태가 있는 규칙도 그 창 안에서 재현)."""
import datetime as _D

_KST = _D.timezone(_D.timedelta(hours=9))
WINDOW = 400

# 프로필 미리 짜 둔 것 (이름 → 설명 · cfg 조각). 'server' 는 프로필 없이 서버 신호 그대로.
PRESETS = {
    'server': {'label': '지금 설정 그대로', 'desc': '서버가 실제로 낸 신호를 그대로 따라감 (실제 봇과 같음)', 'cfg': None},
    'arrow12': {'label': '화살표 12', 'desc': '화살표 기준 8 → 12 (덜 자주 뒤집힘)', 'cfg': {'arrow': 0.12}},
    'arrow6': {'label': '화살표 6', 'desc': '화살표 기준 8 → 6 (더 자주 뒤집힘)', 'cfg': {'arrow': 0.06}},
    # [2027-01-01 19:41 사용자(표마왕) "이제 데스크를 만들고, 지켜봐 보자"] 손으로 방향을 바꿀 때 보는 것들을 규칙으로 옮긴 데스크(services/pyo_rule.py).
    #   바탕은 서버의 지금 설정(화살표·쉼) 그대로 — 화살표는 기준선, 규칙이 맞으면 규칙 쪽으로. 금액표는 봇 실제 표(8단계 89.5C).
    #   auto_base 는 같은 금액표·같은 자동 계산에서 규칙만 뺀 짝 — 둘을 나란히 봐야 규칙의 몫이 보인다(rb-1 은 손으로 바꾼 것까지 따라가는 실제 신호).
    'pyo1': {'label': '표마왕 규칙 (파동 읽기) · 부스트 대기는 실전 설정대로 · 쉼 셋·1등 따라가기 뺌', 'plan': 'bot',
             'desc': '[2027-01-01 사용자] 화살표는 바탕, 그 위에 ① 최근 15블록(비슷하면 25블록) 정·역방향 성적 + 최근 5블록 위주 + 조합 % + 지금 방향이 지는 중이면 전환 '
                     '② 조합 % 가 3블록 사이 15%p 튀면 바로 그 방향 · 연패 중 지금 방향이 3블록 연달아 틀리고(쏠리기 시작) 조합 % 가 반대쪽이면 전환 ③ 바꾼 뒤 3블록 유지, 그 뒤로는 바꾼 자리부터의 결과만 봄 ④ 채굴기 교체 직후엔 조합 % 만으로(45% 이하 역·55% 이상 정) '
                     '⑤ 파동 나이 20~60블록이면 문턱 낮춤, 60블록 넘는 큰 흐름은 그쪽으로 탐 ⑥ 긴 퐁당 구간이거나 연패 중이면 퐁당 3회 이상 진행 중엔 쉼 '
                     '⑦ 조커 뒤: 최근 조커 5번 중 4번+ 전 회차와 같은 색이었으면 같은 색, 1번 이하면 다른 색. '
                     '규칙이 방향을 잡은 블록은 짧은 줄 구간 신호(1등 채굴기)로 바꾸지 않음. 숫자는 출발값 — 지켜보며 맞춰 감. '
                     '[20:22 사용자 "내 규칙대로 한다면 4연패 쉼도 필요가 없긴 한데"] 부스트 대기(4연패 뒤 쉼)는 끔 — 닷새 재현: 규칙+쉼 7연패 31번·깊이 −285C / 규칙+쉼 끔 18번·−201C (규칙 없이 쉼만 끄면 31번).'
                     ' [20:26 사용자 "다른 옵션들도 그닥 필요없지 않은지 해볼래?" → "응 푸시해"] 규칙을 바탕에 두고 하나씩 꺼 본 결과 꺼도 결과가 같은 셋도 뺌: '
                     '교체 직후 10판 쉼 · 화살표 전환 미루기 · 5개 같으면 쉼 (닷새 재현 9,079건 7연패 17번 · 8연패 10번 · +521C · 깊이 −208C). '
                     '남김: 화살표 15%(바탕) · 짧은 줄 구간 처리 · 장줄 쉼 · 구간대기 · 시간 쉼 · 규칙의 퐁당 쉼·조커 신호 (빼면 7연패 20~28번으로 늚).'
                     ' [20:55 사용자 "지금 보니까 오히려 방해돼" · "당연히 표마왕규칙에서도 없어야겠지"] 짧은 줄 구간 처리(1등 채굴기 따라가기)도 뺌 — 구간 안에서도 규칙·화살표 방향 그대로. '
                     '(닷새 재현에서는 빼면 7연패 17 → 28번이었음 — 손으로 볼 때 방해가 된다는 판단으로 빼고 지켜봄. 실전 설정도 같은 때 끔.)',
             # [2027-01-02 02:12 사용자 "4연패 후 쉼은 있어야겠네"] 실전에 부스트 대기를 다시 켬 → 이 연습기도 실전과 같게 서버 설정을 따라간다('K': 0 고정을 뺌)
             'cfg': {'pyo': {}, 'warm': 0, 'fwa': 0, 'asr': 0, 'srw': 0}, 'ox_rest': True},
    # [2027-01-02 10:45 사용자 "응"(규칙 1~4 를 연습기로)] 표마왕 규칙 + 꺾임 대기. rb-17(pyo1)과 나머지는 똑같고 꺾임 대기만 다르다 — 둘을 나란히 보면 꺾임 대기의 몫이 보인다.
    'pyo2': {'label': '표마왕 규칙 + 꺾임 대기 (방향 잡힐 때까지 쉼)', 'plan': 'bot',
             'desc': '[2027-01-02 사용자] 표마왕 규칙(rb-17)과 같고 하나만 더함 — ① 한 방향으로 쭉 가다(최근 건 10번이 같은 방향) 2번 연달아 실패하면 쉼(연패는 방향이 바뀌는 순간) '
                     '② 복귀: 조합 OX 최근 15개에 그 방향 패가 많다가 최근 4개 중 3개가 승 + 조합 % 가 45% 위로 오르는 중 + 그래프도 오름(역방향은 반대 모양)이 지금 방향으로 보일 때 '
                     '③ 반등이어도 조합이 48~53% 면 더 기다림 ④ 40블록째에도 안 잡히면 "분석기 교체 자리"로 기록만 남김(실제 교체는 안 함). 쉬는 동안 부스트 단계는 그대로. '
                     '어제·오늘 실제 신호 대입: 5연속 실패 어제 26 → 8번 · 오늘 21 → 7번, 7연속+ 어제 5 → 2번 · 오늘 2 → 0번, 대신 채굴이 어제 1/3 · 오늘 60% 로 줆(대기 평균 25~94블록).',
             'cfg': {'pyo': {'tw_run': 2}, 'warm': 0, 'fwa': 0, 'asr': 0, 'srw': 0}, 'ox_rest': True},
    # [2027-01-02 14:52 사용자 "1번을 데스크로 만들고 보자"] 회색 선 방식: 방향을 조합 %(밝은 선)와 100블록 평균(회색 선)의 위아래로만 정함.
    'gray3': {'label': '회색 선 방식 · 선 위 정방향 / 아래 역방향 · ±3%p 안은 안 검', 'plan': 'bot',
              'desc': '[2027-01-02 사용자] 조합 그래프의 회색 선(100블록 평균)이 기준 — 조합 %가 회색 선보다 3%p 넘게 위면 정방향, 3%p 넘게 아래면 역방향, '
                      '그 사이(두 선이 붙어 있을 때)는 방향이 안 보여서 걸지 않음. 표마왕 규칙의 방향 전환·화살표 15%는 쓰지 않음. 부스트 대기·장줄 대기·시간 대기는 실전 설정 그대로. '
                      '쉼 폭 3%p 는 확정이 아님 — 01-02 15:50 에 다시 세어 보니 폭(0~8%p)끼리 뚜렷한 차이가 없었음(처음 적었던 "7연속 실패 3 → 2번"은 다시 확인되지 않음). 회색선2 와 나란히 본다.',
              'cfg': {'gl': 3, 'warm': 0, 'fwa': 0, 'asr': 0, 'srw': 0}, 'ox_rest': True},
    # [2027-01-02 18:50 사용자 "만들어"] 그래프 규칙 연습기: 실전 그래프 규칙과 같은 계산에서 '세 선 꼬임 쉼'만 끈 것 — 꼬여서 쉰 자리가 실제로 어땠는지 나란히 보려고.
    'graph1': {'label': '그래프 규칙 · 꼬임 쉼만 끔 · 쉼은 조커 뒤·장줄만', 'plan': 'bot',
               'desc': '[2027-01-02 사용자] 실전 그래프 규칙(메인의 그래프 버튼)과 같은 계산: 조합이 회색 선 위면 정방향·아래면 역방향 · 차이 0%는 안 검 · 선을 넘으면 방향만 바꾸고 2%p 이상이 두 블록 이어지면 들어감'
                       '(조합과 전체 선이 붙어 있으면 5%p) · 붙어 있던 조합과 전체 선이 3%p 넘게 벌어지면 회색 선을 못 넘었어도 그쪽으로 들어감. 숫자는 서버 옵션을 따라감. '
                       '실전과 다른 점 하나: 세 선 꼬임 쉼을 끔 — 실전이 꼬여서 쉰 블록에 이 연습기는 건다. 쉼은 조커 뒤·장줄 대기만(퐁당·긴 교차·시간 쉼·줄 역배팅 쉼 없음). 부스트 대기는 실전 설정 그대로.',
               'cfg': {'gr': {'tangle': 0}, 'fwa': 0, 'srw': 0, 'zw': 0, 'tr': [], 'pong': 0, 'line': 0, 'ww': 0, 'wc': 0, 'chop': 0}, 'ox_rest': True},
    # [2027-01-02 15:57 사용자 "내 생각에도 2프로나 1프로가 나은 것 같은데" → "만들어"] 회색선3 과 같고 쉼 폭만 2%p — 같은 시간대를 나란히 돌려 비교.
    'gray2': {'label': '회색 선 방식 · 선 위 정방향 / 아래 역방향 · ±2%p 안은 안 검', 'plan': 'bot',
              'desc': '[2027-01-02 사용자] 회색선3 과 같은 방식인데 두 선이 붙었다고 보는 폭만 2%p. 조합 %가 회색 선(100블록 평균)보다 2%p 넘게 위면 정방향, 2%p 넘게 아래면 역방향, 그 사이는 안 검. '
                      '01-02 15:50 대입(단순 계산): 오늘 전체 7연속 실패 쉼 없음 10 · ±2 6 · ±3 7번, 14시 이후 최장 연속 실패 쉼 없음 4 · ±2 4 · ±3 6번 — 차이가 작아 하루 기록만으로는 확정 못 함.',
              'cfg': {'gl': 2, 'warm': 0, 'fwa': 0, 'asr': 0, 'srw': 0}, 'ox_rest': True},
    'auto_base': {'label': '지금 설정 그대로 · 자동 계산 (표마왕 규칙의 짝)', 'plan': 'bot',
                  'desc': '[2027-01-01] 표마왕 규칙 데스크와 같은 금액표·같은 계산에서 규칙만 뺀 것. 손으로 방향을 바꿔도 따라가지 않고 화살표·쉼 설정대로만 간다 — 규칙 데스크와 나란히 보는 기준.', 'cfg': {}, 'ox_rest': True},
    'sz_rest': {'label': '짧은 줄 구간 쉼', 'desc': '짧은 줄 구간에선 1등 채굴기 대신 아예 쉼', 'cfg': {'srmode': 'rest'}},
    'sz_auto': {'label': '짧은 줄 구간 자동', 'desc': '짧은 줄 구간에서 역방향·1등 채굴기 최근 성적이 좋은 쪽을 자동으로 따라감', 'cfg': {'srmode': 'auto'}},
    'color_mom': {'label': '색 몰림 50/6', 'desc': '[사용자 가설 2026-12-29] 채굴기 무시 · 최근 50장에 한 색이 31장 이상(12장 차) 몰리면 그 색만, 아니면 쉼 (부스트 쉼·시간 쉼은 같이)', 'cfg': {'cm_w': 50, 'cm_t': 6}},
    'hilo_flat': {'label': 'HL 정액 1C', 'desc': '[2026-12-29] 직전 카드 3·4·5면 HI, J·Q·K면 LO, 나머지는 쉼 · 배당 1.2~1.5 · 정액 1C(부스트 없음)', 'cfg': None, 'hilo': True, 'flat': 1.0},
    'hilo_boost': {'label': 'HL 마틴 0.5C', 'desc': '[2026-12-29 사용자] 같은 규칙 · 회수형 마틴: 0.5C 시작, 지면 (잃은 돈 + 0.5C) ÷ (배당−1) 만큼 걸어 한 번에 회수 · 얼마나 깊어지는지(최대 금액) 기록', 'cfg': None, 'hilo': True, 'martin': 0.5},
    'hilo_r15': {'label': 'HL 1.5만 마틴', 'desc': '[2026-12-29 사용자] 직전 카드 5(HI)·J(LO) 배당 1.5일 때만 · 1.2·1.33은 아예 안 함 · 회수형 마틴 0.5C', 'cfg': None, 'hilo': True, 'martin': 0.5, 'only': [1.5]},
    'hilo_perrate': {'label': 'HL 배당별 마틴', 'desc': '[2026-12-29 사용자] 1.2·1.33·1.5 마틴을 따로 셈 — 1.5에서 지면 다음 1.5가 나올 때까지 그 마틴은 멈추고 다른 배당은 0.5C부터', 'cfg': None, 'hilo': True, 'martin': 0.5, 'per_rate': True},
    'hilo_r15cap4': {'label': 'HL 1.5만+4단계', 'desc': '[2026-12-29 사용자] 1.5만 + 4연패면 포기하고 0.5C부터 (20,000장: 다운 27번 작게, 최대 18C)', 'cfg': None, 'hilo': True, 'martin': 0.5, 'only': [1.5], 'cap': 4},
    'hilo_no12cap4': {'label': 'HL 1.2 제외+4단계 (본전만)', 'desc': '[2026-12-29 사용자] 배당 1.5·1.33만(직전 3·K 의 1.2는 안 함) + 4연패면 포기 + 연패 땐 본전만 회수(이익 0.5C 안 노림 → 금액 절반) (20,000장: −225C · 포기 43 · 최대 24.7C)', 'cfg': None, 'hilo': True, 'martin': 0.5, 'only': [1.5, 1.33], 'cap': 4, 'even': True},
    'hilo_no12cap4_low': {'label': 'HL 1.2 제외+4단계 (본전만) + 낮은카드≤3 쉼', 'desc': '[2026-12-29 사용자] 위와 같은데, 직전 카드 앞 15장에 낮은 카드(2~5)가 3장 이하면 그 판은 쉼 (20,000장: −225C → −57C · 포기 43 → 29 · 쉰 판 1,526 — 우연일 수 있어 하루 확인용)', 'cfg': None, 'hilo': True, 'martin': 0.5, 'only': [1.5, 1.33], 'cap': 4, 'even': True, 'low_skip': 3},
    'hilo_r15rec5_win': {'label': 'HL 1.5로만 회수 5단계 (본전만) + 성공 뒤에만', 'desc': '[2026-12-30 사용자] 17번(1.5로만 회수·5단계·본전만)에 "직전 가상 성공 뒤에만 들어감"을 더함 (20,000장: +204C · 최저 −2.8C · 포기 4 · 건수 35% 적음 — 한 표본이라 운 섞임)', 'cfg': None, 'hilo': True, 'martin': 0.5, 'only': [1.5, 1.33], 'cap': 5, 'even': True, 'rec_only': [1.5], 'after_win': True},
    'hilo_r15rec5_rep': {'label': 'HL 1.5로만 회수 5단계 (본전만) + 같은 숫자 연속 뒤 한 장 쉼', 'desc': '[2026-12-31 사용자 "J 다음 J, 5 다음 5 나오면 쉬었다면"] 17번과 같은데 직전 두 장이 같은 숫자(J·J, 5·5)면 바로 다음 한 장은 안 걺 (20,000장: 17번 −139C·포기 16 → +26C·포기 11·최저 −64C · 건수 8% 적음 · 앞뒤 1만장 모두 포기 줄었지만 0은 아님)', 'cfg': None, 'hilo': True, 'martin': 0.5, 'only': [1.5, 1.33], 'cap': 5, 'even': True, 'rec_only': [1.5], 'rep_next': True},
    'hilo_r15rec4_rep_jk3_1c': {'label': 'HL 1.5로만 회수 4단계 (본전만) · 시작 1C · 같은 숫자 뒤 1장 쉼 · 조커 뒤 3장 쉼', 'desc': '[2027-01-01 사용자 "14-1을 만들고 조커에도 쉼 3번 넣고 1로 올려서 최대 4연패까지"] hl-14번(1.5·1.33배 자리만 · 회수는 1.5배 자리에서 본전만 · 같은 숫자 연속 뒤 1장 쉼)과 같고, 시작 금액 1C · 4번 지면 포기(1→2→6→18C, 포기 한 번 27C) · 조커 뒤 3장 쉼. 카드 2만장: 수익 +58C(앞 절반 −97 / 뒤 절반 +155) · 포기 30번(잃은 합 810C) · 최저 −157C · 최대 한 판 18C. 5단계(hl-14)보다 포기가 훨씬 잦고(12→30번) 한 번에 잃는 돈은 작음(81→27C)', 'cfg': None, 'hilo': True, 'martin': 1.0, 'only': [1.5, 1.33], 'cap': 4, 'even': True, 'rec_only': [1.5], 'rep_next': True, 'jk_rest': 3},
    # [2027-01-01 사용자 "HL 을 현실적으로 내가 배팅할 수 있는 금액으로(hl-14 같은 금액) · 안 겹치는 컨셉"] 한 판 최대 27C 안쪽의 새 컨셉 네 개.
    #   엿새 카드(1.5 자리 3,271건 · 성공 66.4% · 본전 66.7%)로 돌려 본 값을 desc 에 적음 — 넷 다 합계가 0 근처(성공률은 못 바꾸고 돈이 움직이는 모양만 다름).
    'hilo_paroli': {'label': 'HL 이긴 뒤 올리기 (1.5만 · 0.5→1→2C)', 'desc': '[2027-01-01 사용자 "안 겹치는 컨셉" · "이건 최대 2까지만 걸어야지"] 지면 키우는 게 아니라 이기면 키움: 0.5C 에서 이기면 1C, 또 이기면 2C — 지거나 2C 까지 이기면 0.5C 로. 잃은 돈을 되찾으려 금액을 올리지 않아 포기가 없음. 엿새 모의: 합계 −3C · 하루 −18 ~ +24C · 가장 깊이 −35C', 'cfg': None, 'hilo': True, 'only': [1.5], 'stake': {'kind': 'paroli', 'ladder': [0.5, 1, 2]}, 'practice_only': True},
    'hilo_stair': {'label': 'HL 계단 (1.5만 · 지면 +1C 이기면 −1C · 상한 9C)', 'desc': '[2027-01-01 사용자 "안 겹치는 컨셉"] 한 번에 되찾지 않고 한 칸씩: 지면 1C 올리고 이기면 1C 내림(1~9C). 엿새 모의: 합계 +4C · 하루 −16 ~ +34C · 가장 깊이 −74C', 'cfg': None, 'hilo': True, 'only': [1.5], 'stake': {'kind': 'stair', 'unit': 1, 'cap': 9}, 'practice_only': True},
    'hilo_wait2': {'label': 'HL 정배 2패 본 뒤 들어가기 (1.5로만 회수 5단계 · 본전만)', 'desc': '[2027-01-01 사용자 "역배가 몰려왔네" · "안 겹치는 컨셉"] 정배(3·4·5 뒤 HI, J·Q·K 뒤 LO)가 2번 연달아 틀린 걸 지켜본 뒤에만 hl-14 식(0.5→1→3→9→27C)으로 한 묶음 걸고, 끝나면 다시 지켜봄. 엿새 모의: 397건 · 합계 −6C · 포기 1번 · 가장 깊이 −42C (역배 직후에도 다음 성공률은 66.5%로 같았음 — 판 수만 1/12)', 'cfg': None, 'hilo': True, 'martin': 0.5, 'only': [1.33, 1.5], 'rec_only': [1.5], 'cap': 5, 'even': True, 'wait_fav': 2, 'practice_only': True},
    'hilo_once': {'label': 'HL 한 번만 회수 (1.5만 · 0.5→1C · 2번 지면 포기)', 'desc': '[2027-01-01 사용자 "안 겹치는 컨셉"] 0.5C 에서 지면 1C 로 딱 한 번만 되찾고, 또 지면 포기(1.5C). 한 판 최대 1C. 엿새 모의: 합계 −9C · 포기 277번(한 번 1.5C) · 가장 깊이 −29C', 'cfg': None, 'hilo': True, 'martin': 0.5, 'only': [1.5], 'cap': 2, 'even': True},
    'hilo_r15rec5': {'label': 'HL 1.5로만 회수 5단계 (본전만)', 'desc': '[2026-12-29 사용자] 1.5·1.33 걸되, 한 번 지면 회수는 1.5(5·J)에서만 — 1.33은 회수 끝날 때까지 건너뜀 · 5연패면 포기 · 본전만 (20,000장: −73C · 포기 15 · 최대 27C · 회수 대기 평균 7판)', 'cfg': None, 'hilo': True, 'martin': 0.5, 'only': [1.5, 1.33], 'cap': 5, 'even': True, 'rec_only': [1.5]},
    'hilo_cap4_even': {'label': 'HL 마틴 4단계 한도 · 본전만 (14-1)', 'desc': '[2026-12-31 사용자 "14번과 같은 결과에 금액만 적게"] 14번과 거는 판·성공/실패가 똑같고 회수를 본전까지만(이익 0.5C 안 노림) → 금액 절반 (오늘 카드: 14번 +191C·최대 90C → +94C·최대 45C, 포기 0 같음 · 2만장: −790 → −401C, 포기 33 같음)', 'cfg': None, 'hilo': True, 'martin': 0.5, 'cap': 4, 'even': True, 'fixed_no': '14-1'},
    'hilo_cap4_even_jk3': {'label': 'HL 4단계 한도 · 본전만 · 조커 뒤 3장 쉼 (14-2)', 'desc': '[2026-12-31 사용자 "조커 뒤엔 같은 숫자가 잘 나온다 · 4연패+ 지출을 조금이라도 줄이자"] 14-1번과 똑같고 조커가 나온 뒤 3장만 더 쉼(회수 중이던 금액은 그대로 이어감). 카드 2만장: 조커 뒤 3장 안 같은 숫자 연속 10.2%(평소 8.1%) · 포기 31→25번 · 포기로 잃은 합 1,249→1,040C (건수 −6%)', 'cfg': None, 'hilo': True, 'martin': 0.5, 'cap': 4, 'even': True, 'jk_rest': 3, 'fixed_no': '14-2'},
    'hilo_cap4_jk3_rep': {'label': 'HL 4단계 한도 · 0.5C 먹기 · 조커 뒤 3장 쉼 · 5·5/J·J 뒤 1판 쉼 (14-4)', 'desc': '[2027-01-01 사용자 "JJ 나 55 뒤엔 1판 쉬자"] 14-3번과 똑같고, 직전 두 장이 5·5 또는 J·J 면 바로 다음 한 판만 더 쉼(회수 중이던 금액은 그대로 이어감). 카드 2만장: 14-3번 포기 29번·−465C → 포기 20번·−188C (건수 −3%) · 날마다 포기 11·1·7·6·2 → 8·2·6·4·0 · 쉼 하나로 포기 수가 ±5번은 흔들릴 수 있어 확실한 효과라고는 못 함', 'cfg': None, 'hilo': True, 'martin': 0.5, 'cap': 4, 'jk_rest': 3, 'rep_nums': [5, 11], 'fixed_no': '14-4'},
    'hilo_cap4_jk3': {'label': 'HL 4단계 한도 · 0.5C 먹기 · 조커 뒤 3장 쉼 (14-3)', 'desc': '[2026-12-31 사용자 "14-3은 회수용 말고 0.5 먹는 걸로"] 14번(잃은 돈 + 0.5C 를 한 번에 되찾음)과 똑같고 조커가 나온 뒤 3장만 더 쉼. 14-2번의 0.5C 먹기 판. 카드 2만장: 14번 −637C·포기 31 → −319C·포기 25 (최대 한 판 180C) · 오늘 카드 +249C·포기 0', 'cfg': None, 'hilo': True, 'martin': 0.5, 'cap': 4, 'jk_rest': 3, 'fixed_no': '14-3'},
    'hilo_cap4': {'label': 'HL 마틴 4단계 한도', 'desc': '[2026-12-29 사용자] 한 번에 회수하는 마틴인데 4단계(4연패)까지만 · 그 뒤는 포기하고 0.5C부터 (작은 다운을 자주)', 'cfg': None, 'hilo': True, 'martin': 0.5, 'cap': 4},
    'hilo_winm': {'label': 'HL 성공뒤 마틴', 'desc': '[2026-12-29] 직전 판이 정배 성공이었을 때만 + 가장자리 6장 · 같은 회수형 마틴 0.5C (20,000장 환급 0.995 — 우연인지 보는 용)', 'cfg': None, 'hilo': True, 'martin': 0.5, 'after_win': True},
    'sz_nolose': {'label': '1등 연패 무시', 'desc': '짧은 줄 구간 1등 채굴기를 연패 중이어도 그대로 따라감 (연패 쉼 끔)', 'cfg': {'bls': 0}},
    'sz_recv': {'label': '짧은 줄 구간 역방향만', 'desc': '짧은 줄 구간에선 역방향 신호만', 'cfg': {'srmode': 'r'}},
    'sz_off': {'label': '짧은 줄 구간 끔', 'desc': '짧은 줄 구간 옵션 없이 (옛 설정)', 'cfg': {'srw': 0}},
    'recv_only': {'label': '역방향 고정', 'desc': '화살표 없이 항상 역방향', 'cfg': {'side': 'r'}},
    'normal_only': {'label': '정방향 고정', 'desc': '화살표 없이 항상 정방향', 'cfg': {'side': 'n'}},
    'mix6': {'label': '화살표+성적 혼합', 'desc': '최근 30블록 정·역 성적이 6점 이상 벌어지면 성적 쪽 우선', 'cfg': {'side': 'mix', 'sn': 30, 'sm': 6}},
    'no_whip': {'label': '엇박자 쉼 끔', 'desc': '엇박자 쉼·강화 쉼 없이', 'cfg': {'ww': 0, 'wc': 0}},
    'no_rest': {'label': '부스트 대기 끔', 'desc': '4연패 뒤 가상 2승 대기 없이 바로 이어 걸기', 'cfg': {'K': 0}},
}


# [2027-01-01 18:15 사용자 "hl-1·2·3·4·6·7·8·9·15 얘네는 금액을 조정하라고 내 14번처럼"]
#   한 판에 90~216C 까지 나오던 아홉 개를 hl-14 와 같은 금액대(한 판 최대 27C)로. 거는 자리·쉼(각 데스크의 컨셉)은 그대로 두고 금액만 바꾼다:
#   회수는 배당 1.5 자리에서만(1.2·1.33 자리에서 되찾으려면 5배·3배를 걸어야 해서 금액이 뜀) + 단계 한도.
#   원래 '잃은 돈 + 0.5C' 였던 데스크는 그 성격을 남겨 0.5→2→6→18C(4단계), 본전만이던 데스크는 0.5→1→3→9C(4단계) 또는 →27C(5단계).
#   amt_v: 금액 방식 판 번호 — 바뀌면 practice.ensure_defaults 가 진행 중이던 회수 대기(옛 금액 기준)를 한 번 지운다.
_AMT14 = {
    'hilo_boost':         ('HL 전 배당 진입 · 1.5로만 회수 5단계 (본전만)', {'even': True, 'rec_only': [1.5], 'cap': 5}, '0.5→1→3→9→27C'),
    'hilo_winm':          ('HL 성공 뒤에만 진입 · 1.5로만 회수 5단계 (본전만)', {'even': True, 'rec_only': [1.5], 'cap': 5}, '0.5→1→3→9→27C'),
    'hilo_r15':           ('HL 1.5만 · 5단계 (본전만)', {'even': True, 'cap': 5}, '0.5→1→3→9→27C'),
    'hilo_perrate':       ('HL 배당별 따로 · 3단계 (본전만)', {'even': True, 'cap': 3}, '1.5: 0.5→1→3C · 1.33: 0.5→1.52→6.12C · 1.2: 0.5→2.5→15C'),
    'hilo_cap4':          ('HL 전 배당 진입 · 1.5로만 회수 4단계 · 0.5C 먹기', {'rec_only': [1.5], 'cap': 4}, '0.5→2→6→18C'),
    'hilo_cap4_even':     ('HL 전 배당 진입 · 1.5로만 회수 4단계 (본전만)', {'rec_only': [1.5], 'cap': 4}, '0.5→1→3→9C'),
    'hilo_cap4_even_jk3': ('HL 전 배당 진입 · 1.5로만 회수 4단계 (본전만) · 조커 뒤 3장 쉼', {'rec_only': [1.5], 'cap': 4}, '0.5→1→3→9C'),
    'hilo_cap4_jk3':      ('HL 전 배당 진입 · 1.5로만 회수 4단계 · 0.5C 먹기 · 조커 뒤 3장 쉼', {'rec_only': [1.5], 'cap': 4}, '0.5→2→6→18C'),
    'hilo_cap4_jk3_rep':  ('HL 전 배당 진입 · 1.5로만 회수 4단계 · 0.5C 먹기 · 조커 뒤 3장 쉼 · 5·5/J·J 뒤 1판 쉼', {'rec_only': [1.5], 'cap': 4}, '0.5→2→6→18C'),
}
for _k, (_lab, _kw, _lad) in _AMT14.items():
    _p = PRESETS[_k]
    _p['desc'] = (f'[2027-01-01 사용자 "금액을 조정 — 내 14번처럼"] 금액만 현실적으로 바꿈: {_lad} (한 판 최대 27C 안쪽). 거는 자리·쉼은 전과 같음. '
                  f'이날 이전 기록은 옛 금액(한 판 90~216C) 기준. ← 전: {_p["label"]} · ' + _p['desc'])
    _p['label'] = _lab
    _p.update(_kw); _p['amt_v'] = 2

# [2026-12-31] 고정 설정 데스크(서버 옵션을 안 따라감) — 묶음은 practice_engine2.FIXED
from services import practice_engine2 as _e2   # noqa: E402
for _k, (_label, _desc, _diff) in _e2.FIXED.items():
    PRESETS[_k] = {'label': _label, 'desc': _desc + ' — ' + _e2.describe(_e2.fixed_cfg(_k)), 'cfg': None, 'fixed': True}


def base_cfg(rules, recv_on):
    """서버 옵션 → 재현 cfg (replay_lab.current_settings 와 같음)."""
    rl = rules or {}
    fixed = None if (rl.get('r_arrow') or rl.get('r_flip')) else ('r' if recv_on else 'n')
    return dict(
        arrow=(float(rl.get('arrow_pct', 5)) / 100) if rl.get('r_arrow') else 0, color=None, side=fixed,
        K=int(rl.get('martin_rest_k', 4)) if rl.get('c_martin_rest') else 0, win=int(rl.get('martin_rest_win', 2)), cap=int(rl.get('martin_rest_n', 10)),
        line=int(rl.get('line_guard_k', 4)) if rl.get('c_line_guard') else 0,
        warm=int(rl.get('c_warmup_norm_n', 15)) if rl.get('c_warmup_norm') else 0, warml=int(rl.get('c_warmup_n', 3)) if rl.get('c_warmup') else 0,
        chop=1, pong=1 if rl.get('r_pong_rest', True) else 0,
        ll=int(rl.get('long_line_k', 6)) if rl.get('c_long_line') else 0, lla=int(rl.get('long_line_after', 2)), llv=True,
        asn=1 if rl.get('n_all_same') else 0, asr=0 if rl.get('r_bet_all_same', True) else 1,
        ww=int(rl.get('whip_n', 20)) if rl.get('c_whip_rest') else 0, wk=int(rl.get('whip_k', 2)),
        wc=int(rl.get('whip_cold_n', 20)) if rl.get('c_whip_cold') else 0, wck=int(rl.get('whip_cold_k', 7)),
        srw=int(rl.get('short_zone_n', 30)) if rl.get('c_short_zone') else 0, srl=int(rl.get('short_zone_k', 5)),
        srmode={0: 'rest', 1: 'best', 2: 'r', 3: 'auto'}.get(int(rl.get('short_zone_mode', 1) or 0), 'best'),
        aw=int(rl.get('short_zone_auto_n', 20) or 20), am=int(rl.get('short_zone_auto_m', 2) or 0),
        bls=int(rl.get('short_zone_lose', 2) or 0),
        tr=[w for on, w in ((rl.get('c_time_rest_am'), (480, 540)), (rl.get('c_time_rest_noon'), (720, 750)), (rl.get('c_time_rest_eve'), (1080, 1140)), (rl.get('c_time_rest_night'), (1410, 1440))) if on])


def describe(cfg):
    """사람이 읽는 설정 요약 한 줄."""
    if not cfg:
        return '서버 신호 그대로'
    p = []
    if cfg.get('cm_w'):
        p.append(f"색 몰림 {cfg['cm_w']}장/{cfg.get('cm_t')} (채굴기 안 씀)")
    if cfg.get('side') in ('n', 'r'):
        p.append('정방향 고정' if cfg['side'] == 'n' else '역방향 고정')
    elif cfg.get('side') in ('score', 'mix'):
        p.append(f"화살표 {int(round((cfg.get('arrow') or 0) * 100))}+성적{cfg.get('sn', 30)}·차{cfg.get('sm', 3)}")
    else:
        p.append(f"화살표 {int(round((cfg.get('arrow') or 0) * 100))}" if cfg.get('arrow') else '화살표 없음')
    p.append(f"부스트대기 {cfg['K']}({cfg.get('win')}승·{cfg.get('cap')}판)" if cfg.get('K') else '부스트대기 끔')
    p.append(f"줄역배팅 {cfg['line']}장" if cfg.get('line') else '줄역배팅 끔')
    p.append(f"장줄 {cfg['ll']}" if cfg.get('ll') else '장줄 끔')
    p.append(f"엇박자 {cfg['ww']}/{cfg.get('wk')}" if cfg.get('ww') else '엇박자 끔')
    p.append(f"강화쉼 {cfg['wc']}중{cfg.get('wck')}" if cfg.get('wc') else '강화쉼 끔')
    if cfg.get('srw'):
        p.append(f"짧은줄 {cfg['srw']}/{cfg.get('srl')} " + {'rest': '쉼', 'best': '1등채굴기', 'r': '역방향', 'n': '정방향', 'auto': '자동(성적 좋은 쪽)'}.get(cfg.get('srmode'), cfg.get('srmode')))
        if cfg.get('srmode') == 'best' and cfg.get('bls'):
            p.append(f"1등 {cfg['bls']}연패면 쉼")
    else:
        p.append('짧은줄 끔')
    if cfg.get('tr'):
        p.append('시간쉼')
    return ' · '.join(p)


def rig_losing(PR, i, kx, n):
    """그 채굴기 최근 픽(조커·픽없음 제외) n개가 전부 실패면 True."""
    if not n:
        return False
    c = 0
    for q in reversed(PR[max(0, i - 60):i]):
        pk = q.get(kx)
        if pk not in ('RED', 'BLACK') or q.get('actual') not in ('RED', 'BLACK'):
            continue
        if pk == q.get('actual'):
            return False
        c += 1
        if c >= n:
            return True
    return False


def best_rig_pick(PR, i, n=20, lose=0):
    best, bh, tie = None, -1, False
    for kx in ('daily1', 'daily2', 'daily3', 'daily4', 'daily5'):
        h = sum(1 for q in PR[max(0, i - n):i] if q.get(kx) in ('RED', 'BLACK') and q.get(kx) == q.get('actual'))
        if h > bh:
            best, bh, tie = kx, h, False
        elif h == bh:
            tie = True
    if not best or tie:
        return None
    if lose and rig_losing(PR, i, best, int(lose)):
        return None
    pk = PR[i].get(best)
    return pk if pk in ('RED', 'BLACK') else None


def short_zone(acts, i, srw, srl):
    t = [a for a in acts[max(0, i - srw):i] if a in ('RED', 'BLACK')]
    c = mx = 0
    pv = None
    for a in t:
        c = c + 1 if a == pv else 1
        pv = a
        mx = max(mx, c)
    return len(t) >= srw * 0.8 and mx < srl


def sides(PR, cfg):
    th, color, side = cfg['arrow'], cfg.get('color'), cfg.get('side')
    on, since, out = False, None, []
    last_sw = [-10 ** 9]
    acts_all = [r.get('actual') for r in PR]
    srmode = cfg.get('srmode') or 'rest'
    for n, r in enumerate(PR):
        if r.get('mode') != 'normal':
            out.append(True)
            since = r.get('since')
            continue
        zone = bool(cfg.get('srw')) and srmode in ('n', 'r', 'arrow') and short_zone(acts_all, n, cfg['srw'], cfg.get('srl', 5))
        if zone and srmode in ('n', 'r'):
            out.append(srmode == 'r')
            continue
        if side in ('n', 'r'):
            out.append(side == 'r')
            continue
        score_vote = None
        if side in ('score', 'mix'):
            sn, sm = cfg.get('sn') or 30, cfg.get('sm') or 3
            hn = hr = 0
            for q in PR[max(0, n - sn):n]:
                a, nm, rc = q.get('actual'), q.get('normal'), q.get('recv')
                if a not in ('RED', 'BLACK'):
                    continue
                if nm in ('RED', 'BLACK'):
                    hn += (nm == a)
                if rc in ('RED', 'BLACK'):
                    hr += (rc == a)
            diff = hr - hn
            if side == 'score':
                if diff >= sm:
                    on = True
                elif diff <= -sm:
                    on = False
                out.append(on)
                continue
            score_vote = True if diff >= sm else (False if diff <= -sm else None)
        cw, c1 = r.get('combo_w'), r.get('combo_100r')
        d = None if cw is None or c1 is None else cw - c1
        if r.get('since') != since:
            since = r.get('since')
            if th and d is not None:
                on = d <= -th
        if th and d is not None:
            hold = cfg.get('hold') or 0
            k = th
            if zone and srmode == 'arrow':
                k = th * cfg.get('srx', 0.5)
            if n - last_sw[0] >= hold:
                if not on and d <= -k:
                    on = True
                    last_sw[0] = n
                elif on and d >= k:
                    on = False
                    last_sw[0] = n
        if color and cw is not None:
            lo, hi = color
            if cw <= lo:
                on = True
            elif cw >= hi:
                on = False
        out.append(on if score_vote is None else score_vote)
    return out


def picks(PR, cfg):
    """블록마다 그 설정의 픽(또는 None=쉼). 부스트 대기 포함."""
    acts = [r.get('actual') for r in PR]
    S = sides(PR, cfg)
    whip = [False] * len(PR)
    if cfg.get('ww'):
        fl = [j for j in range(1, len(S)) if S[j] != S[j - 1]]
        for j in range(len(PR)):
            whip[j] = sum(1 for f in fl if j - cfg['ww'] < f <= j) >= cfg.get('wk', 2)
    vh = []
    cold = [False] * len(PR)
    if cfg.get('wc'):
        for j, (r, recv) in enumerate(zip(PR, S)):
            h = vh[-cfg['wc']:]
            cold[j] = len(h) >= cfg['wc'] and sum(h) <= cfg.get('wck', 7)
            n_, v_, a_ = r.get('normal'), r.get('recv'), r.get('actual')
            if a_ in ('RED', 'BLACK') and n_ in ('RED', 'BLACK') and v_ in ('RED', 'BLACK'):
                vh.append((v_ if recv else n_) == a_)
    trw = cfg.get('tr') or []
    out = []
    since = None; age = 0; run = 0; armed = True; rest = False; restn = 0; wins = 0; sp = None; sp_ll = False
    zh = []   # 자동 모드: 구간 블록마다 (역방향 맞음, 1등 맞음)
    for i, (r, recv) in enumerate(zip(PR, S)):
        if r.get('since') != since:
            since = r.get('since'); age = 0
        else:
            age += 1
        mode = r.get('mode')
        p = r.get('recv') if recv else r.get('normal')
        p = p if p in ('RED', 'BLACK') else None
        if cfg.get('cm_w'):
            # [사용자 가설 2026-12-29] 색 몰림: 최근 cm_w장 중 한 색이 반 + cm_t 장 이상이면 그 색, 아니면 쉼 (채굴기 신호는 안 씀)
            w = [a for a in acts[max(0, i - int(cfg['cm_w'])):i] if a in ('RED', 'BLACK')]
            rr = sum(1 for a in w if a == 'RED'); bb = len(w) - rr; need = 2 * int(cfg.get('cm_t') or 1) - (int(cfg['cm_w']) % 2)
            p = 'RED' if (len(w) >= int(cfg['cm_w']) and rr - bb >= need) else ('BLACK' if (len(w) >= int(cfg['cm_w']) and bb - rr >= need) else None)
        srmode = cfg.get('srmode') or 'rest'
        if p and cfg.get('srw') and srmode in ('rest', 'best', 'auto') and short_zone(acts, i, cfg['srw'], cfg.get('srl', 5)):
            if srmode == 'auto':
                # [2026-12-29] 자동: 최근 aw개 구간 블록에서 역방향이 1등보다 am 이상 더 맞췄으면 역방향, 아니면 1등
                rp = r.get('recv') if r.get('recv') in ('RED', 'BLACK') else None
                bp = best_rig_pick(PR, i, lose=cfg.get('bls', 0))
                aw, am = int(cfg.get('aw') or 20), int(cfg.get('am') or 0)
                hr_ = sum(1 for x, y in zh[-aw:] if x); hb_ = sum(1 for x, y in zh[-aw:] if y)
                zh.append((rp == r['actual'] if rp else False, bp == r['actual'] if bp else False))
                p = rp if (hr_ - hb_) >= am else bp
            else:
                p = None if srmode == 'rest' else best_rig_pick(PR, i, lose=cfg.get('bls', 0))
        last = acts[max(0, i - 4):i]
        if p and cfg.get('pong') and recv and mode != 'pong' and len(last) >= 4 and all(last[j] != last[j + 1] for j in range(3)):
            p = None
        if p and mode == 'pong' and not (len(last) >= 3 and last[-1] != last[-2] and last[-2] != last[-3]):
            p = None
        if p and cfg.get('line'):
            n = 0
            while n < i and acts[i - 1 - n] == acts[i - 1]:
                n += 1
            if n >= cfg['line'] and p != acts[i - 1]:
                p = None
        if p and cfg.get('chop') and r.get('chop'):
            p = None
        if p and whip[i]:
            p = None
        if p and cold[i]:
            p = None
        if p and trw and r.get('t'):
            mn = _D.datetime.fromtimestamp(r['t'], _KST)
            mn = mn.hour * 60 + mn.minute
            if any(a <= mn < b for a, b in trw):
                p = None
        if p and (cfg.get('asr') if recv else cfg.get('asn')):
            v5 = [r.get(f'raw{q}') for q in range(1, 6)]
            if all(x in ('RED', 'BLACK') for x in v5) and len(set(v5)) == 1:
                p = None
        inll = False
        llk = cfg.get('ll') or 0
        if llk:
            seq = [x for x in acts[max(0, i - 80):i] if x in ('RED', 'BLACK')]
            j = len(seq); d = 0
            while j > 0:
                c = seq[j - 1]; m = 0
                while j - m > 0 and seq[j - 1 - m] == c:
                    m += 1
                if m >= llk:
                    inll = d == 0 or d <= (cfg.get('lla') or 0)
                    break
                d += m; j -= m
                if d > (cfg.get('lla') or 0):
                    break
            if inll:
                p = None
        if p and ((mode == 'normal' and age < (cfg.get('warm') or 0)) or (mode == 'lose' and age < (cfg.get('warml') or 0))):
            p = None
        if rest:
            restn += 1
            if sp is not None and sp == acts[i - 1] and not (cfg.get('llv') and sp_ll):
                wins += 1
            sp = p
            sp_ll = inll
            if (cfg.get('win') and wins >= cfg['win']) or restn > cfg.get('cap', 15):
                rest = False
            else:
                out.append(None)
                continue
        if p:
            if p == r.get('actual'):
                run = 0; armed = True
            else:
                run += 1
                if cfg.get('K') and armed and run >= cfg['K']:
                    armed = False; rest = True; restn = 0; wins = 0; sp = None
        out.append(p)
    return out


def pick_last(rows, cfg):
    """최근 기록(마지막이 이번 블록, actual 포함)으로 이번 블록의 픽을 돌려준다."""
    PR = [r for r in rows if r.get('actual') in ('RED', 'BLACK')][-WINDOW:]
    if not PR or PR[-1] is not rows[-1] and PR[-1].get('gid') != rows[-1].get('gid'):
        return None
    return picks(PR, cfg)[-1]
