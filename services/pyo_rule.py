"""[2027-01-01 19:41 사용자(표마왕) "이제 데스크를 만들고, 지켜봐 보자"] 표마왕 규칙 — 사용자가 손으로 방향을 바꿀 때 보는 것들을 그대로 옮긴 것.

큰 그림(사용자 말): 정방향·역방향은 파도처럼 번갈아 잘 맞는다. 다음 카드를 맞히는 게 아니라 '지금 어느 쪽 물결인지, 곧 꺾이는지'를 읽는다.
기존 화살표(조합 % 가 100블록 평균에서 기준 % 만큼 벗어나면 전환)는 바탕(그날 튀는 정도의 기준선)으로 두고, 아래 규칙이 주가 된다.
사용자가 보는 조합 % 는 모바일 화면 시그널 옆 숫자 = 블록 기록의 combo_w (최근 20블록 가중).

방향 (side):
  ① 최근 n1(15)블록 정·역방향 성적 비교, 비슷하면 n2(25)블록까지. 최근 nr(5)블록은 두 번 센다(최근 위주).
  ② 25블록까지 비슷하면 가장 최근 5블록 승패를 본다.
  ③ 한쪽이 더 잘 맞고 + 조합 % 도 그쪽(정방향이면 50% 이상, 역방향이면 50% 이하) + 지금 방향이 틀리는 중(연패·잦은 실패) → 바꾼다.
  ④ 바꿀 쪽이 직전 1~2블록에서 실제로 맞았을 때만.
  ⑤ 빠른 길: 조합 % 가 jump_k(3)블록 사이 jump_d(15%p) 이상 튀면 성적을 기다리지 않고 그 방향으로.
  ⑥ 바꾼 뒤 hold(3)블록은 유지하고, 그 뒤로는 바꾼 블록부터의 결과만 본다(쉬는 동안에도 계속 계산).
     갑작스런 연패: 지금 방향이 sud_v(3)블록 연달아 틀리고(쏠리기 시작) 실제 sud_run(2)연패+ 중이며 조합 % 가 반대쪽이면 바꾼다.
     (처음엔 '바꾼 쪽이 곧바로 2번 틀리면 되돌림'(rev_n)이었으나 19:53 사용자 "꼭 2연패를 보고 바꿀 순 없어" → 기본은 끔)
  ⑦ 채굴기 교체 직후(같은 채굴기 기록이 swap_n(8)블록 미만)엔 조합 % 만으로: 45% 이하면 역방향, 55% 이상이면 정방향.
  ⑧ 파동 나이: 조합 % 가 55% 위(정방향 구간)/45% 아래(역방향 구간)로 간 지 20~60블록이면 문턱을 한 칸 낮추고(꺾일 때가 가까움),
     60블록을 넘기면 큰 흐름 — 먼저 내리지 않는다(문턱을 올림). 큰 흐름 반대편에서 지고 있으면 흐름 쪽으로 탄다.
쉼·신호 (after):
  ⑨ 퐁당: 최근 pong_win(60)블록에 4퐁당 이상이 pong_cnt(3)번 이상이면 '긴 퐁당 구간' → 퐁당이 3회 이상 이어지는 동안 쉼.
     연패 중(2연패+)이면 구간과 상관없이 퐁당 3회 이상 진행 중엔 끝날 때까지 쉼. (N퐁당 = 색이 N번 연달아 바뀜)
  ⑩ 조커: 조커 다음 카드가 전 회차(조커 바로 앞 카드)와 같은 색이었는지 계속 적어 두고, 최근 jk_n(5)번 중 jk_hi(4)번+ 같았으면 같은 색,
     jk_lo(1)번 이하면 다른 색으로 건다. 그 사이면 안 건드린다.

PR 은 색 블록만(조커는 다음 색 블록의 jk 로 붙음 — practice_engine2.prep / replay_lab2.load). 상태는 PR 을 앞에서부터 한 번 훑으며 만든다."""

C = ('RED', 'BLACK')
# [2027-01-01 19:53 사용자] "꼭 2연패를 보고 바꿀 순 없어" → 바꾼 뒤 2번 틀리면 되돌리던 것(rev_n)은 끔(0).
#   "갑자기 연패가 나오면 종합 정방향·역방향 OX 판에서 어느 쪽으로 쏠리기 시작했는지, 조합은 몇 % 인지 보고 바꾼 거야" → 갑작스런 연패 길(sud_*):
#   지금 방향이 최근 sud_v(3)블록 연달아 틀렸고(쏠리기 시작) 실제로도 sud_run(2)연패+ 중이며 조합 % 가 반대쪽(50% 기준)이면 바꾼다.
#   바꾼 뒤에는 바꾼 블록부터의 결과만 본다(그 전 기록이 새 방향을 다시 끌어내리지 않게) — 성적 비교는 min_h(6)블록 쌓인 뒤부터.
DEFAULTS = dict(n1=15, n2=25, nr=5, t15=3, t25=4, d5=3, lose_run=2, l6=4, jump_k=3, jump_d=0.15, hold=3, rev_n=0, rev_w=6,
                sud_v=3, sud_run=2, min_h=6,
                swap_n=8, swap_lo=0.45, swap_hi=0.55, wave_lo=20, wave_hi=60, pong_n=3, pong_long=4, pong_win=60, pong_cnt=3,
                jk_n=5, jk_hi=4, jk_lo=1, use_dir=True, use_pong=True, use_jk=True,
                # [2027-01-01 21:15 사용자 "내가 수동으로 똑같이 방향 바꿀 수도 있어야 해"] 손으로 바꾼 블록(man: {블록 번호: 역방향이냐})은 그 방향이 먼저다.
                #   규칙은 그 자리를 '바꾼 자리'로 보고 man_hold 블록은 건드리지 않은 뒤, 거기서부터의 결과로 다시 읽는다. 채굴기가 바뀌면 손으로 바꾼 것도 처음부터.
                man_hold=3,
                # [2027-01-01 21:51 사용자 "큰 그래프를 보면 결국 떨면서 내려갔다 떨면서 올라오잖아. 그 방향을 잘 잡아야 하고,
                #   계속 정방향이 이겼다면 슬슬 역방향이 나오겠다 — 이걸 빠르게 캐치해야 돼"] 실험 값(기본 0 = 안 씀):
                #   pk_age·pk_drop: 한쪽 구간(조합 55%↑/45%↓)이 pk_age 블록 넘게 이어진 뒤, 조합 % 가 그 구간의 꼭대기(바닥)에서 pk_drop 만큼 되돌아오면 반대쪽으로(꺾임을 빨리 잡기)
                #   tr_n·tr_d·tr_mode: 최근 tr_n 블록의 큰 기울기가 tr_d 이상이면 그쪽이 '큰 방향' — trig: 큰 방향과 반대로 가며 지는 중이면 큰 방향으로 · veto: 큰 방향을 거스르는 전환(성적 비교 길)은 안 함
                pk_age=0, pk_drop=0.10, tr_n=0, tr_d=0.12, tr_mode='trig',
                # [2027-01-01 22:10 사용자 "방금 다운된 게 아직 높은 구간에서 마음대로 바뀌었어"] 22:00:54 조합 82→66% 급락에 역방향으로 넘어가 7연패(−49.5C).
                #   빠른 길(조합 급변)이 '조합이 실제로 그쪽에 와 있는지'를 안 봤다 — 사용자 원래 말은 "화살표 표시가 나면서 조합이 튈 때".
                #   jump_side: any 예전대로(위치 안 봄) · half 급락은 조합 50% 이하·급등은 50% 이상일 때만 · avg 100블록 평균 아래/위일 때만
                #              · arrow 화살표 표시가 뜰 때만(100블록 평균에서 화살표 기준 % 이상 벗어남) · off 빠른 길 안 씀
                #   jump_lose: 지금 방향이 지는 중일 때만 / sud_side: 쏠리기 시작 길도 같은 위치 조건(half: 조합이 바꿀 쪽에 있어야 — 이미 그럼)
                #   → 기본을 half 로: 급락으로 역방향에 가려면 조합이 50% 아래로 내려와 있어야 하고, 급등으로 정방향에 가려면 50% 위여야 한다.
                #     (닷새 재현: any 7연패 29 · −1C / half 30 · −58C / avg 29 · −30C / arrow·off 32 · −166C — 합계는 비슷, 오늘 하루는 6번·−4C → 4번·+156C)
                jump_side='half', jump_lose=False, arrow_th=0.15,
                # [2027-01-01 22:18 사용자 "그래프의 좌우 벌어짐(높아지고 낮아지는 기울기와 폭)을 반영하는 거지?" → "응"(폭에 맞춰 기준을 움직이게 해서 돌려 보기)]
                #   실험 값(기본 0 = 안 씀): amp_n 블록 동안의 조합 % 폭(가장 높은 값 − 가장 낮은 값, 같은 채굴기 안)을 재서
                #   jump_f  : 빠른 길 기준을 15%p 고정 대신 '폭 × jump_f'(8~25%p 사이)로
                #   zone_f  : 정방향/역방향 구간 경계를 55/45 고정 대신 '50 ± 폭 × zone_f'(±3~12%p 사이)로 — 구간 나이·교체 직후 판단에 쓰임
                amp_n=0, jump_f=0.0, zone_f=0.0,
                # [2027-01-01 23:14 사용자 "내가 보는 조합 48~53 에서 그래프가 떨고 있으면 방향 잡기가 너무 애매하다. 이럴 땐 어떻게 할까"]
                #   실험 값(기본 0 = 안 씀): 같은 채굴기 안에서 최근 flat_n 블록의 조합 % (화면 숫자 = 반올림)가 전부 flat_lo~flat_hi 안이면 '떨림 구간'.
                #   flat_dir : hold 들어올 때 방향 그대로(규칙·화살표 전환을 안 함) · fwd 정방향만 · rev 역방향만 · d5 최근 5블록에 더 맞은 쪽 · anti 그 반대
                #   flat_rest: all 구간 동안 쉼 · lose 연패 중(2연패+)일 때만 쉼 · start 새로 시작하는 판만 쉼(타던 부스트는 이어감)
                #   flat_k   : 0 이면 flat_n 블록 전부, 아니면 flat_n 블록 중 flat_k 블록 이상이 범위 안 + 지금 값도 범위 안(가끔 튀어도 떨림으로 봄)
                #   [23:25 사용자 "근데 방향이 자동으로 계속 바뀔 거 아냐"] 실제로 21:47~23:25 방향 바뀜 15번 중 9번이 조합 45~56% 에서 났다(100블록당 12번 vs 밖 3번).
                #   flat_run : flat_dir='hold' 일 때, 실제 연패가 이 수 이상이면 그대로 두지 않고 평소 규칙대로 판단(0 = 끝까지 그대로)
                #   flat_hold: 떨림 구간에서는 바꾼 뒤 이 블록 수만큼은 다시 안 바꿈(평소 hold 3 대신 · 0 = 안 씀) — flat_dir 없이 단독으로 씀
                #   [23:29 사용자 "애매할 땐 그래프에 큰 그림을 봐서 전체적으론 오르는 추세면 정으로, 내리는 추세는 역으로 가자"]
                #   flat_dir='trend': 떨림 구간에서 최근 flat_tn 블록 조합 % 의 큰 기울기(직선으로 맞춘 처음→끝 움직임)가 +flat_td 이상이면 정방향,
                #                     −flat_td 이하면 역방향. 기울기가 그보다 작거나 자료가 모자라면(교체 직후) 평소 규칙대로.
                flat_n=0, flat_lo=48, flat_hi=53, flat_k=0, flat_dir='', flat_rest='', flat_run=0, flat_hold=0, flat_tn=60, flat_td=0.08, flat_tinv=False,
                # [2027-01-02 01:28 사용자 "연패 중에 뭔가 막는 게 있으면 다 꺼"] 01:14~01:21 다운에서 정방향이 맞은 블록을 '연패 중 3퐁당 진행' 대기로 쉬었다.
                #   pong_in_run=False 면 연속 실패 중(1번 이상)에는 퐁당 대기를 하지 않는다(긴 퐁당 구간 대기는 새로 시작하는 판에서만). 서버 옵션 pyo_pong_run 이 넘겨 준다.
                pong_in_run=True,   # flat_tinv: 추세의 반대쪽으로(비교용)
                # [2027-01-02 10:20~10:45 사용자 "연패는 방향이 바뀌는 순간인데, 그때를 어떻게 해야 쉴 수 있을까 — 방향잡기를 보다가 방향 잡히면 다시 들어가고"]
                #   꺾임 대기(기본 0 = 안 씀). tw_run: 이 데스크가 건 최근 tw_stable 번이 모두 같은 방향(쭉 가던 구간)인데 tw_run 번 연달아 실패하면 쉰다.
                #   복귀("조합 OX 최근 15회에 정에 패가 많았는데 갑자기 승이 올라오면서 45% 이상 올라가려는 반등 + 전체 그래프가 올라가는 그림이면 바꿨었어"):
                #     정방향 잡힘 = 정방향 결과 최근 15개 중 앞쪽(15 − tw_rn 개)에 패 tw_l15 개 이상 + 최근 tw_rn 개 중 tw_rw 개 이상 승
                #                  + 조합 tw_lvl% 이상 + 3블록 전보다 tw_rise%p 이상 오름 + 최근 5블록 평균이 그 앞 5블록 평균보다 높음. 역방향 잡힘은 거울 모양.
                #     잡힌 방향이 지금 방향과 같을 때 들어간다. ("48~53 사이가 제일 애매해") 조합이 tw_lo~tw_hi 안이면 잡혔다고 보지 않고 더 기다린다.
                #   tw_cap: 이 블록 수를 넘기면 그냥 복귀(0 = 잡힐 때까지). tw_swap: 이 블록 수째에도 안 잡히면 '분석기 교체 자리'로 기록만 남긴다
                #     ("대기가 너무 길 땐 분석기를 바꾸면 되지 않나" — 실제 교체는 아직 안 함).
                #   대입(12-31 23:05~01-02 10:10 서버 실제 신호 · 5연속+ / 7연속+): 안 쉼 어제 26 / 5 · 오늘 21 / 2 → 어제 8 / 2 · 오늘 7 / 0 (채굴은 어제 1/3 · 오늘 60%)
                tw_run=0, tw_stable=10, tw_l15=7, tw_rn=4, tw_rw=3, tw_lvl=45, tw_rise=3, tw_lo=48, tw_hi=53, tw_cap=0, tw_swap=40, tw_side=0,
                # [2027-01-02 11:43·11:45 사용자 "조커 나온 뒤는 건너뛰자 그냥"] jk_skip: 조커 바로 다음 블록은 걸지 않는다(조커 뒤 같은 색/다른 색 신호도 안 냄). 서버 옵션 pyo_jk_skip.
                #   (14일 실제 채굴: 조커 바로 다음 성공 139/255 = 54.5% · 최근 이틀 30/59 — 나아질 근거는 없지만 사용자 결정)
                jk_skip=False)


class State:
    def __init__(self, PR, opt=None):
        self.PR = PR
        self.o = dict(DEFAULTS, **(opt or {}))
        self.acts = [r.get('actual') for r in PR]
        self.ov = None            # None = 화살표(바탕) 그대로 · True = 역방향 · False = 정방향
        self.sw_i = None          # 규칙으로 바꾼 블록(되돌리기 판단용)
        self.sw_prev = None       # 바꾸기 전 방향
        self.last_sw = -10 ** 9   # 마지막으로 규칙이 방향을 바꾼(되돌린) 블록 — hold 용
        self.h0 = 0               # 성적을 세기 시작하는 블록(규칙으로 바꾼 자리부터 새로 센다)
        self.h0_rule = False      # h0 이 규칙 전환 때문인가(아니면 채굴기 교체·처음)
        self.bets = []            # 이 데스크가 실제로 건 판의 성공 여부(최근 것 뒤)
        self.trace = []           # (i, gid, 사건, 설명) — 지켜보기·손으로 바꾼 자리와 맞춰 보기용
        self.cur = []             # 블록마다 최종 방향(True=역방향)
        self.man = {int(k): bool(v) for k, v in (self.o.get('man') or {}).items()}   # 손으로 방향을 바꾼 블록 → 방향
        self.hold_until = -1      # 손으로 바꾼 뒤 이 블록 전까지는 규칙·화살표가 방향을 안 건드림
        self.man_left = 0         # [2027-01-02 14:31] 손으로 바꾼 뒤 '실제로 건 횟수'로 센 남은 유지 수(쉬는 블록은 안 닳음) · hold_until 은 이제 넉넉한 블록 한도
        self.hold_left_now = 0    # 이 블록을 정할 때 남아 있던 유지 수(화면·기록용)
        self.rest_why = None      # 이 블록의 규칙 쉼 이유(없으면 None)
        self.run_now = 0          # 계산기가 알려 주는 '이 블록 직전 연패 수'(실전 적용에서 퐁당 쉼 판단에 씀)
        self.sdirs = []           # 이 데스크가 실제로 건 판의 방향(최근 것 뒤) — 꺾임 대기의 '쭉 가던 구간' 판단용
        self.tw_on = False; self.tw_i0 = 0; self.tw_used = False; self.tw_at = {}   # 꺾임 대기: 쉬는 중 · 시작 블록 · 이번 연패에서 이미 봤나 · 블록별 쉼 이유
        # 파동: 조합 % 55% 위 = 정방향 구간, 45% 아래 = 역방향 구간, 그 사이는 직전 구간 유지
        # 폭: 최근 amp_n 블록(같은 채굴기 안) 조합 % 의 가장 높은 값 − 가장 낮은 값. 자료가 15블록 미만이면 None(고정 기준을 씀)
        self.amp = [None] * len(PR)
        an = int(self.o.get('amp_n') or 0)
        if an:
            win = []; ws = None
            for i, r in enumerate(PR):
                if r.get('since') != ws:
                    ws = r.get('since'); win = []
                if r.get('combo_w') is not None:
                    win.append(r['combo_w']); win = win[-an:]
                if len(win) >= 15:
                    self.amp[i] = max(win) - min(win)
        # 떨림 구간: 최근 flat_n 블록의 조합 % (반올림한 화면 숫자)가 전부 flat_lo~flat_hi 안
        self.flat = [False] * len(PR)
        fn = int(self.o.get('flat_n') or 0)
        if fn:
            flo, fhi = int(self.o['flat_lo']), int(self.o['flat_hi']); fk = int(self.o.get('flat_k') or 0)
            win = []; ws = None
            for i, r in enumerate(PR):
                if r.get('since') != ws:
                    ws = r.get('since'); win = []
                if r.get('combo_w') is None:
                    continue
                win.append(round(r['combo_w'] * 100)); win = win[-fn:]
                if fk:
                    self.flat[i] = len(win) >= fn and flo <= win[-1] <= fhi and sum(1 for x in win if flo <= x <= fhi) >= fk
                else:
                    self.flat[i] = len(win) >= fn and min(win) >= flo and max(win) <= fhi
        zf = float(self.o.get('zone_f') or 0)
        self.zone = [(0.45, 0.55)] * len(PR)      # 블록마다 (역방향 구간 경계, 정방향 구간 경계)
        if zf:
            self.zone = [((0.45, 0.55) if a is None else (0.5 - min(0.12, max(0.03, a * zf)), 0.5 + min(0.12, max(0.03, a * zf)))) for a in self.amp]
        self.phase = []; side = None; st = 0
        self.pext = []; ext = None   # 지금 구간에서 조합 % 가 가장 멀리 간 값(정방향 구간이면 꼭대기, 역방향 구간이면 바닥)
        for i, r in enumerate(PR):
            cw = r.get('combo_w')
            new = side
            if cw is not None:
                if cw >= self.zone[i][1]: new = False
                elif cw <= self.zone[i][0]: new = True
            if new != side:
                side = new; st = i; ext = cw
            elif cw is not None and side is not None:
                ext = cw if ext is None else (max(ext, cw) if side is False else min(ext, cw))
            self.phase.append((side, i - st))
            self.pext.append(ext)

    # ── 도우미 ──
    def _hist(self, i, n):
        """같은 채굴기(since) 안에서 i 이전, 정·역방향 신호가 둘 다 있던 블록의 '역방향이 맞았나' — 최근 것부터 n개."""
        out = []; since = self.PR[i].get('since')
        for j in range(i - 1, max(-1, i - 90, self.h0 - 1), -1):
            q = self.PR[j]
            if q.get('since') != since:
                break
            a, nm, rc = q.get('actual'), q.get('normal'), q.get('recv')
            if a in C and nm in C and rc in C and nm != rc:
                out.append((rc == a, j))
                if len(out) >= n:
                    break
        return out

    def _trend(self, i, n):
        """같은 채굴기 안에서 최근 n블록 조합 % 의 큰 기울기(직선으로 맞춘 처음→끝 움직임). 자료가 모자라면 None."""
        since = self.PR[i].get('since'); w = []
        for j in range(i, max(-1, i - n), -1):
            q = self.PR[j]
            if q.get('since') != since: break
            if q.get('combo_w') is not None: w.append(q['combo_w'])
        if len(w) < max(8, n * 2 // 3):
            return None
        w.reverse(); m = len(w); mx = (m - 1) / 2; my = sum(w) / m
        den = sum((k - mx) ** 2 for k in range(m))
        return (sum((k - mx) * (y - my) for k, y in enumerate(w)) / den) * (m - 1) if den else 0.0

    @staticmethod
    def _diff(h):
        return sum(1 if x else -1 for x, _ in h)   # 역방향이 맞은 수 − 정방향이 맞은 수

    def _note(self, i, ev, why):
        self.trace.append((i, self.PR[i].get('gid'), ev, why))

    # ── 방향 ──
    def side(self, i, base, age, run):
        """base: 화살표(바탕)가 정한 방향(True=역방향). 돌려줌: (최종 방향, 규칙이 덮어썼나)."""
        cur, ov = self._side_core(i, base, age, run)
        # [2027-01-02 11:27 사용자 "방향을 잡았다 기준이 뭐지? 왜 계속 멈추지"] 꺾임 대기 중 반등이 '반대 방향'으로 보이면 그 방향으로 바꿔서 들어간다.
        #   (사용자 원래 말: "…반등을 보이고 전체 그래프가 올라가는 그림이면 바꿨었어" — 처음엔 '지금 방향과 같은 쪽 반등'만 기다려서,
        #    역방향으로 쉬는 동안 정방향 반등이 와도 화살표·규칙이 넘어갈 때까지 계속 쉬었다: 11:18~11:27 25블록)
        if self.tw_on and self.o.get('tw_run') and self.o.get('use_dir') and self.hold_left_now <= 0:
            e = self._estab(i); c = self._cwp(i, self._bk(i))
            if e is not None and e != cur and not (self.o['tw_lo'] <= c <= self.o['tw_hi']):
                self._apply(i, e, base, cur, f"꺾임 대기 중 {'역' if e else '정'}방향 반등 · 조합 {round(c)}%")
                self.cur[-1] = e
                return e, True
        return cur, ov

    def _side_core(self, i, base, age, run):
        o = self.o
        if not o.get('use_dir'):
            self.cur.append(base); return base, False
        r = self.PR[i]
        if age == 0:                      # 채굴기 교체: 규칙 상태는 처음부터
            self.ov = None; self.sw_i = None; self.h0 = i; self.h0_rule = False; self.hold_until = -1; self.man_left = 0
        self.hold_left_now = 0
        if self.man:
            m = self.man.get(int(r.get('gid') or 0))
            if m is not None:             # 손으로 바꾼 블록: 그 방향 그대로, 여기서부터 새로 센다
                self.ov = m; self.sw_i = None; self.sw_prev = None
                self.last_sw = i; self.h0 = i; self.h0_rule = True
                # [2027-01-02 14:31 사용자 "나도"] 유지는 블록 수가 아니라 '실제로 건 횟수'로 센다 — 14:15 에 누른 뒤 장줄 대기 4블록 동안 한 번도 못 걸고 유지가 끝날 뻔함.
                #   (쉬는 블록은 안 닳음 · 그래도 한없이 묶이지 않게 man_cap(40)블록이 지나면 풀림)
                self.man_left = max(1, int(o.get('man_hold') or o['hold']))
                self.hold_until = i + max(self.man_left, int(o.get('man_cap') or 40))
                self.hold_left_now = self.man_left
                self._note(i, '손으로 역방향' if m else '손으로 정방향', f"버튼 · {self.man_left}번 걸 때까지 그대로 둠")
                self.cur.append(m); return m, True
        if self.man_left > 0 and i >= self.hold_until:
            self.man_left = 0
        self.hold_left_now = self.man_left
        if self.man_left > 0:             # 손으로 바꾼 직후: 화살표가 움직여도 그대로(실제로 man_hold 번 걸 때까지)
            cur = base if self.ov is None else self.ov
            self.cur.append(cur); return cur, self.ov is not None
        fd = o.get('flat_dir') if (self.flat[i] and age > 0) else ''
        if fd == 'hold' and o.get('flat_run') and run >= int(o['flat_run']):
            fd = ''                       # 연패가 길어지면 그대로 두지 않고 평소 규칙대로
        if fd == 'trend':                 # 큰 그림: 오르는 추세면 정방향, 내리는 추세면 역방향
            mv = self._trend(i, int(o.get('flat_tn') or 60)); td = float(o.get('flat_td') or 0.08)
            if mv is None or abs(mv) < td:
                fd = ''                   # 큰 그림이 안 보이면 평소 규칙대로
            else:
                tgt = (mv <= -td) != bool(o.get('flat_tinv'))
                prev = base if self.ov is None else self.ov
                if tgt != prev:
                    self._apply(i, tgt, base, prev, f"떨림 구간 · 큰 그림 {'내림 → 역' if tgt else '오름 → 정'}방향({int(o.get('flat_tn') or 60)}블록에 {round(mv * 100):+d}%p) · 조합 {round((r.get('combo_w') or 0) * 100)}%")
                self.ov = None if tgt == base else tgt
                self.cur.append(tgt); return tgt, True
        if fd:                            # 떨림 구간(실험): 방향을 따로 정함
            prev = self.cur[-1] if self.cur else base
            if fd == 'fwd': tgt = False
            elif fd == 'rev': tgt = True
            elif fd in ('d5', 'anti'):
                d = self._diff(self._hist(i, o['nr']))
                tgt = prev if d == 0 else ((d > 0) if fd == 'd5' else (d < 0))
            else: tgt = prev              # hold
            self.ov = None if tgt == base else tgt
            self.cur.append(tgt); return tgt, True
        if self.ov is not None and self.ov == base:
            self.ov = None; self.sw_i = None      # 화살표가 같은 쪽으로 따라옴
        cur = base if self.ov is None else self.ov
        H = self._hist(i, o['n2'])
        cw = r.get('combo_w')
        # 지금 방향이 틀리는 중인가: 실제 연패 · 그 방향의 가상 연패(쉬는 동안에도 셈) · 최근 6판 중 4번 실패
        vrun = 0
        for x, _ in H:
            if x == cur: break
            vrun += 1
        last6 = self.bets[-6:]
        losing = run >= o['lose_run'] or vrun >= o['lose_run'] or (len(last6) >= 6 and last6.count(False) >= o['l6'])
        want = None; why = ''
        # ⑥ 되돌리기: 바꾼 쪽이 곧바로 연달아 틀림
        if self.sw_i is not None and o['rev_n']:
            after = [x == cur for x, j in H if j >= self.sw_i]            # 최근 것부터
            if len(after) <= o['rev_w'] and len(after) >= o['rev_n'] and not any(after[:o['rev_n']]):
                want = self.sw_prev; why = f"되돌림(바꾼 뒤 {o['rev_n']}번 연달아 틀림)"
                self._apply(i, want, base, cur, why, revert=True)
                cur = base if self.ov is None else self.ov
                self.cur.append(cur); return cur, self.ov is not None
            if len(after) > o['rev_w']:
                self.sw_i = None
        hold = (i - self.last_sw) < o['hold']
        if o.get('flat_hold') and self.flat[i]:
            hold = (i - self.last_sw) < int(o['flat_hold'])
        # ⑤ 빠른 길: 조합 % 급변
        if want is None and cw is not None:
            pv = None; since = r.get('since')
            j = i - o['jump_k']
            if j >= 0 and self.PR[j].get('since') == since:
                pv = self.PR[j].get('combo_w')
            if pv is not None and o.get('jump_side') != 'off' and (losing or not o.get('jump_lose')):
                mv = cw - pv
                jd = o['jump_d']
                if o.get('jump_f') and self.amp[i] is not None:
                    jd = min(0.25, max(0.08, self.amp[i] * o['jump_f']))     # 폭이 작은 날엔 작은 움직임도, 큰 날엔 큰 움직임만
                js = o.get('jump_side') or 'any'; c1 = r.get('combo_100r')
                def _ok(to_recv):
                    # 조합이 실제로 그쪽에 와 있나 (역방향으로 가려면 조합이 낮은 쪽, 정방향으로 가려면 높은 쪽)
                    if js == 'half': return (cw <= 0.50) if to_recv else (cw >= 0.50)
                    if js == 'avg': return c1 is None or ((cw <= c1) if to_recv else (cw >= c1))
                    if js == 'arrow': return c1 is not None and (((c1 - cw) >= o['arrow_th']) if to_recv else ((cw - c1) >= o['arrow_th']))
                    return True
                if mv >= jd and _ok(False): want, why = False, f"조합 급등({round(pv * 100)}→{round(cw * 100)}%)"
                elif mv <= -jd and _ok(True): want, why = True, f"조합 급락({round(pv * 100)}→{round(cw * 100)}%)"
        if want is None and o['sud_v'] and vrun >= o['sud_v'] and run >= o['sud_run'] and cw is not None:
            # 갑작스런 연패: 지금 방향이 연달아 틀리기 시작(쏠림 시작) + 조합 % 가 반대쪽
            tgt = not cur
            if (cw <= 0.50) if tgt else (cw >= 0.50):
                want, why = tgt, f"연패 중 {'역' if tgt else '정'}방향으로 쏠리기 시작({vrun}블록 연달아) · 조합 {round(cw * 100)}%"
        big = None
        if o.get('tr_n') and cw is not None:
            mv30 = self._trend(i, int(o['tr_n']))
            if mv30 is not None:
                big = True if mv30 <= -o['tr_d'] else (False if mv30 >= o['tr_d'] else None)   # 조합이 내려가는 중 = 역방향이 큰 방향
                if want is None and o.get('tr_mode') == 'trig' and big is not None and cur != big and losing:
                    want, why = big, f"큰 방향({'내림 → 역' if big else '오름 → 정'}방향 · {int(o['tr_n'])}블록에 {round(mv30 * 100):+d}%p)"
        if want is None and o.get('pk_age') and cw is not None:
            ph0, page0 = self.phase[i]; ext0 = self.pext[i]
            if ph0 is not None and ext0 is not None and page0 >= o['pk_age'] and cur == ph0 and abs(ext0 - cw) >= o['pk_drop']:
                want, why = (not ph0), f"{'역' if ph0 else '정'}방향 구간 {page0}블록째 꺾임(조합 {round(ext0 * 100)}→{round(cw * 100)}%)"
        if want is None and len(H) < o['swap_n'] and not self.h0_rule:
            # ⑦ 교체 직후: 조합 % 만으로
            if cw is not None:
                zlo, zhi = (self.zone[i] if o.get('zone_f') else (o['swap_lo'], o['swap_hi']))
                if cw <= zlo: want, why = True, f"교체 직후 조합 {round(cw * 100)}%"
                elif cw >= zhi: want, why = False, f"교체 직후 조합 {round(cw * 100)}%"
        elif want is None and len(H) >= o['min_h']:
            ph, page = self.phase[i]
            t15, t25 = o['t15'], o['t25']
            if ph is not None and o['wave_lo'] <= page < o['wave_hi']:
                t15, t25 = t15 - 1, t25 - 1
            elif ph is not None and page >= o['wave_hi']:
                t15, t25 = t15 + 1, t25 + 2
                if cur != ph and losing:
                    want, why = ph, f"큰 흐름({page}블록째) 쪽으로"
            if want is None:
                d5 = self._diff(H[:o['nr']])
                s15 = self._diff(H[:o['n1']]) + d5
                s25 = self._diff(H[:o['n2']]) + d5
                cand = None; sim = False
                if s15 >= t15: cand = True
                elif s15 <= -t15: cand = False
                elif len(H) >= 20 and s25 >= t25: cand = True
                elif len(H) >= 20 and s25 <= -t25: cand = False
                else:
                    sim = True
                    if d5 >= o['d5']: cand = True
                    elif d5 <= -o['d5']: cand = False
                if cand is not None and cand != cur and losing and not (o.get('tr_mode') == 'veto' and big is not None and cand != big):
                    ok_combo = sim or cw is None or (cw <= 0.50 if cand else cw >= 0.50)
                    ok_recent = any(x == cand for x, _ in H[:2])
                    if ok_combo and ok_recent:
                        want = cand
                        why = (f"최근 5블록 {'역' if cand else '정'}방향 우세(비슷한 구간)" if sim else
                               f"{'역' if cand else '정'}방향 우세(15블록 {s15:+d} · 25블록 {s25:+d})") + (f" · 조합 {round(cw * 100)}%" if cw is not None else '')
        if want is not None and want != cur and not hold:
            self._apply(i, want, base, cur, why)
            cur = base if self.ov is None else self.ov
        self.cur.append(cur)
        return cur, self.ov is not None

    def _apply(self, i, want, base, cur, why, revert=False):
        self.ov = None if want == base else want
        self.last_sw = i
        if revert:
            self.sw_i = None; self.sw_prev = None
        else:
            self.sw_i = i; self.sw_prev = cur
        self.h0 = i; self.h0_rule = True          # 바꾼 블록부터 새로 센다
        self._note(i, '역방향으로' if want else '정방향으로', why)

    # ── 퐁당·조커 ──
    def _alt(self, i):
        """i 직전까지 색이 연달아 바뀐 횟수(N퐁당)."""
        a = self.acts; k = 0
        while i - 2 - k >= 0 and a[i - 1 - k] != a[i - 2 - k]:
            k += 1
        return k

    def _long_pong(self, i):
        """최근 pong_win 블록에 pong_long 퐁당 이상이 pong_cnt 번 이상 나왔나(긴 퐁당 구간)."""
        o = self.o; a = self.acts[max(0, i - o['pong_win']):i]
        cnt = 0; k = 0
        for j in range(1, len(a)):
            if a[j] != a[j - 1]:
                k += 1
            else:
                if k >= o['pong_long']: cnt += 1
                k = 0
        if k >= o['pong_long']: cnt += 1
        return cnt >= o['pong_cnt']

    def _bk(self, i):
        """i 블록이 '다시 계산한 과거'(back)를 넘겨받은 새 분석기 묶음에 속하면 그 과거를 돌려준다(실전에서만 넘어옴)."""
        bk = self.o.get('back')
        return bk if (bk and int(self.PR[i].get('since') or 0) == int(bk.get('since') or -1)) else None

    def _cwp(self, j, bk=None):
        if bk:
            g = int(self.PR[j].get('gid') or 0)
            if g < bk['since'] and g in bk['cw']:
                return bk['cw'][g] * 100          # 교체 전 블록: 새 분석기였다면 그때 화면에 떴을 조합 %
        c = self.PR[j].get('combo_w')
        return 50.0 if c is None else c * 100

    def _estab(self, i):
        """방향이 잡혔나: False 정방향 잡힘 · True 역방향 잡힘 · None 아직. (i 블록 신호를 내기 직전 — i 의 결과는 안 씀)"""
        o = self.o; past = []; bk = self._bk(i)
        for j in range(max(0, i - 40), i):
            q = self.PR[j]
            if bk and int(q.get('gid') or 0) < bk['since']:
                v = bk['nm'].get(int(q.get('gid') or 0))   # 교체 전 블록: 새 분석기의 정방향 종합이 맞았나(다시 계산한 과거)
                if v in ('O', 'X'):
                    past.append(v == 'O')
            elif q.get('normal') in C and q.get('actual') in C:
                past.append(q['normal'] == q['actual'])
        if len(past) < 15:
            return None
        rn = int(o['tw_rn']); l15 = past[-15:]; rec = l15[-rn:]; early = l15[:15 - rn]
        c = self._cwp(i, bk); c3 = self._cwp(max(0, i - 3), bk)
        a = sum(self._cwp(j, bk) for j in range(max(0, i - 4), i + 1)) / 5
        b = sum(self._cwp(j, bk) for j in range(max(0, i - 9), max(1, i - 4))) / 5
        if early.count(False) >= o['tw_l15'] and sum(rec) >= o['tw_rw'] and c >= o['tw_lvl'] and c - c3 >= o['tw_rise'] and a > b:
            return False
        if early.count(True) >= o['tw_l15'] and rec.count(False) >= o['tw_rw'] and c <= 100 - o['tw_lvl'] and c3 - c >= o['tw_rise'] and a < b:
            return True
        # [2027-01-02 11:33] 반등 '순간'을 놓친 뒤(그때 조합이 48~53% 였거나 방향이 아직 안 넘어옴)에도 계속 쉬던 문제:
        #   조합이 이미 한쪽에 와 있고(tw_side% 이상 / 100−tw_side% 이하) 그 방향의 최근 tw_rn 개 중 tw_rw 개 이상이 맞으면 잡힌 것으로 본다(0 = 안 씀).
        sd = float(o.get('tw_side') or 0)
        if sd and c >= sd and sum(rec) >= o['tw_rw']:
            return False
        if sd and c <= 100 - sd and rec.count(False) >= o['tw_rw']:
            return True
        return None

    def _turn_step(self, i, run):
        """꺾임 대기 한 블록 진행(블록마다 한 번 · after 에서 부름). 쉬어야 하면 이유를 tw_at[i] 에 적는다."""
        o = self.o; k = int(o.get('tw_run') or 0)
        if not k or not self.cur:
            return
        cur = self.cur[-1]
        if run == 0:
            self.tw_used = False
        if self.tw_on:
            n = i - self.tw_i0; e = self._estab(i); c = self._cwp(i, self._bk(i))
            if e is not None and e == cur and not (o['tw_lo'] <= c <= o['tw_hi']):
                self.tw_on = False
                self._note(i, '꺾임 대기 끝', f"{'역' if e else '정'}방향 잡힘(반등) · 조합 {round(c)}% · {n}블록 쉼")
            elif o.get('tw_cap') and n >= int(o['tw_cap']):
                self.tw_on = False
                self._note(i, '꺾임 대기 끝', f"{n}블록 지나 그냥 복귀")
            else:
                if o.get('tw_swap') and n == int(o['tw_swap']):
                    self._note(i, '교체 자리', f"{n}블록째 방향이 안 잡힘 — 분석기를 바꿔 볼 자리")
                self.tw_at[i] = f"꺾임 대기 · 방향 잡힐 때까지 ({n + 1}블록째)"
            return
        if run >= k and not self.tw_used:
            self.tw_used = True               # 이번 연패에서는 한 번만 본다(쭉 가던 구간이 아니면 그대로 감)
            st = int(o['tw_stable']); s = self.sdirs
            if len(s) >= st and all(x == cur for x in s[-st:]):
                self.tw_on = True; self.tw_i0 = i
                self._note(i, '꺾임 대기', f"{'역' if cur else '정'}방향으로 쭉 가다 {run}번 연달아 실패 · 조합 {round(self._cwp(i))}%")
                self.tw_at[i] = '꺾임 대기 · 방향 잡힐 때까지 (1블록째)'

    def peek(self, i, run):
        """이 블록에서 퐁당 쉼·조커 신호가 걸리는지만 본다(상태·기록은 안 건드림). 돌려줌: (쉼 이유 또는 None, 조커 색 또는 None, (조커 사건, 설명))."""
        o = self.o; r = self.PR[i]; rest = None; jk = None; jkw = ('', '')
        if o.get('use_pong'):
            alt = self._alt(i)
            if alt >= o['pong_n'] and (o.get('pong_in_run', True) or run < 1):
                if run >= o['lose_run']:
                    rest = f'연패 중 {alt}퐁당 진행'
                elif self._long_pong(i):
                    rest = f'긴 퐁당 구간 · {alt}퐁당 진행'
        fr = o.get('flat_rest') if self.flat[i] else ''
        if fr and not rest and (fr == 'all' or (fr == 'lose' and run >= o['lose_run']) or (fr == 'start' and run == 0)):
            rest = f"조합 떨림 구간({o['flat_lo']}~{o['flat_hi']}%)"
        if o.get('use_jk') and int(r.get('jk') or 0) >= 1 and i >= 1:
            same = []
            for j in range(i - 1, 0, -1):
                if int(self.PR[j].get('jk') or 0) >= 1:
                    same.append(self.acts[j] == self.acts[j - 1])
                    if len(same) >= o['jk_n']: break
            if len(same) >= o['jk_n']:
                n = sum(same); prev = self.acts[i - 1]
                if n >= o['jk_hi']:
                    jk = prev; jkw = ('조커 뒤 같은 색', f"최근 {o['jk_n']}번 중 {n}번 같은 색")
                elif n <= o['jk_lo']:
                    jk = 'BLACK' if prev == 'RED' else 'RED'; jkw = ('조커 뒤 다른 색', f"최근 {o['jk_n']}번 중 {n}번만 같은 색")
        if o.get('jk_skip') and int(r.get('jk') or 0) >= 1:
            return (self.tw_at.get(i) or '조커 뒤 건너뜀'), None, ('', '')
        tw = self.tw_at.get(i)
        if tw:                            # 꺾임 대기 중에는 조커 신호로도 들어가지 않는다
            return tw, None, ('', '')
        return rest, jk, jkw

    def after(self, i, p, run):
        """방향·구간 신호가 정해진 뒤: 퐁당 쉼 → 조커 신호(우선). 돌려줌: 신호."""
        self._turn_step(i, run)
        rest, jk, jkw = self.peek(i, run)
        self.rest_why = rest
        if rest and p:
            p = None
            if not str(rest).startswith(('꺾임', '조커 뒤')): self._note(i, '쉼', rest)
        if jk:
            p = jk; self._note(i, jkw[0], jkw[1])
        return p

    def bet(self, won):
        self.bets.append(bool(won)); self.bets = self.bets[-12:]
        if self.man_left > 0:
            self.man_left -= 1
        if self.cur:
            self.sdirs.append(self.cur[-1]); self.sdirs = self.sdirs[-40:]
