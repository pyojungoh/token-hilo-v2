"""[2027-01-02 18:25~18:50 사용자(표마왕) "그래프 버튼을 메인에 만들고 지금 내 규칙을 넣어서 진행을 해봐야겠는데 … 만들어"]
그래프 규칙: 조합 그래프의 세 선으로 방향과 들어갈 자리를 정한다.
  민트 선 = 조합 %(최근 20블록 가중, combo_w) · 회색 선 = 조합 100블록 평균(combo_100r) · 분홍 선 = 전체 %(채굴기 전부, ana_w)

사용자가 손으로 하던 판단을 옮긴 것(대화 18:25~18:50):
  1. 조합이 회색 선 위면 정방향, 아래면 역방향. 차이가 0% 면 안 건다.
  2. 회색 선을 넘으면 방향은 바로 바꾸되 들어가지 않고 본다 — 차이가 enter %p 이상인 블록이 hold 번 이어지면 들어간다
     ("2~3프로 때 보고 들어간 것 같아" · 한 블록만 뾰족하게 넘었다 돌아오는 자리는 거른다).
     조합과 분홍 선이 near %p 안으로 붙어 있는 동안에는 기준이 near_enter %p ("보라색과 겹쳐서 저기가 제일 애매했었어").
  3. 분리: 붙어 있던(near %p 안) 조합과 분홍 선이 split %p 이상 벌어지면, 회색 선을 아직 못 넘었어도 벌어진 쪽으로 바로 들어간다
     ("분리가 되면서 민트 선이 더 위에 오자마자 정방향으로, 회색 선보다 밑에 있어도 들어갔어").
     그렇게 들어간 뒤 조합이 분홍 선 쪽으로 도로 돌아오면(분리가 풀리면) 회색 선 쪽 방향으로 돌아간다.
     [2027-01-02 20:36~20:38 사용자 "50% 위에서 놀고 있는데 … 정방향 쪽이니까 정으로 한 번은 끊을 수가 있을 텐데 여기서 역방향을 타버리면 안 되지" → "수정해줘"]
       회색 선이 먼저다: 조합이 회색 선에서 split_gray %p 넘게 떨어져 있으면 분리 신호가 떠도 회색 선 반대편으로는 안 뒤집는다(20:32 조합 51 · 회색 47 · 전체 56 → 역방향 4번 연속 실패).
       분리로 반대편에 들어가 있다가 조합이 회색 선에서 split_gray %p 넘게 다시 멀어지면 바로 회색 선 쪽 방향으로 돌아간다.
  4. 꼬임: 조합이 회색 선·분홍 선 둘 다에 tangle %p 안으로 붙어 있으면 안 건다 ("3선이 꼬여 있잖아. 이럴 때가 제일 애매해. 안 들어가").
  손으로 방향을 바꾼 블록은 그 방향이 먼저다 — man_hold 번 걸 때까지(길어도 man_cap 블록) 그대로 두고, 그 뒤 다시 규칙이 읽는다.

판단에는 그 블록의 신호가 나갈 때 화면에 보이던 값만 쓴다(그 블록의 결과는 안 씀). 상태는 블록 기록을 처음부터 다시 훑어 만든다(따로 기억해 두는 것 없음).
숫자는 전부 옵션(서버 rules.py 의 graph_*). 0 을 주면 그 항목은 끈다(split·tangle)."""

DEFAULTS = dict(enter=2.0, hold=2, near=3.0, near_enter=5.0, split=3.0, split_gray=3.0, look=5, tangle=3.0, band=5.0, lead=0.0, man_hold=3, man_cap=40)


def _f(v):
    try:
        return None if v is None else float(v)
    except (TypeError, ValueError):
        return None


class State:
    """블록을 오래된 것부터 하나씩 step() 에 넣는다. 걸린 블록은 bet() 으로 알려 준다(손으로 바꾼 방향을 '몇 번 걸 때까지' 세는 데 씀)."""

    def __init__(self, opt=None, man=None):
        o = dict(DEFAULTS); o.update({k: v for k, v in (opt or {}).items() if v is not None})
        self.o = o
        self.man = {int(k): bool(v) for k, v in (man or {}).items()}
        self.cur = 0            # 1 정방향 · -1 역방향 · 0 아직 없음
        self.armed = False      # 들어가도 되는 상태인가(선을 넘은 뒤 확인이 끝났나)
        self.ok = 0             # 확인 기준을 넘긴 블록이 몇 번 이어졌나
        self.by_split = False   # 분리 신호로 회색 선 반대편에 들어가 있는 중인가
        self.gps = []           # 최근 블록들의 (조합 − 분홍 선) %p
        self.man_left = 0; self.man_until = -1; self.i = -1
        self.last = None        # 마지막 step 결과

    def bet(self):
        if self.man_left > 0:
            self.man_left -= 1

    def step(self, gid, cw, c1, aw=None):
        """돌려줌(dict): recv 방향(True=역방향 · None=아직 못 정함) · bet 이 블록에 들어가나 · why 설명 · kind 쉰 이유 종류 · df · gp"""
        o = self.o; self.i += 1
        cw, c1, aw = _f(cw), _f(c1), _f(aw)
        if cw is None or c1 is None:
            self.last = {'recv': (self.cur < 0) if self.cur else None, 'bet': False, 'why': '조합 값이 아직 없음', 'kind': 'none', 'df': None, 'gp': None}
            return self.last
        df = round((cw - c1) * 100, 1)
        gp = None if aw is None else round((cw - aw) * 100, 1)
        s = 1 if df > 0 else -1 if df < 0 else 0
        near = float(o['near']); look = int(o['look'])
        was_near = gp is not None and any(g is not None and abs(g) < near for g in self.gps[-look:])
        self.gps.append(gp); self.gps = self.gps[-(look + 2):]
        tag = f"조합 {cw * 100:.0f} · 회색선 {c1 * 100:.0f} · {df:+g}" + ('' if aw is None else f" · 전체 {aw * 100:.0f}")

        def res(bet, why, kind=''):
            self.last = {'recv': (self.cur < 0) if self.cur else None, 'bet': bool(bet and self.cur), 'why': why, 'kind': kind, 'df': df, 'gp': gp}
            return self.last

        # 손으로 바꾼 블록: 그 방향으로, man_hold 번 걸 때까지(길어도 man_cap 블록)
        try:
            g = int(gid or 0)
        except (TypeError, ValueError):
            g = 0
        if g in self.man:
            self.cur = -1 if self.man[g] else 1
            self.armed = True; self.by_split = False; self.ok = 0
            self.man_left = max(1, int(o['man_hold'])); self.man_until = self.i + max(self.man_left, int(o['man_cap']))
        if self.man_left > 0 and self.i >= self.man_until:
            self.man_left = 0
        if self.man_left > 0:
            return res(True, f"손으로 바꿈 · {self.man_left}번 더 걸 때까지 유지 ({tag})", 'man')

        split = float(o['split'] or 0)
        P = 0
        if split > 0 and gp is not None and abs(gp) >= split and was_near:
            P = 1 if gp > 0 else -1
        sg = float(o.get('split_gray') or 0)
        if P and s and P != s and sg > 0 and abs(df) > sg + 1e-9:
            P = 0                                           # 회색 선에서 멀리 있음 → 분리 신호로 반대편에 안 간다
        note = ''
        if self.cur == 0:
            if s == 0:
                return res(False, f"조합이 회색 선과 같음 — 안 검 ({tag})", 'zero')
            self.cur = s; self.armed = True
        if P and P != self.cur:
            self.cur = P; self.armed = True; self.by_split = (s != P); self.ok = 0
            note = '전체 선에서 ' + ('위로' if P > 0 else '아래로') + ' 분리'
        elif P and not self.armed:
            self.armed = True; self.ok = 0                  # 선을 넘고 확인을 기다리던 중에 같은 쪽으로 분리됨 → 바로 들어감
            note = '전체 선에서 ' + ('위로' if P > 0 else '아래로') + ' 분리'
        elif self.by_split:
            if s == self.cur:
                self.by_split = False                      # 회색 선도 같은 쪽이 됨 → 보통 상태
            elif gp is None or gp * self.cur <= 0 or (sg > 0 and abs(df) > sg + 1e-9):
                far = not (gp is None or gp * self.cur <= 0)
                self.by_split = False                      # 분리가 풀림(또는 조합이 회색 선에서 다시 멀어짐) → 회색 선 쪽 방향으로 돌아감(그쪽은 가던 방향이라 확인 없이)
                if s:
                    self.cur = s; self.armed = True
                note = '회색 선에서 다시 멀어져 회색 선 쪽으로' if far else '분리가 풀려 회색 선 쪽으로'
        elif s and s != self.cur:
            self.cur = s; self.armed = False; self.ok = 0   # 회색 선을 넘음 → 방향만 바꾸고 확인 대기
            # lead(기본 0 = 안 씀): 넘는 순간 전체 선이 새 방향 쪽으로 lead %p 이상 앞서 있으면(조합을 그쪽으로 끌고 가는 자리) 확인 없이 바로 들어간다
            #   [2027-01-02 19:03 사용자 "역방향으로 바꿨어 — OX 가 패가 나오기 시작했고 회색 선을 뚫었어" · 조합 48 · 회색 52 · 전체 42]
            ld = float(o.get('lead') or 0)
            if ld > 0 and gp is not None and gp * s <= -ld:
                self.armed = True
                note = '회색 선을 넘음 · 전체 선이 ' + ('위에서' if s > 0 else '아래에서') + ' 끌고 감'
        if s == 0 and not self.by_split:
            return res(False, f"차이 0% — 안 검 ({tag})", 'zero')
        d = '역방향' if self.cur < 0 else '정방향'
        if not self.armed:
            tight = gp is not None and abs(gp) <= near
            th = float(o['near_enter']) if tight else float(o['enter'])
            self.ok = self.ok + 1 if abs(df) >= th else 0
            need = max(1, int(o['hold']))
            if self.ok >= need:
                self.armed = True
                note = f"선을 넘어 {th:g}%p 이상 {need}블록 이어짐"
            else:
                return res(False, f"회색 선을 넘음({d}) · " + ('전체 선과 붙어 있어 ' if tight else '') + f"{th:g}%p 이상 {need}블록 이어지면 들어감 · 지금 {self.ok}블록 ({tag})", 'wait')
        # [2027-01-02 20:07~20:10 사용자 "여기서 중요한 거는 50% 선 안에서 이렇게 꼬이는 상황 — 정인지 역인지 알 수가 없는 상황이잖아" → "괜찮은 것 같아"]
        #   세 선(조합·회색 선·전체)이 모두 50 ± band 띠(기본 45~55) 안에 모여 있으면 안 건다 — 분리 신호가 떠도. 조합이 띠 밖으로 나가면 위 규칙대로 그 방향.
        bd = float(o.get('band') or 0)
        if bd > 0 and all(v is not None and abs(v * 100 - 50) <= bd + 1e-9 for v in (cw, c1)) and (aw is None or abs(aw * 100 - 50) <= bd + 1e-9):
            return res(False, f"세 선이 50 근처({50 - bd:g}~{50 + bd:g})에 모여 있음 — 방향을 알 수 없어 안 검 ({tag})", 'band')
        tg = float(o['tangle'] or 0)
        if tg > 0 and gp is not None and abs(df) <= tg and abs(gp) <= tg:
            return res(False, f"세 선이 꼬임(±{tg:g}%p) — 안 검 ({tag})", 'tangle')
        return res(True, (note + ' · ' if note else '') + f"{d} ({tag})", 'split' if self.by_split else '')


def replay(rows, opt=None, man=None, back=None):
    """rows(오래된 것 → 지금): gid · combo_w · combo_100r · ana_w · mode · pick(그 블록에 실제로 나간 신호 — 손으로 바꾼 방향의 '걸린 횟수'를 세는 데 씀).
    back: {gid: (조합 %, 100블록 평균)} — 채굴기 교체 전 블록을 '지금 채굴기였다면' 값으로 바꿔 읽는다(그래프와 같은 기준).
    돌려줌: (State, 블록마다의 결과 목록)."""
    st = State(opt, man); out = []
    for r in rows:
        try:
            g = int(r.get('gid') or 0)
        except (TypeError, ValueError):
            g = 0
        if (r.get('mode') or 'normal') != 'normal':
            out.append(None); continue
        cw, c1 = r.get('combo_w'), r.get('combo_100r')
        b = (back or {}).get(g)
        if b and b[0] is not None:
            cw, c1 = b[0], (b[1] if b[1] is not None else c1)
        d = st.step(g, cw, c1, r.get('ana_w'))
        out.append(d)
        if d['bet'] and r.get('pick') in ('RED', 'BLACK'):
            st.bet()
    return st, out
