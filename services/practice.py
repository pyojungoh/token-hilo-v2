"""[사용자 요청 2026-12-28] 연습 모드 — 실제 채굴하는 것처럼 돌리되 돈은 안 거는 서버 쪽 '연습 데스크'.

- 서버 신호(pick)가 나온 블록마다, 봇과 같은 규칙으로 가상 금액을 걸고 결과(actual)로 잔고를 움직인다.
  · 조커는 실패로 셈(봇과 동일) · 성공은 건 돈의 97% 이익 · 실패면 다음 단계
  · 금액표 끝까지 실패하거나 잔고가 다음 금액보다 적으면 '다운' 1회로 세고 0단계부터 다시 (연습이라 멈추지 않고 이어감)
- 서버가 쉬는 블록(마틴 쉼·엇박자 쉼·시간 쉼 등, pick 없음)은 건너뛴다 → 서버 설정을 그대로 따라감.
- 데스크는 여러 개 둘 수 있다(이름별). 기본 데스크 '연습' 은 시작 100C · 집 금액표.
- 실제 기록(bet_log)·재현·답안지와는 완전히 분리 (data/practice.json, data/practice_rows.jsonl).
"""
import json
import os
import re
import threading
import time
from collections import deque
from datetime import datetime, timedelta, timezone

from config import DATA_DIR
from services import practice_engine as engine
from services import practice_engine2 as engine2

_KST = timezone(timedelta(hours=9))
STATE_FILE = os.path.join(DATA_DIR, 'practice.json')
ROWS_FILE = os.path.join(DATA_DIR, 'practice_rows.jsonl')
PLANS = {
    'home': [0.5, 1, 1.75, 3.5, 6, 10, 15, 37.75, 37.75],     # 집 표 113.25C
    'office': [0.5, 1, 2, 4, 7, 12, 20, 30, 50],              # 사무실 표 126.5C
    'bot': [0.5, 1, 2, 4, 8, 14, 20, 40],                     # [2026-12-31] 봇의 실제 금액표 8단계 89.5C — 고정 설정 데스크는 이 표로
}
WIN_RATE = 0.97
_lock = threading.Lock()
_desks = None   # name -> desk dict
_KEEP_ROWS = 60
# [2027-01-02 16:20 사용자 "rb 에 조합 차이가 정확히 몇 프로였는지, 해당 픽이 걸릴 때가 몇이었는지도 OX 누르면 나오게"]
#   지금 처리 중인 블록의 조합 %(cw) · 회색 선 = 조합 100블록 평균(c1) · 전체 %(aw). 색(RB) 데스크의 건 판·쉰 판 기록에 같이 적는다(표시용 — 계산엔 안 씀).
_mix_now = {}


def _mix_of(snap):
    out = {}
    for k, src in (('cw', 'combo_w'), ('c1', 'combo_100r'), ('aw', 'ana_w')):
        try:
            if snap.get(src) is not None:
                out[k] = round(float(snap[src]), 3)
        except (TypeError, ValueError):
            pass
    return out
_rows = deque(maxlen=max(engine.WINDOW, engine2.WINDOW) + 120)   # 조커 블록도 들어가므로 넉넉히   # [3단계] 프로필 데스크 계산용 최근 블록 기록
_rows_loaded = False


def _load_rows():
    """서버가 켜진 뒤 처음엔 지난 블록 기록을 파일에서 채운다 (프로필 데스크가 바로 계산할 수 있게)."""
    global _rows_loaded
    if _rows_loaded:
        return
    _rows_loaded = True
    try:
        from services.prediction.pattern_log import ROUNDS_FILE
        with open(ROUNDS_FILE, encoding='utf-8') as f:
            tail = deque(f, maxlen=max(engine.WINDOW, engine2.WINDOW) + 120)
        for line in tail:
            try:
                _rows.append(json.loads(line))
            except ValueError:
                pass
    except Exception:
        pass


def _server_cfg():
    try:
        from services.prediction import rules, receiver
        rl = dict(rules.get())
        for k in ('arrow_pct', 'martin_rest_k', 'martin_rest_win', 'martin_rest_n', 'line_guard_k', 'c_warmup_norm_n', 'c_warmup_n',
                  'long_line_k', 'long_line_after', 'whip_n', 'whip_k', 'whip_cold_n', 'whip_cold_k', 'short_zone_n', 'short_zone_k', 'short_zone_mode'):
            try:
                rl[k] = rules.num(k)
            except Exception:
                pass
        recv_on = bool((receiver.get() or {}).get('on'))
        return engine.base_cfg(rl, recv_on)
    except Exception:
        return engine.base_cfg({}, False)


def _server_cfg2():
    """[2026-12-31] 계산기 2용 서버 설정 (교차 구간 쉼·1등 연패 대기까지) — replay_lab2.current_settings 와 같음."""
    try:
        from services.prediction import rules, receiver
        rl = dict(rules.get())
        for k in rules.NUM_SPEC:
            try:
                rl[k] = rules.num(k)
            except Exception:
                pass
        return engine2.base_cfg(rl, bool((receiver.get() or {}).get('on')))
    except Exception:
        return engine2.base_cfg({}, False)


def _today():
    return datetime.now(_KST).strftime('%Y-%m-%d')


def _plan(spec):
    if isinstance(spec, str):
        return list(PLANS.get(spec, PLANS['home']))
    out = []
    for x in spec or []:
        try:
            v = float(x)
        except (TypeError, ValueError):
            continue
        if v > 0:
            out.append(v)
    return out or list(PLANS['home'])


def _new(name, start=100.0, plan='home', note='', preset='server'):
    return {
        'name': str(name)[:20], 'start': float(start), 'plan': _plan(plan), 'plan_name': plan if isinstance(plan, str) else 'custom',
        'preset': preset if preset in engine.PRESETS else 'server',
        'note': str(note or '')[:80], 'created': time.time(),
        'on': True, 'balance': float(start), 'pl': 0.0, 'step': 0, 'lose_run': 0, 'max_lose': 0,
        'bets': 0, 'wins': 0, 'downs': 0, 'l4': 0, 'l6': 0,
        'day': _today(), 'day_pl': 0.0, 'day_bets': 0, 'day_wins': 0, 'day_downs': 0, 'day_max_lose': 0,
        'days': {},        # 'YYYY-MM-DD' -> {pl, bets, wins, downs, max_lose, end}
        'last_gid': 0, 'rows': [],
    }


_live = {'desk': None, 'rows': []}   # [2026-12-29 사용자] 실전 연결: 봇이 따라갈 하이로우 데스크 + 실제 건 기록


def _load():
    global _desks
    if _desks is not None:
        return _desks
    try:
        with open(STATE_FILE, encoding='utf-8') as f:
            data = json.load(f)
        _desks = {d['name']: d for d in data.get('desks', []) if d.get('name')}
        _live['desk'] = data.get('live') or None   # [2026-12-29 사용자] 실전 봇에 연결한 하이로우 데스크 이름
        _live['rows'] = list(data.get('live_rows') or [])[-300:]
        _live['arch'] = [list(x) for x in (data.get('live_arch') or [])][-5000:]   # [2027-01-01] 300판 밖으로 밀리거나 리셋으로 지운 HL 판의 (시각, 손익) — 색 손익에서 HL 몫을 뺄 때만 씀
        _live['since'] = data.get('live_since') or 0          # 연결/리셋 시각(초) — 경과 시간·수익 집계 기준
        _live['target'] = data.get('live_target') or 0        # 목표 수익(C) — 넘으면 봇 멈춤
        _live['limit'] = data.get('live_limit') or 0          # 손실 한도(C) — 넘으면 봇 멈춤
        _live['stopped'] = data.get('live_stopped') or ''
        _live['both'] = bool(data.get('live_both'))              # [2026-12-29 사용자] 동시 모드: 색 신호도 같이 걸기
        _live['paused'] = bool(data.get('live_paused'))          # [2026-12-29 사용자] HL만 정지 (색·봇 전체와 분리)
        _live['stop_after_win'] = bool(data.get('live_saw'))     # HL 회수가 끝나면(성공) 정지
        _live['cap'] = int(data.get('live_cap') or 0) or None    # [2026-12-29 사용자] 실전 연결에서 고른 연패 단계 한도 (없으면 데스크 기본)
        _live['books'] = list(data.get('live_books') or [])[-200:]   # [2026-12-30 사용자] HL 수익 장부 (세션마다 한 줄)
    except (OSError, ValueError, KeyError, TypeError):
        _desks = {}
    if not _desks:
        _desks = {'연습': _new('연습', 100, 'home')}
        _save()
    return _desks


def _save():
    tmp = STATE_FILE + '.tmp'
    with open(tmp, 'w', encoding='utf-8') as f:
        json.dump({'desks': list(_desks.values()), 'live': _live.get('desk'), 'live_rows': (_live.get('rows') or [])[-300:], 'live_arch': (_live.get('arch') or [])[-5000:],
                   'live_since': _live.get('since') or 0, 'live_target': _live.get('target') or 0, 'live_limit': _live.get('limit') or 0,
                   'live_stopped': _live.get('stopped') or '', 'live_both': bool(_live.get('both')),
                   'live_paused': bool(_live.get('paused')), 'live_saw': bool(_live.get('stop_after_win')), 'live_cap': _live.get('cap') or 0,
                   'live_books': (_live.get('books') or [])[-200:]}, f, ensure_ascii=False)
    os.replace(tmp, STATE_FILE)


def rows_snapshot():
    """[2027-01-01 표마왕 규칙 실전 적용] 최근 블록 기록(조커 블록 포함) 사본. 서버가 막 켜졌으면 파일에서 먼저 채운다.
    연습기 계산과 같은 기록을 써야 실전 방향이 표마왕규칙 연습기와 같은 계산으로 나온다."""
    got = _lock.acquire(timeout=1.5)
    try:
        if got:
            _load_rows()
        for _ in range(3):
            try:
                return list(_rows)
            except RuntimeError:   # 복사하는 사이 다른 쪽에서 한 줄 붙임 → 다시
                continue
        return []
    finally:
        if got:
            _lock.release()


def _rest_keep(d, gid, when, det, actual):
    """[2027-01-01 사용자 "rb-17·18 OX 판도 쉴 때 흐리게, 들어갔을 때 진하게, 역이면 보라 테두리, 정이면 노란 테두리"]
    쉬느라 안 건 블록을 따로 적어 둔다: 쉬지 않았다면 냈을 신호와 그 결과, 그때 방향, 쉰 이유.
    건 판 기록(rows)·잔고·성적에는 넣지 않는다 — 화면 OX 에 흐린 칸으로만 쓴다. 신호 자체가 없던 블록은 안 적는다."""
    try:
        if not det or det[1] not in ('RED', 'BLACK') or actual not in ('RED', 'BLACK'):
            return
        row = {'desk': d['name'], 'gid': int(gid), 't': when, 'kind': 'rest', 'pick': det[1], 'actual': actual,
               'win': det[1] == actual, 'dir': 'r' if det[0] else 'n', 'why': str(det[2] or '쉼')[:40]}
        row.update(_mix_now)
        d['ghost'] = (d.get('ghost') or [])[-(_KEEP_ROWS - 1):] + [row]
        _append_row(row)
    except Exception as e:
        print(f'[practice] 쉰 블록 기록 오류: {e}')


def _pyo_keep(d, gid, when):
    """[2027-01-01 사용자 "데스크를 만들고 지켜봐 보자"] 표마왕 규칙 데스크: 이번 블록에 규칙이 한 일(전환·쉼·조커 신호)과 지금 방향을 데스크에 남긴다.
    계산기는 매 블록 최근 기록을 통째로 다시 돌리므로, 방금 계산의 발동 기록 중 이번 블록 것만 덧붙인다."""
    try:
        py = engine2._PYO.get('last')
        if py is None:
            return
        log = d.get('pyo_log') or []
        for _i, g, ev, why in py.trace:
            if int(g or 0) == int(gid):
                log.append({'gid': int(gid), 'at': datetime.fromtimestamp(float(when), _KST).strftime('%H:%M') if when else '', 'ev': ev, 'why': why})
        d['pyo_log'] = log[-60:]
        if py.cur:
            d['pyo_now'] = {'recv': bool(py.cur[-1]), 'by_rule': py.ov is not None}
    except Exception as e:
        print(f'[practice] 표마왕 규칙 기록 오류: {e}')


def desk_rows(name, limit=300):
    """[2026-12-30 사용자 'OX 전체 보기'] 데스크의 지난 판 기록(파일)에서 최근 limit 개 — 오래된 것부터."""
    name = str(name or ''); out = []
    try:
        with open(ROWS_FILE, encoding='utf-8') as f:
            for line in f:
                try:
                    r = json.loads(line)
                except ValueError:
                    continue
                if r.get('desk') == name or ('하이로우' + name[2:] == r.get('desk') if name.startswith('HL') else False):
                    out.append(r)
    except OSError:
        pass
    return out[-max(1, min(2000, int(limit or 300))):]


def _append_row(row):
    try:
        with open(ROWS_FILE, 'a', encoding='utf-8') as f:
            f.write(json.dumps(row, ensure_ascii=False) + '\n')
    except OSError:
        pass


def _roll_day(d, today):
    if d['day'] == today:
        return
    d['days'][d['day']] = {'pl': round(d['day_pl'], 2), 'bets': d['day_bets'], 'wins': d['day_wins'],
                           'downs': d['day_downs'], 'max_lose': d['day_max_lose'], 'end': round(d['balance'], 2)}
    # 30일만 보관
    for k in sorted(d['days'])[:-30]:
        d['days'].pop(k, None)
    d['day'], d['day_pl'], d['day_bets'], d['day_wins'], d['day_downs'], d['day_max_lose'] = today, 0.0, 0, 0, 0, 0
    d['day_max_amt'] = 0.0


HILO_RATE = {'HI': {2: 1.05, 3: 1.2, 4: 1.33, 5: 1.5, 6: 1.65, 7: 1.9, 8: 2.0, 9: 2.3, 11: 3.5, 12: 6, 13: 10},
             'LO': {3: 10, 4: 6, 5: 3.5, 6: 2.3, 7: 2.0, 8: 1.9, 9: 1.65, 11: 1.5, 12: 1.33, 13: 1.2, 1: 1.05}}   # 직전 카드 → 총 환급 배수 (결과 데이터로 확인)
_RANK = {2: 1, 3: 2, 4: 3, 5: 4, 6: 5, 7: 6, 8: 7, 9: 8, 11: 9, 12: 10, 13: 11, 1: 12}   # 10 없음 · A 가 가장 높음


def hilo_fav(prev):
    """직전 카드의 유리한 쪽(정배): 2~7 → HI, 9~A → LO, 8·조커 → None."""
    if not prev or prev.get('joker'):
        return None
    r = _RANK.get(prev.get('number'))
    return None if r is None or r == 7 else ('HI' if r <= 6 else 'LO')


def hilo_pick(prev):
    """직전 카드로 HI/LO/None. 3·4·5 → HI, J·Q·K → LO (기대값 0.98 구간만)."""
    if not prev or prev.get('joker'):
        return None
    n = prev.get('number')
    return 'HI' if n in (3, 4, 5) else ('LO' if n in (11, 12, 13) else None)


def hilo_result(pick, prev, cur):
    """(이겼나, 환급 배수). 동수·조커는 패."""
    rate = HILO_RATE[pick][prev['number']]
    if not cur or cur.get('joker'):
        return False, rate
    a, b = _RANK.get(cur.get('number')), _RANK.get(prev.get('number'))
    if a is None or b is None or a == b:
        return False, rate
    return ((a > b) if pick == 'HI' else (a < b)), rate


def _apply(d, gid, pick, actual, when, win=None, rate=None, flat=None):
    """한 블록 처리. 돌려주는 값: 기록 한 줄(없으면 None).
    win/rate: 하이로우처럼 색 비교가 아닌 판정과 배당을 밖에서 정할 때 · flat: 정액(부스트 없음) 금액."""
    plan = d['plan']
    if d['step'] >= len(plan):
        d['step'] = 0
    amount = float(flat) if flat else plan[d['step']]
    if amount > d['balance'] + 1e-9:
        # 봇이면 '클릭 전송 안 됨' 으로 멈추는 자리. 연습은 다운 1회로 세고 시작 금액으로 다시 충전해 0단계부터 이어간다.
        # [2026-12-28 수정] 전엔 잔고만 0단계로 돌려서, 잔고가 금액표보다 작아지면 매 판 다운으로 세는 버그가 있었음.
        d['downs'] += 1; d['day_downs'] += 1; d['refills'] = int(d.get('refills') or 0) + 1
        lost = d['balance']; d['day_pl'] -= lost; d['pl'] = float(d.get('pl') or 0) - lost
        row = {'desk': d['name'], 'gid': gid, 't': when, 'kind': 'down', 'why': '잔고 부족 → 충전', 'step': d['step'],
               'need': amount, 'balance': round(d['start'], 2), 'lost': round(lost, 2)}
        d['balance'] = float(d['start']); d['step'] = 0; d['lose_run'] = 0
        return row
    win = (pick == actual) if win is None else bool(win)
    d['bets'] += 1; d['day_bets'] += 1
    if win:
        delta = round(amount * ((rate - 1) if rate else WIN_RATE), 4)
        d['balance'] += delta; d['wins'] += 1; d['day_wins'] += 1
        d['step'] = 0; d['lose_run'] = 0
    else:
        delta = -amount
        d['balance'] += delta
        d['lose_run'] += 1
        d['max_lose'] = max(d['max_lose'], d['lose_run']); d['day_max_lose'] = max(d['day_max_lose'], d['lose_run'])
        if d['lose_run'] == 4: d['l4'] += 1
        if d['lose_run'] == 6: d['l6'] += 1
        if not flat:
            d['step'] += 1
    d['day_pl'] += delta; d['pl'] = float(d.get('pl') or 0) + delta
    row = {'desk': d['name'], 'gid': gid, 't': when, 'kind': 'bet', 'pick': pick, 'actual': actual, 'amount': amount,
           'win': win, 'delta': round(delta, 4), 'step': d['step'], 'balance': round(d['balance'], 2), 'lose_run': d['lose_run']}
    if rate:
        row['rate'] = rate
    else:
        row.update(_mix_now)   # 색 데스크: 이 신호가 나갈 때의 조합 %·회색 선·전체 %
    if d['step'] >= len(plan) and not flat:
        # 금액표 끝까지 실패 = 다운 (봇은 '정한 금액이 없어 멈춤') → 시작 금액으로 충전하고 0단계부터
        d['downs'] += 1; d['day_downs'] += 1; d['refills'] = int(d.get('refills') or 0) + 1
        row['down'] = True; row['refill'] = True
        d['balance'] = float(d['start']); row['balance'] = round(d['balance'], 2)
        d['step'] = 0; d['lose_run'] = 0
    return row


def on_round(snap):
    """pattern_log._finish 가 회차마다 부른다: snap 에 gid · pick · actual 이 있다."""
    try:
        gid = int(snap.get('gid') or 0)
    except (TypeError, ValueError):
        return
    pick = snap.get('pick')
    actual = snap.get('actual')
    joker_round = False
    if gid and actual not in ('RED', 'BLACK', 'JOKER'):
        # [2026-12-30 사용자 "조커도 실패가 맞아"] 색 기록(ox)엔 조커 블록이 없어서 actual 이 비어 오는데, HL 은 조커도 실패다.
        # → 카드가 조커면 HL 데스크만 '실패'로 처리한다 (색 데스크는 전처럼 조커 블록을 안 셈)
        try:
            from services.game_state import state as _gs0
            c0 = _gs0.card(gid)
            if c0 and c0.get('joker'):
                actual = 'JOKER'; joker_round = True
        except Exception:
            pass
    if not gid or actual not in ('RED', 'BLACK', 'JOKER'):
        return
    if pick not in ('RED', 'BLACK'):
        pick = None   # 서버는 쉼 — 서버 그대로 데스크는 안 걸고, 프로필 데스크는 각자 계산
    when = round(float(snap.get('t') or time.time()), 1)
    today = _today()
    with _lock:
        _mix_now.clear(); _mix_now.update(_mix_of(snap))
        _load_rows()
        if not _rows or int(_rows[-1].get('gid') or 0) < gid:
            _rows.append(dict(snap))
        desks = _load()
        changed = False
        base = None; base2 = None
        for d in desks.values():
            if gid <= int(d.get('last_gid') or 0) or not d.get('on', True):
                continue   # 지난 블록이거나 멈춰 둔 데스크
            _roll_day(d, today)
            my_pick = pick
            det = None   # (역방향이었나, 쉬지 않았다면 냈을 신호, 쉰 이유) — OX 에 쉰 블록·방향을 그리는 데스크만
            preset = d.get('preset') or 'server'
            if joker_round and not engine.PRESETS.get(preset, {}).get('hilo'):
                continue   # 조커 블록은 색 데스크엔 없는 블록
            if engine.PRESETS.get(preset, {}).get('hilo'):
                # [2026-12-29] 하이로우 데스크: 직전 카드로 HI/LO, 카드 숫자는 게임 상태에서 읽음
                pz = _pz_for(d)
                try:
                    from services.game_state import state as _gs
                    prev, cur = _gs.card(gid - 1), _gs.card(gid)
                    hp = hilo_pick(prev) if cur else None
                    if hp and pz.get('after_win'):
                        # 직전 판(prev 카드가 결과였던 판)이 정배 성공이었을 때만
                        pp = _gs.card(gid - 2)
                        fav = hilo_fav(pp)
                        hp = hp if (fav and hilo_result(fav, pp, prev)[0]) else None
                    if hp and pz.get('rep_next'):
                        # [2026-12-31 사용자] 직전 두 장이 같은 숫자(J·J, 5·5)면 바로 다음 한 장은 쉼
                        pp = _gs.card(gid - 2)
                        if pp and prev and not pp.get('joker') and not prev.get('joker') and pp.get('number') == prev.get('number'):
                            hp = None
                    if hp and pz.get('rep_nums') and _rep_pair(gid, pz['rep_nums']):
                        hp = None   # [2027-01-01 사용자 "JJ 나 55 뒤엔 1판 쉬자"] 직전 두 장이 5·5 / J·J 면 바로 다음 한 판 쉼 (14-4번)
                    if hp and pz.get('jk_rest') and _joker_recent(gid, pz['jk_rest']):
                        hp = None   # [2026-12-31 사용자] 조커가 나온 뒤 몇 장은 쉼 (14-2번)
                except Exception as e:
                    print(f'[practice] {d["name"]} 하이로우 오류: {e}'); hp = None
                d['last_gid'] = gid; changed = True
                if not hp:
                    continue
                hw, hr = hilo_result(hp, prev, cur)
                if pz.get('wait_fav') and float(d.get('seq_loss') or 0) <= 0 and not d.get('armed'):
                    # [2027-01-01 사용자 "안 겹치는 컨셉의 HL"] 지켜보고 들어가기: 정배가 wait_fav 번 연달아 틀린 걸 본 뒤에만 시작
                    d['vl'] = 0 if hw else int(d.get('vl') or 0) + 1
                    if d['vl'] >= int(pz['wait_fav']):
                        d['armed'] = True; d['vl'] = 0
                    continue
                if pz.get('only') and hr not in pz['only']:
                    continue   # [2026-12-29 사용자] 낮은 배당은 아예 안 함
                if pz.get('low_skip') is not None:
                    lc = _low_count(gid)
                    if lc is not None and lc <= int(pz['low_skip']):
                        continue   # [2026-12-29 사용자] 앞 15장에 낮은 카드가 적으면 쉼
                if pz.get('rec_only') and float(d.get('seq_loss') or 0) > 0 and hr not in pz['rec_only']:
                    continue   # [2026-12-29 사용자] 회수 중엔 정해진 배당(1.5)에서만 — 1.33은 건너뜀
                rk = None
                if pz.get('per_rate'):
                    # [2026-12-29 사용자] 배당별 개별 마틴: 이 배당의 잃은 돈·단계·진행 시퀀스를 꺼내 쓰고 끝나면 돌려놓음
                    rk = str(hr); by = d.setdefault('by_rate', {}); st = by.get(rk) or {}
                    d['seq_loss'] = st.get('seq_loss', 0.0); d['seq_n'] = st.get('seq_n', 0); d['cur_seq'] = st.get('cur_seq')
                amt = pz.get('flat')
                stk = pz.get('stake')
                if stk:
                    amt = _stake_amount(d, stk)   # [2027-01-01] 회수형이 아닌 금액 방식
                if pz.get('martin'):
                    # [2026-12-29 사용자] 회수형 마틴: (지금까지 잃은 돈 + 시작 금액) ÷ (배당−1) → 한 번 이기면 손실 전부 회수 + 시작 금액 이익
                    base = float(pz['martin']); loss = float(d.get('seq_loss') or 0)
                    sp = int(pz.get('split') or 1)   # [2026-12-29 사용자] 나눠 회수: 잃은 돈의 1/sp 만 이번에 되찾음
                    if pz.get('cap') and int(d.get('seq_n') or 0) >= int(pz['cap']):
                        # [2026-12-29 사용자] 단계 한도: 포기하고 0.5C부터 (잃은 돈은 작은 다운으로 셈)
                        cs = d.get('cur_seq')
                        if cs:
                            cs.update(ok=False, down=True, pl=-round(loss, 2), t1=when, giveup=True)
                            d['seqs'] = (d.get('seqs') or [])[-39:] + [cs]; d['cur_seq'] = None
                        d['downs'] += 1; d['day_downs'] += 1
                        loss = 0.0; d['seq_loss'] = 0.0; d['seq_n'] = 0
                        if pz.get('wait_fav'):
                            d['armed'] = False; d['vl'] = 0
                            continue
                    # [2026-12-29 사용자] 'even': 연패 땐 본전만 되찾음 (잃은 돈 ÷ (배당−1)) — 이익 0.5C 를 안 더해 금액이 절반
                    amt = base if loss <= 0 else round((loss / sp + (0 if pz.get('even') else base)) / (hr - 1) + 1e-9, 2)
                row = _apply(d, gid, hp, (cur.get('label') or '') + (cur.get('suit') or ''), when, win=hw, rate=hr, flat=amt)
                if row and stk:
                    _stake_after(d, stk, hw)
                    d['max_amt'] = max(float(d.get('max_amt') or 0), amt); d['day_max_amt'] = max(float(d.get('day_max_amt') or 0), amt)
                if row:
                    # [2026-12-29 사용자] OX 칸 팝업용: 직전 카드·정배/역배 배당·건 금액
                    pn = prev.get('number'); fav = hilo_fav(prev)
                    row.update(prev=(prev.get('label') or '') + (prev.get('suit') or ''), fav=fav,
                               rate_hi=HILO_RATE['HI'].get(pn), rate_lo=HILO_RATE['LO'].get(pn), hilo=True)
                    if pz.get('martin'):
                        # [2026-12-29 사용자] 연패마다 얼마씩 들어갔는지 시퀀스 단위로 남긴다 (최근 40개)
                        cs = d.get('cur_seq') or {'amts': [], 'rates': [], 'cards': [], 't0': when}
                        if row.get('kind') == 'down':
                            cs['amts'].append(round(amt, 2)); cs['rates'].append(hr); cs['cards'].append(f"{hp} {row.get('actual', '')}")
                            cs.update(ok=False, down=True, pl=-round(row.get('lost') or 0, 2), t1=when)
                            d['seqs'] = (d.get('seqs') or [])[-39:] + [cs]; d['cur_seq'] = None
                            d['seq_loss'] = 0.0; d['seq_n'] = 0
                        else:
                            cs['amts'].append(round(amt, 2)); cs['rates'].append(hr); cs['cards'].append(f"{hp} {(cur.get('label') or '') + (cur.get('suit') or '')}{'✓' if hw else '✗'}")
                            prev_loss = float(d.get('seq_loss') or 0)
                            if hw:
                                # 나눠 회수면 이번에 되찾은 만큼만 줄고, 남은 게 있으면 시퀀스가 이어짐
                                # [2026-12-29 버그 수정] 본전만(even) 회수는 이익분 base 가 없으니 번 돈 전부가 회수분 — 전엔 base 를 빼서 0.5C 가 영원히 남아 1.5C 를 계속 걸었음
                                got = amt * (hr - 1) - (0 if pz.get('even') else base)
                                d['seq_loss'] = 0.0 if prev_loss <= 0 else max(0.0, round(prev_loss - got, 4))
                                if d['seq_loss'] < 0.05: d['seq_loss'] = 0.0
                            else:
                                d['seq_loss'] = prev_loss + amt
                            d['seq_n'] = 0 if d['seq_loss'] <= 0 else int(d.get('seq_n') or 0) + (0 if hw else 1)
                            d['max_amt'] = max(float(d.get('max_amt') or 0), amt); d['day_max_amt'] = max(float(d.get('day_max_amt') or 0), amt)
                            row['seq_loss'] = round(d['seq_loss'], 2)
                            if d['seq_loss'] <= 0:
                                won = sum(a * (r - 1) for a, r, c in zip(cs['amts'], cs['rates'], cs['cards']) if c.endswith('✓'))
                                lost_ = sum(a for a, c in zip(cs['amts'], cs['cards']) if c.endswith('✗'))
                                cs.update(ok=True, pl=round(won - lost_, 2), t1=when)
                                d['seqs'] = (d.get('seqs') or [])[-39:] + [cs]; d['cur_seq'] = None
                            else:
                                d['cur_seq'] = cs
                    d['rows'] = (d.get('rows') or [])[-(_KEEP_ROWS - 1):] + [row]
                    _append_row(row)
                    if pz.get('wait_fav') and float(d.get('seq_loss') or 0) <= 0:
                        d['armed'] = False; d['vl'] = 0   # 한 묶음이 끝나면 다시 지켜보기부터
                if rk is not None:
                    d['by_rate'][rk] = {'seq_loss': float(d.get('seq_loss') or 0), 'seq_n': int(d.get('seq_n') or 0), 'cur_seq': d.get('cur_seq')}
                    d['seq_loss'] = round(sum(v.get('seq_loss', 0) for v in d['by_rate'].values()), 2)   # 카드엔 합계로
                    d['cur_seq'] = next((v['cur_seq'] for v in d['by_rate'].values() if v.get('cur_seq')), None)
                continue
            if preset == 'server' and my_pick is None:
                continue
            if preset in engine2.FIXED:
                # [2026-12-31 사용자 "연습기를 왜 활용 안 해"] 고정 설정 데스크: 서버 옵션을 따라가지 않고 정해 둔 조합 하나로만 계산
                try:
                    my_pick = engine2.pick_last(list(_rows), engine2.fixed_cfg(preset)) if actual != 'JOKER' else None
                except Exception as e:
                    print(f'[practice] {d["name"]} 고정 계산 오류: {e}')
                    my_pick = None
                d['last_gid'] = gid
                changed = True
                if my_pick not in ('RED', 'BLACK'):
                    continue
            elif preset != 'server' and engine.PRESETS.get(preset, {}).get('cfg') is not None:
                # [3단계] 이 데스크 설정이었다면 이번 블록에 무엇을 걸었나 (조커 블록은 계산에서 빠져 안 검)
                try:
                    pc = engine.PRESETS[preset]['cfg']
                    if pc.get('cm_w'):
                        # 색 몰림은 옛 계산기에만 있음
                        if base is None:
                            base = _server_cfg()
                        my_pick = engine.pick_last(list(_rows), dict(base, **pc)) if actual != 'JOKER' else None
                    else:
                        # [2026-12-31] '서버 설정 + 한 가지만 다르게' 데스크도 계산기 2로 (교차 구간 쉼 등 재현 오류 고친 쪽)
                        if base2 is None:
                            base2 = _server_cfg2()
                        my_pick = engine2.pick_last(list(_rows), dict(base2, **pc)) if actual != 'JOKER' else None
                        if pc.get('pyo') is not None and actual != 'JOKER':
                            _pyo_keep(d, gid, when)
                        if engine.PRESETS[preset].get('ox_rest') and actual != 'JOKER':
                            det = engine2.det_last()
                except Exception as e:
                    print(f'[practice] {d["name"]} 계산 오류: {e}')
                    my_pick = None
                d['last_gid'] = gid
                changed = True
                if my_pick not in ('RED', 'BLACK'):
                    _rest_keep(d, gid, when, det, actual)
                    continue
            row = _apply(d, gid, my_pick, actual, when)
            d['last_gid'] = gid
            if row and det and row.get('kind') == 'bet':
                row['dir'] = 'r' if det[0] else 'n'   # 이 판을 건 방향: r 역방향(보라 테두리) · n 정방향(노란 테두리)
            if row:
                d['rows'] = (d.get('rows') or [])[-(_KEEP_ROWS - 1):] + [row]
                _append_row(row)
            changed = True
        if changed:
            # [2026-12-29 사용자] HL '회수 끝나면 정지': 연결 데스크의 회수 대기가 0이 되면 HL 정지
            if _live.get('stop_after_win') and _live.get('desk') in desks and _real_seq()[0] <= 0:
                _live['paused'] = True; _live['stop_after_win'] = False
                _hl_stop_alert()
            _save()


def _low_count(gid, n=15):
    """[2026-12-29 사용자] 직전 카드(gid-1) 앞 n장(gid-1-n ~ gid-2) 중 낮은 카드(2·3·4·5) 수. 카드가 모자라면 None."""
    try:
        from services.game_state import state as _gs
        cnt = 0; seen = 0
        for g in range(gid - 1 - n, gid - 1):
            c = _gs.card(g)
            if not c:
                continue
            seen += 1
            if not c.get('joker') and c.get('number') in (2, 3, 4, 5):
                cnt += 1
        return cnt if seen >= n - 2 else None
    except Exception:
        return None


def _rep_pair(gid, nums):
    """[2027-01-01] 이번 블록(gid) 직전 두 장이 같은 숫자이고 그 숫자가 nums(예: 5, 11=J) 안에 있나 — '5·5 / J·J 뒤 1판 쉼'."""
    try:
        from services.game_state import state as _gs
        a, b = _gs.card(int(gid) - 1), _gs.card(int(gid) - 2)
        if not a or not b or a.get('joker') or b.get('joker'):
            return False
        return a.get('number') == b.get('number') and a.get('number') in set(int(x) for x in nums)
    except Exception:
        return False


def _joker_recent(gid, n):
    """[2026-12-31] 이번 블록(gid) 앞 n+1장 안에 조커가 있었나 — '조커 뒤 n장 쉼'(조커 바로 다음 장은 원래 신호가 없어 n+1장을 봄)."""
    try:
        from services.game_state import state as _gs
        for g in range(int(gid) - 1, int(gid) - 2 - int(n), -1):
            c = _gs.card(g)
            if c and c.get('joker'):
                return True
    except Exception:
        return False
    return False


def _pz_for(d):
    """데스크 프리셋 — 실전 연결 데스크면 실전 카드에서 고른 연패 단계 한도(cap)로 덮어씀."""
    pz = engine.PRESETS.get(d.get('preset') or 'server', {})
    if d.get('name') == _live.get('desk') and _live.get('cap'):
        pz = dict(pz, cap=int(_live['cap']))
    return pz


def cap_table(d, pz, n_max=6):
    """[2026-12-29 사용자] 연패 단계별 '그게 몇 C인지': 이 데스크가 걸 수 있는 가장 낮은 배당으로 n연패까지 갔을 때 판별 금액과 합계."""
    base = float(pz.get('martin') or 0.5)
    rates = [r for r in (1.2, 1.33, 1.5) if not pz.get('only') or r in pz['only']]
    if pz.get('rec_only'):
        rates = [r for r in rates if r in pz['rec_only']]   # 회수 단계는 이 배당에서만
    worst = min(rates) if rates else 1.33
    sp = int(pz.get('split') or 1); even = bool(pz.get('even'))
    out = {}
    for n in range(1, n_max + 1):
        loss = 0.0; amts = []
        for _ in range(n):
            a = base if loss <= 0 else round((loss / sp + (0 if even else base)) / (worst - 1) + 1e-9, 2)
            amts.append(a); loss += a
        out[n] = {'amts': amts, 'total': round(loss, 2), 'rate': worst}
    return out


def _c(x):
    x = round(float(x), 2)
    return (str(int(x)) if x == int(x) else str(x)) + 'C'


def desk_spec(d):
    """[2027-01-01 사용자 "각 연습기 설명을 채굴 / 부스트 / 쉼 / 단계 식으로 보기 좋게"]
    데스크 설정을 네 줄(채굴 · 부스트 · 쉼 · 단계)로 풀어 준다. 돌려줌: [[항목, 내용], …]. 설정값에서 직접 만들어 글과 실제가 어긋나지 않게 한다."""
    key = d.get('preset') or 'server'
    pz = engine.PRESETS.get(key, {})
    try:
        if pz.get('hilo'):
            only = pz.get('only')
            if not only:
                mine = '3·4·5 뒤엔 HI, J·Q·K 뒤엔 LO — 배당 1.2·1.33·1.5 자리 전부'
            elif list(only) == [1.5]:
                mine = '5 뒤 HI, J 뒤 LO — 배당 1.5 자리만'
            else:
                mine = '4·5 뒤 HI, J·Q 뒤 LO — 배당 1.33·1.5 자리만 (3·K 의 1.2 는 안 함)'
            if pz.get('after_win'):
                mine += ' · 직전 판이 정배 성공이었을 때만'
            stk = pz.get('stake') or {}
            if pz.get('wait_fav'):
                mine += f" · 정배가 {int(pz['wait_fav'])}번 연달아 틀린 걸 본 뒤에만 들어감"
            if pz.get('flat'):
                boost = f"없음 — 매 판 {_c(pz['flat'])} 그대로"
            elif stk.get('kind') == 'paroli':
                boost = '이기면 올림: ' + ' → '.join(_c(a).rstrip('C') for a in stk['ladder']) + 'C · 지거나 끝까지 이기면 처음으로 (잃은 돈을 되찾으려 키우지 않음)'
            elif stk.get('kind') == 'stair':
                boost = f"계단: 지면 +{_c(stk['unit'])}, 이기면 −{_c(stk['unit'])} (한 번에 되찾지 않음)"
            else:
                base = float(pz.get('martin') or 0.5)
                boost = f"시작 {_c(base)} · 지면 " + ('잃은 돈만 되찾음(본전)' if pz.get('even') else f'잃은 돈 + {_c(base)} 를 한 번에 되찾음')
                if pz.get('rec_only'):
                    boost += ' · 회수는 배당 ' + '·'.join(str(x) for x in pz['rec_only']) + ' 자리에서만'
                if pz.get('per_rate'):
                    boost += ' · 배당마다 따로 셈'
            rest = []
            if pz.get('rep_next'):
                rest.append('같은 숫자 연속 뒤 1장')
            if pz.get('rep_nums'):
                lab = {3: '3', 4: '4', 5: '5', 11: 'J', 12: 'Q', 13: 'K'}
                rest.append(' / '.join(f"{lab.get(n, n)}·{lab.get(n, n)}" for n in pz['rep_nums']) + ' 뒤 1장')
            if pz.get('jk_rest'):
                rest.append(f"조커 뒤 {int(pz['jk_rest'])}장")
            if pz.get('low_skip'):
                rest.append(f"앞 15장에 낮은 카드(2~5)가 {int(pz['low_skip'])}장 이하면")
            if pz.get('flat'):
                stage = '없음 (금액이 안 올라감)'
            elif stk.get('kind') == 'paroli':
                stage = f"포기 없음 · 한 판 최대 {_c(max(stk['ladder']))} · 한 번 지면 그 판 금액만 잃음"
            elif stk.get('kind') == 'stair':
                stage = f"포기 없음 · 한 판 최대 {_c(stk['cap'])} (그 위로는 안 올라감)"
            elif pz.get('cap'):
                ct = cap_table(d, pz, int(pz['cap'])).get(int(pz['cap'])) or {}
                stage = (f"{int(pz['cap'])}번 지면 포기 · 가장 나쁠 때 " + ' → '.join(_c(a).rstrip('C') for a in ct.get('amts') or []) + 'C'
                         + f" (포기 한 번 {_c(ct.get('total') or 0)})")
            else:
                ct = cap_table(d, pz, 5).get(5) or {}
                stage = '한도 없음 — 맞을 때까지 · 가장 나쁠 때 ' + ' → '.join(_c(a).rstrip('C') for a in ct.get('amts') or []) + 'C …'
            return [['채굴', mine], ['부스트', boost], ['쉼', ' · '.join(rest) if rest else '없음'], ['단계', stage]]
        # RB(색) 데스크
        if key == 'color_mom':
            cfg = dict(_server_cfg2() or {})
            mine = f"최근 {pz['cfg']['cm_w']}장에서 한 색이 {pz['cfg']['cm_t']}장 넘게 많으면 그 색"
        else:
            cfg = dict(engine2.fixed_cfg(key) if pz.get('fixed') else dict(_server_cfg2() or {}, **(pz.get('cfg') or {})))
            if cfg.get('side') in ('n', 'r'):
                mine = '정방향 고정' if cfg['side'] == 'n' else '역방향 고정'
            elif cfg.get('side') == 'mix':
                mine = f"화살표 {int(round((cfg.get('arrow') or 0) * 100))}% + 최근 성적 차이 {cfg.get('sm')} 이상이면 성적 쪽"
            else:
                mine = f"화살표 {int(round((cfg.get('arrow') or 0) * 100))}% 로 정방향·역방향 전환" if cfg.get('arrow') else '화살표 없음'
            if cfg.get('srw'):
                mine += ' · 짧은 줄 구간: ' + {'rest': '쉼', 'best': '1등 채굴기만', 'r': '역방향만', 'n': '정방향만', 'auto': '자동',
                                            'bestr': '1등 채굴기, 없으면 역방향'}.get(cfg.get('srmode'), str(cfg.get('srmode')))
            else:
                mine += ' · 짧은 줄 구간 처리 없음'
            if cfg.get('gr') is not None:
                _g = dict(cfg.get('gr_base') or {}); _g.update(cfg['gr'])
                mine = (f"그래프 규칙 — 조합이 회색 선 위면 정방향·아래면 역방향, 선을 넘으면 {_g.get('enter', 2):g}%p 이상 {_g.get('hold', 2)}블록 이어질 때 들어감"
                        f"(전체 선과 붙어 있으면 {_g.get('near_enter', 5):g}%p)"
                        + (f" · 전체 선에서 {_g.get('split'):g}%p 분리되면 먼저 들어감" if _g.get('split') else ' · 분리 신호 안 씀')
                        + (f" · 세 선이 {_g.get('tangle'):g}%p 안으로 꼬이면 안 검" if _g.get('tangle') else ' · 꼬임 쉼 없음') + ' · 조커 뒤 건너뜀')
            elif cfg.get('gl') is not None:
                mine = f"회색 선 방식 — 조합 % 가 100블록 평균(회색 선)보다 {cfg['gl']:g}%p 넘게 위면 정방향, 아래면 역방향, 그 사이는 안 검"
            if cfg.get('pyo') is not None:
                mine = '표마왕 규칙이 주 — 15·25블록 정·역방향 성적 + 최근 5블록 + 조합 % + 지금 방향이 지는 중이면 전환, 조합이 3블록에 15%p 튀면 바로 전환, 조커 뒤 같은 색/다른 색 · 바탕: ' + mine
        plan = [float(x) for x in (d.get('plan') or [])]
        boost = ' → '.join(_c(a).rstrip('C') for a in plan) + 'C' if plan else '-'
        rest = []
        if cfg.get('K'):
            rest.append(f"{cfg['K']}연패 뒤 " + (f"가상 {cfg['win']}승이면 복귀(최대 {cfg.get('cap')}판)" if cfg.get('win') else f"{cfg.get('cap')}판"))
        if cfg.get('line'):
            rest.append(f"줄 {cfg['line']}장+ 꺾는 신호")
        if cfg.get('ll'):
            rest.append(f"장줄 {cfg['ll']}장+ (끝난 뒤 {cfg.get('lla') or 0}장)")
        if cfg.get('zw'):
            rest.append(f"긴 교차 {cfg['zw']}장이면 {cfg.get('zr')}블록")
        if cfg.get('ww'):
            rest.append(f"엇박자 {cfg['ww']}블록에 {cfg.get('wk')}번")
        if cfg.get('wc'):
            rest.append(f"강화 {cfg['wc']}블록 중 {cfg.get('wck')}번 이하")
        if cfg.get('pyo') is not None:
            rest.append('퐁당 3회+ 진행 중(긴 퐁당 구간' + ('이거나 연패 중일 때)' if (cfg.get('pyo_base') or {}).get('pong_in_run', True) else ' · 새로 시작하는 판만)'))
            if dict(cfg.get('pyo_base') or {}, **cfg['pyo']).get('tw_run'):
                rest.append('꺾임 대기(쭉 가다 2연속 실패 → 방향 잡힐 때까지)')
        if cfg.get('warm'):
            rest.append(f"교체 직후 {cfg['warm']}판")
        if cfg.get('tr'):
            rest.append('시간 쉼')
        stage = f"{len(plan)}단계 · 다 지면 다운 {_c(sum(plan))}" if plan else '-'
        return [['채굴', mine], ['부스트', boost], ['쉼', ' · '.join(rest) if rest else '없음'], ['단계', stage]]
    except Exception as e:
        return [['설정', f'설명을 못 만들었어요 ({e})']]


def set_live_cap(n):
    with _lock:
        try:
            n = int(n or 0)
        except (TypeError, ValueError):
            n = 0
        _live['cap'] = n if 1 <= n <= 8 else None
        _save()
    try:
        from services.prediction import service as _ps
        _ps.refresh_lite()
    except Exception:
        pass
    return {'ok': True, 'cap': _live.get('cap')}


def _real_seq(rate=None):
    """[2026-12-29 버그 "지맘대로 46,000원"] 실전은 '실제로 건' 판만으로 회수 금액을 센다.
    연습 데스크는 HL 이 꺼져 있던 동안에도 가상으로 지고 있어서, 켜는 순간 그 잃은 돈까지 되찾으려 큰 금액을 걸었음.
    → 마지막 실제 성공(또는 포기) 이후 실제로 진 돈의 합과 횟수. rate 가 있으면 그 배당 것만(배당별 마틴)."""
    loss = 0.0; n = 0
    rows = [r for r in (_live.get('rows') or []) if r.get('sent') is not False and r.get('desk') == _live.get('desk')]
    drows = {}
    try:
        for dr in (_load().get(_live.get('desk')) or {}).get('rows') or []:
            drows[int(dr.get('gid') or 0)] = dr
    except Exception:
        pass
    for r in reversed(rows):
        delta, r_rate = r.get('delta'), r.get('rate')
        if delta is None:
            # 봇이 아직 결과를 안 보냈으면 데스크의 그 판 결과(없으면 카드)로 판정 — 다음 금액이 빠진 판을 모르고 작게 나오지 않게
            w, rt = _resolve_row(r, drows)
            if w is None:
                continue   # 카드도 아직 없음 → 정말 대기 중
            delta = int(round(int(r.get('amount') or 0) * (rt - 1))) if w else -int(r.get('amount') or 0)
            r_rate = r_rate or rt
        if rate is not None and r_rate not in (None, rate):
            continue
        if float(delta) > 0:
            break
        loss += float(r.get('amount') or 0) / 10000.0; n += 1
        if r.get('giveup'):
            break   # 한도 뒤 새 출발 판: 자기 손실까지만 세고 그 앞 연패는 안 봄
    return round(loss, 4), n


def hl_pending():
    """실제로 걸었는데 아직 결과(카드)가 안 나온 HL 판이 있나."""
    with _lock:
        rows = [dict(r) for r in (_live.get('rows') or [])[-5:] if r.get('sent') is not False and r.get('delta') is None]
        drows = {}
        try:
            for dr in (_load().get(_live.get('desk')) or {}).get('rows') or []:
                drows[int(dr.get('gid') or 0)] = dr
        except Exception:
            pass
    return any(_resolve_row(r, drows)[0] is None for r in rows)


def _hl_share():
    """색 판(봇 세션)이 시작한 뒤 HL 이 움직인 돈(원)."""
    try:
        from services import remote_desk as _rd
        st = _rd.raw_state()
        if not (st.get('running') or st.get('paused') or int(st.get('sessionStartedAt') or 0)):
            return 0
        return hl_pl_since(int(st.get('sessionStartedAt') or 0), pending=True)
    except Exception:
        return 0


def _archive_rows(dropped):
    """[2027-01-01 사용자 "RB 메뉴 실시간 수익이 RB 만 계산되는 게 아닌 것 같아"] 실전 HL 기록은 300판만 남기고(리셋하면 전부) 버렸다.
    그러면 색 판이 길어질 때 오래된 HL 손익이 사라져서 '보유 − 시작 − HL 몫'인 색 손익에 HL 돈이 섞였다.
    → 버리는 판의 (시각, 손익)만 따로 남겨 hl_pl_since 가 계속 셀 수 있게 한다. 잠금 안에서 부를 것."""
    arch = _live.setdefault('arch', [])
    for r in dropped or []:
        if r.get('sent') is False or r.get('delta') is None:
            continue
        try:
            arch.append([int(r.get('at') or 0), int(r.get('delta'))])
        except (TypeError, ValueError):
            pass
    if len(arch) > 5000:
        del arch[:len(arch) - 5000]


def hl_pl_since(ts_ms, pending=False):
    """[2026-12-29] ts_ms(밀리초) 이후 실제로 건 HL 판의 손익 합(원). 미정산 판은 데스크/카드로 판정.
    색 손익(보유 − 시작)에서 HL 몫을 뺄 때 쓴다 — 확장의 자체 집계 대신 서버 기록이 기준."""
    try:
        ts = int(ts_ms or 0)
    except (TypeError, ValueError):
        ts = 0
    if ts <= 0:
        return 0
    with _lock:
        rows = [dict(r) for r in (_live.get('rows') or []) if r.get('sent') is not False and int(r.get('at') or 0) >= ts]
        old_pl = sum(int(d) for a, d in (_live.get('arch') or []) if int(a or 0) >= ts)   # 300판 밖으로 밀렸거나 리셋으로 지운 판
        drows = {}
        try:
            for dr in (_load().get(_live.get('desk')) or {}).get('rows') or []:
                drows[int(dr.get('gid') or 0)] = dr
        except Exception:
            pass
    total = old_pl
    import time as _t
    _now_ms = int(_t.time() * 1000)
    for r in rows:
        delta = r.get('delta')
        if delta is None:
            w, rt = _resolve_row(r, drows)
            if w is None:
                # [2027-01-01 사용자 "RB 실시간 수익이 RB 만 계산되는 게 아닌 것 같아"] 걸어 둔 HL 판은 결과 전에도 금액이 보유에서 이미 빠져 있다.
                #   색 손익(보유 − 시작 − HL 몫)에서 이걸 안 빼면 HL 을 걸 때마다 색 손익이 그 금액만큼 출렁였다(9C 걸면 −9C).
                #   pending=True(색 손익 계산용)일 때만, 방금(3분 안) 건 판의 금액을 HL 몫으로 센다.
                if pending and int(r.get('at') or 0) >= _now_ms - 180000:
                    total -= int(r.get('amount') or 0)
                continue
            delta = int(round(int(r.get('amount') or 0) * (rt - 1))) if w else -int(r.get('amount') or 0)
        total += int(delta)
    return total


def _resolve_row(r, drows):
    """실제 건 판의 (이겼나, 배당) — 데스크 기록 → 카드 순. 모르면 (None, None)."""
    gid = int(r.get('gid') or 0); dr = drows.get(gid)
    if dr and dr.get('win') is not None and dr.get('rate'):
        return bool(dr['win']), float(dr['rate'])
    try:
        from services.game_state import state as _gs
        pv, cu = _gs.card(gid - 1), _gs.card(gid)
        if pv and cu and r.get('pick') in ('HI', 'LO'):
            w, rt = hilo_result(r['pick'], pv, cu)
            return bool(w), float(rt)
    except Exception:
        pass
    return None, None


def _stake_amount(d, stk):
    """[2027-01-01 사용자 "안 겹치는 컨셉의 HL"] 회수형이 아닌 금액 방식의 이번 판 금액(C). 상태는 안 바꾼다.
    paroli: 이기면 다음 칸으로(ladder), 지거나 끝 칸까지 이기면 처음 · stair: 지면 +unit, 이기면 −unit (unit~cap 사이)."""
    if stk.get('kind') == 'paroli':
        lad = stk['ladder']
        return float(lad[min(int(d.get('stk_k') or 0), len(lad) - 1)])
    if stk.get('kind') == 'stair':
        u = float(stk['unit'])
        return float(min(float(stk['cap']), max(u, float(d.get('stk_amt') or u))))
    return None


def _stake_after(d, stk, win):
    if stk.get('kind') == 'paroli':
        k = int(d.get('stk_k') or 0) + 1 if win else 0
        d['stk_k'] = 0 if k >= len(stk['ladder']) else k
    elif stk.get('kind') == 'stair':
        u = float(stk['unit']); a = _stake_amount(d, stk)
        d['stk_amt'] = max(u, a - u) if win else min(float(stk['cap']), a + u)


def _hilo_amount(d, pz, hr, real=False):
    """[2026-12-29 사용자] 이 데스크가 배당 hr 에 다음 판 걸 금액(C). 상태를 바꾸지 않는다 — on_round 와 같은 식.
    real=True 면 데스크의 가상 손실이 아니라 실제 건 기록(_real_seq)으로 센다 (실전 신호용)."""
    if pz.get('flat'):
        return float(pz['flat'])
    if pz.get('stake'):
        return _stake_amount(d, pz['stake'])
    if not pz.get('martin'):
        return None
    base = float(pz['martin'])
    if real:
        loss, n = _real_seq(hr if pz.get('per_rate') else None)
    elif pz.get('per_rate'):
        st = (d.get('by_rate') or {}).get(str(hr)) or {}
        loss, n = float(st.get('seq_loss') or 0), int(st.get('seq_n') or 0)
    else:
        loss, n = float(d.get('seq_loss') or 0), int(d.get('seq_n') or 0)
    if pz.get('cap') and n >= int(pz['cap']):
        loss = 0.0
    sp = int(pz.get('split') or 1)
    return base if loss <= 0 else round((loss / sp + (0 if pz.get('even') else base)) / (hr - 1) + 1e-9, 2)


def clear_seq(name):
    """[2026-12-29] 회수 대기(잃은 돈·진행 시퀀스)를 지우고 0.5C부터 — 버그 뒤 정리용."""
    with _lock:
        d = _load().get(name)
        if not d:
            return {'ok': False}
        d['seq_loss'] = 0.0; d['seq_n'] = 0; d['cur_seq'] = None; d['by_rate'] = {}
        _save()
        return {'ok': True}


def set_live(name, both=None):
    """실전 연결 데스크 바꾸기 (None/'' = 연결 끊기). HL 데스크만 된다. both=True 면 색 신호도 같이 건다(동시 모드)."""
    with _lock:
        desks = _load()
        name = (name or '').strip() or None
        if both is not None:
            _live['both'] = bool(both)
        if name:
            d = desks.get(name)
            if not d or not engine.PRESETS.get(d.get('preset') or 'server', {}).get('hilo'):
                return {'ok': False, 'error': 'HL 데스크가 아님'}
            if engine.PRESETS.get(d.get('preset') or 'server', {}).get('practice_only'):
                # [2027-01-01] 이긴 뒤 올리기·계단·지켜보고 들어가기는 실전 신호 쪽 계산이 없어 연습 전용 — 실전 연결은 막음
                return {'ok': False, 'error': '이 데스크는 연습 전용이에요 (실전 연결 안 됨)'}
        if name != _live.get('desk'):
            import time as _t
            _book_now('연결 바꿈')                                   # [2026-12-30] 바꾸기 전 세션을 장부에
            _live['since'] = int(_t.time()); _live['stopped'] = ''   # 연결 바뀌면 시간·집계 새로
            _live['paused'] = False; _live['stop_after_win'] = False
        _live['desk'] = name
        _save()
        return {'ok': True, 'live': name}


def _bot(action):
    """봇 전체 명령(모바일 봇 칸과 같은 경로). HL만 모드(동시 아님)에선 HL 정지 = 봇 정지라서 같이 보낸다."""
    try:
        from services import remote_desk
        from core.realtime import socketio
        out = remote_desk.command({'action': action})
        socketio.emit('desk', out)
    except Exception as e:
        print(f'[practice] 봇 명령 {action} 실패: {e}')


def live_ctl(action):
    """[2026-12-29 사용자] 실전 카드 버튼: pause(HL 바로 정지) · resume · winStop_on/off(회수 끝나면 정지).
    동시 모드가 아니면(봇이 HL만 걸면) HL 정지/재개가 곧 봇 정지/재개 — 안 그러면 봇이 '배팅중'인 채 아무것도 안 걸어 혼란."""
    with _lock:
        both = True   # 색·HL 분리: 이 버튼은 언제나 HL만
        if action == 'pause':
            _live['paused'] = True; _live['stop_after_win'] = False
        elif action == 'resume':
            _live['paused'] = False; _live['stop_after_win'] = False; _live['stopped'] = ''
        elif action == 'winStop_on':
            _live['stop_after_win'] = True
        elif action == 'winStop_off':
            _live['stop_after_win'] = False
        else:
            return {'ok': False, 'error': 'action'}
        _save()
    _after_live_change()
    return {'ok': True, 'paused': bool(_live['paused']), 'stop_after_win': bool(_live['stop_after_win']), 'bot': None}


def mirror_winstop(on):
    """모바일 봇 칸 'STOP ON WIN'을 눌렀는데 HL만 모드면 그건 HL '회수 끝나면 정지'를 뜻함 → 같이 맞춘다."""
    if _live.get('desk') and not _live.get('both'):
        with _lock:
            _live['stop_after_win'] = bool(on); _save()
        _after_live_change()


def _hl_stop_alert():
    """[2026-12-31 사용자] HL '회수 끝나면 정지'로 실제 멈춘 순간 텔레그램 알림."""
    name = _live.get('desk')

    def run():   # 잠금 안에서 불리므로 다른 잠금(데스크)을 잡는 일은 따로 돌린다
        try:
            from services import stop_alert
            stop_alert.hl_stopped(name)
        except Exception as e:
            print(f'[practice] HL 멈춤 알림 오류: {e}')
    import threading as _th
    _th.Thread(target=run, daemon=True).start()


def _after_live_change():
    """회수가 안 걸려 있으면 '회수 끝나면 정지'는 바로 정지로. 봇이 다음 신호를 새로 받게 가벼운 판 갱신."""
    with _lock:
        if _live.get('stop_after_win') and _live.get('desk'):
            if _real_seq()[0] <= 0:
                _live['paused'] = True; _live['stop_after_win'] = False; _save()
                _hl_stop_alert()
    try:
        from services.prediction import service as _ps
        _ps.refresh_lite()
    except Exception:
        pass


def _live_stats(rs):
    rs = [x for x in rs if x.get('sent') is not False]
    done = [x for x in rs if x.get('delta') is not None]
    wins = sum(1 for x in done if float(x['delta']) > 0)
    run = mx = 0
    for x in done:
        run = 0 if float(x['delta']) > 0 else run + 1
        mx = max(mx, run)
    return {'bets': len(rs), 'done': len(done), 'wins': wins, 'rate': round(wins * 100.0 / len(done), 1) if done else None,
            'pl': int(sum(float(x['delta']) for x in done)), 'max_lose': mx, 'lose_run': run,
            'max_amt': max([int(x.get('amount') or 0) for x in rs] or [0]), 'wagered': int(sum(int(x.get('amount') or 0) for x in rs))}


def _book_now(note=''):
    """[2026-12-30 사용자 'HL 수익 저장할 곳'] 지금 세션(since 이후 실제 건 판)을 장부에 한 줄로 적는다. 건 판이 없으면 안 적음. _lock 안에서 부른다."""
    import time as _t
    since = int(_live.get('since') or 0)
    rows = [r for r in (_live.get('rows') or []) if int(r.get('at') or 0) >= since * 1000 and r.get('sent') is not False]
    if not rows:
        return None
    st = _live_stats(rows)
    row = {'since': since, 'until': int(_t.time()), 'desk': _live.get('desk'), 'pl': int(st.get('pl') or 0), 'bets': int(st.get('bets') or 0),
           'wins': int(st.get('wins') or 0), 'max_lose': int(st.get('max_lose') or 0), 'max_amt': int(st.get('max_amt') or 0), 'note': str(note or '')[:40]}
    _live.setdefault('books', []).append(row)
    _live['books'] = _live['books'][-200:]
    return row


def live_book(note=''):
    """[2026-12-30 사용자] HL 수익 저장: 지금 세션을 장부에 적고 집계만 0부터(기록·연결은 그대로)."""
    import time as _t
    with _lock:
        row = _book_now(note)
        _live['since'] = int(_t.time()); _live['stopped'] = ''
        _save()
    return {'ok': True, 'saved': row, 'books': list(_live.get('books') or [])[-30:]}


def live_reset():
    """[2026-12-29 사용자] 실전 금액 리셋: 기록 비우고 경과 시간 0부터. [2026-12-30] 비우기 전에 장부에 먼저 적는다."""
    import time as _t
    with _lock:
        _book_now('리셋')
        _archive_rows(_live.get('rows') or [])   # 리셋해도 색 손익 계산용 HL 손익은 남긴다
        _live['rows'] = []; _live['since'] = int(_t.time()); _live['stopped'] = ''
        _save()
    return {'ok': True}


def live_goal(target=None, limit=None):
    """목표 수익·손실 한도 (C). 0 이면 없음."""
    with _lock:
        for k, v in (('target', target), ('limit', limit)):
            if v is None:
                continue
            try:
                _live[k] = max(0.0, round(float(v), 2))
            except (TypeError, ValueError):
                pass
        _live['stopped'] = ''
        _save()
        return {'ok': True, 'target': _live.get('target') or 0, 'limit': _live.get('limit') or 0}


def _pl_since():
    since = int(_live.get('since') or 0) * 1000
    return sum(float(r.get('delta') or 0) for r in (_live.get('rows') or []) if r.get('delta') is not None and int(r.get('at') or 0) >= since)


def _check_goal():
    """결과가 들어올 때마다: 목표 수익에 닿거나 손실 한도를 넘으면 봇을 멈춘다 (pause)."""
    tgt = float(_live.get('target') or 0) * 10000; lim = float(_live.get('limit') or 0) * 10000
    pl = _pl_since()
    why = ''
    if tgt > 0 and pl >= tgt:
        why = f'목표 {_live["target"]}C 달성 (+{pl / 10000:.2f}C)'
    elif lim > 0 and pl <= -lim:
        why = f'손실 한도 {_live["limit"]}C 넘음 ({pl / 10000:.2f}C)'
    if not why or _live.get('stopped'):
        return
    try:
        _live['paused'] = True; _live['stop_after_win'] = False   # HL만 정지 (색은 모바일 봇 칸에서 따로)
        _live['stopped'] = why
        _save()
        try:
            from services.prediction import service as _ps
            _ps.refresh_lite()
        except Exception:
            pass
        try:
            from services import bet_log
            bet_log.add_event(f'HL 실전 멈춤 · {why}', 0)
        except Exception:
            pass
    except Exception as e:
        print(f'[practice] 실전 목표 멈춤 실패: {e}')


def live_signal(next_gid):
    """[2026-12-29 사용자] 봇이 따라갈 신호: 연결된 데스크가 다음 블록 next_gid 에 뭘 얼마나 걸지 (읽기만).
    없으면 {'desk': None}. 신호가 없는 판(정배 아님·배당 제외·성공뒤 조건 미달)은 pick None."""
    name = _live.get('desk')
    if not name:
        return {'desk': None}
    with _lock:
        d = _load().get(name)
    if not d:
        return {'desk': None}
    pz = _pz_for(d)
    # [2026-12-29 사용자] 색과 HL은 완전히 분리: 모바일 START = 색, 실전 카드 = HL. 둘 다 켜면 한 판에 둘 다.
    out = {'desk': name, 'gid': next_gid, 'pick': None, 'why': '', 'on': bool(d.get('on', True)),
           'last': None, 'both': True, 'active': bool(d.get('on', True)) and not bool(_live.get('paused')),
           'since': int(_live.get('since') or 0), 'stop_after_win': bool(_live.get('stop_after_win')),
           'pl_since': hl_pl_since(int(_live.get('since') or 0) * 1000), 'pl_color': _hl_share()}
    rows = d.get('rows') or []
    if rows:
        r = rows[-1]
        out['last'] = {'gid': r.get('gid'), 'pick': r.get('pick'), 'actual': r.get('actual'), 'win': r.get('win'),
                       'delta': r.get('delta'), 'amount': r.get('amount'), 'rate': r.get('rate'), 'kind': r.get('kind')}
    out['paused'] = bool(_live.get('paused')); out['stop_after_win'] = bool(_live.get('stop_after_win'))
    if _live.get('paused'):
        out['why'] = 'HL 정지 중 (실전 카드)'; return out
    if not next_gid:
        out['why'] = '다음 블록 번호 없음'; return out
    try:
        from services.game_state import state as _gs
        prev = _gs.card(next_gid - 1)
    except Exception:
        prev = None
    if not prev:
        out['why'] = '직전 카드 아직 없음'; return out
    out['prev'] = (prev.get('label') or '') + (prev.get('suit') or '')
    hp = hilo_pick(prev)
    if hp and pz.get('after_win'):
        pp = _gs.card(next_gid - 2); fav = hilo_fav(pp)
        if not (fav and hilo_result(fav, pp, prev)[0]):
            hp = None; out['why'] = '직전 판이 정배 성공이 아님'
    if hp and pz.get('rep_next'):
        # [2027-01-01 발견] 연습 데스크는 '같은 숫자 연속 뒤 한 장 쉼'을 지키는데 실전 신호에는 빠져 있었다 → 실전도 같이 쉼
        pp = _gs.card(next_gid - 2)
        if pp and not pp.get('joker') and not prev.get('joker') and pp.get('number') == prev.get('number'):
            hp = None; out['why'] = '같은 숫자 연속 뒤 1판 쉼'
    if hp and pz.get('rep_nums') and _rep_pair(next_gid, pz['rep_nums']):
        hp = None; out['why'] = f"{prev.get('label') or prev.get('number')}·{prev.get('label') or prev.get('number')} 뒤 1판 쉼"
    if hp and pz.get('jk_rest') and _joker_recent(next_gid, pz['jk_rest']):
        hp = None; out['why'] = f"조커 뒤 {int(pz['jk_rest'])}장 쉼"
    if not hp:
        out['why'] = out['why'] or '정배 없는 카드(6~9·2·A)'; return out
    hr = HILO_RATE[hp][prev['number']]
    if pz.get('only') and hr not in pz['only']:
        out['why'] = f'배당 {hr} 은 안 함'; return out
    if pz.get('low_skip') is not None:
        lc = _low_count(next_gid)
        if lc is not None and lc <= int(pz['low_skip']):
            out['why'] = f'앞 15장에 낮은 카드 {lc}장뿐 → 쉼'; return out
    rloss, rn = _real_seq()
    if pz.get('rec_only') and rloss > 0 and hr not in pz['rec_only']:
        out['why'] = f'회수 중엔 {"/".join(str(x) for x in pz["rec_only"])}만 · 배당 {hr} 건너뜀 (회수 대기 {round(rloss, 2)}C)'; return out
    amt = _hilo_amount(d, pz, hr, real=True)
    if amt is None:
        out['why'] = '금액 없음'; return out
    if pz.get('cap') and rn >= int(pz['cap']):
        out['giveup'] = True   # 실제 연패가 한도에 닿음 → 이번 판은 0.5C 부터 (기록에 포기 표시)
    won = int(round(amt * 10)) * 1000   # 원 단위: 게임 금액칸에 맞춰 1,000원 단위로 반올림 (2.17C → 22,000원)
    out.update(pick=hp, rate=hr, amount=round(amt, 2), amount_won=won,
               seq_loss=round(rloss, 2), seq_n=rn, desk_seq_loss=round(float(d.get('seq_loss') or 0), 2), balance=round(float(d.get('balance') or 0), 2))
    return out


def live_log(row):
    """실제 봇이 하이로우에 건 기록 한 줄 (gid·pick·amount_won·result·delta_won). 최근 300개."""
    try:
        gid = int(row.get('gameID') or 0)
    except (TypeError, ValueError):
        return None
    if gid <= 0:
        return None
    with _lock:
        rows = _live.setdefault('rows', [])
        clean = {'gid': gid, 'pick': row.get('pick') or row.get('color'), 'amount': int(row.get('amount') or 0),
                 'result': row.get('result') or '', 'delta': row.get('delta'), 'at': int(row.get('at') or 0),
                 'desk': _live.get('desk'), 'sent': row.get('sent') is not False}
        try:
            if row.get('rate'):
                clean['rate'] = float(row.get('rate'))
        except (TypeError, ValueError):
            pass
        # 이 판이 '한도 뒤 새 출발(0.5C)'이면 그 앞 연패는 포기로 끊김 — 다음 금액 계산이 그 앞으로 못 올라가게 표시
        try:
            pz = _pz_for(_load().get(_live.get('desk')) or {})
            _l, _n = _real_seq()
            if pz.get('cap') and _n >= int(pz['cap']) and int(row.get('amount') or 0) <= int(float(pz.get('martin') or 0.5) * 10000):
                clean['giveup'] = True
        except Exception:
            pass
        for i, old in enumerate(rows):
            if old.get('gid') == gid:
                rows[i] = {**old, **{k: v for k, v in clean.items() if v not in (None, '', 0) or k == 'delta' and v is not None}}
                break
        else:
            rows.append(clean)
        if len(rows) > 300:
            _archive_rows(rows[:-300])
        _live['rows'] = rows[-300:]
        _save()
        if clean.get('delta') is not None:
            _check_goal()
        return clean


def live_mark_unsent(gid_from, gid_to, note=''):
    """[2026-12-31 사용자] 사이트 기록과 대조해 '실제로는 안 걸린' 판들을 못 걸음으로 바로잡는다 (gid 범위, 양끝 포함).
    못 걸음(sent False) 판은 수익·건수·다음 금액 계산에서 빠진다. 돌려줌: 바꾼 판 수."""
    try:
        a, b = int(gid_from), int(gid_to)
    except (TypeError, ValueError):
        return {'ok': False, 'error': '블록 번호가 아니에요'}
    if a <= 0 or b < a or b - a > 2000:
        return {'ok': False, 'error': '범위가 이상해요'}
    n = 0
    with _lock:
        for r in _live.get('rows') or []:
            g = int(r.get('gid') or 0)
            if a <= g <= b and r.get('sent') is not False:
                r['sent'] = False; r['delta'] = None; r['void'] = str(note or '사이트 기록에 없음')[:60]
                r.pop('filled', None); r.pop('giveup', None)
                n += 1
        if n:
            _save()
    return {'ok': True, 'changed': n}


def live_summary(full=False):
    """[2026-12-29 사용자] 실전 카드용: 실제 건 기록(연습 데스크 기록과 회차로 합쳐 직전 카드·배당·결과 카드까지) + 오늘/전체 성적 + 보유·세션 수익."""
    rows = list(_live.get('rows') or [])
    today = _today()
    name = _live.get('desk')
    drows = {}
    if name:
        with _lock:
            d = _load().get(name) or {}
        for r in d.get('rows') or []:
            drows[int(r.get('gid') or 0)] = r
    # [2026-12-29 사용자 "수익이 안 맞는구나"] 봇이 결과를 못 보낸 건(서버 재시작 등)은 데스크의 그 판 결과로 채워 넣는다 (실제 건 금액 × 배당)
    filled = False
    with _lock:
        for r in _live.get('rows') or []:
            if r.get('delta') is None and r.get('sent') is not False:
                gid = int(r.get('gid') or 0); dr = drows.get(gid)
                if not (dr and dr.get('win') is not None and dr.get('rate')):
                    # 데스크도 그 판을 놓쳤으면(서버 재시작) 카드 자체로 판정
                    try:
                        from services.game_state import state as _gs
                        pv, cu = _gs.card(gid - 1), _gs.card(gid)
                        if pv and cu and r.get('pick') in ('HI', 'LO'):
                            w, rt = hilo_result(r['pick'], pv, cu)
                            dr = {'win': w, 'rate': rt, 'actual': (cu.get('label') or '') + (cu.get('suit') or '')}
                    except Exception:
                        dr = None
                if dr and dr.get('win') is not None and dr.get('rate'):
                    amt = int(r.get('amount') or 0)
                    r['delta'] = int(round(amt * (float(dr['rate']) - 1))) if dr['win'] else -amt
                    r['result'] = r.get('result') or dr.get('actual') or ''
                    r['filled'] = True; filled = True
        if filled:
            _save()
        rows = list(_live.get('rows') or [])
    out_rows = []
    # [2027-01-01 사용자 "실전기 OX 전체 보기는 왜 전체가 안 나와"] 화면은 300판까지 펼치는데 서버가 40판만 줬다 → 'OX 전체'를 열었을 때(full)는 저장된 300판을 다 준다
    for r in rows[-(300 if full else 60):]:
        dr = drows.get(int(r.get('gid') or 0)) or {}
        out_rows.append({**r, 'prev': dr.get('prev'), 'rate': dr.get('rate'), 'actual': dr.get('actual') or r.get('result'),
                         'fav': dr.get('fav'), 'rate_hi': dr.get('rate_hi'), 'rate_lo': dr.get('rate_lo'), 'desk_amount': dr.get('amount'),
                         'win': (None if r.get('delta') is None else float(r.get('delta')) > 0),
                         'day': _day_of(r.get('at'))})

    # [2027-01-01 20:30 사용자 "실전 OX 도 연결이 되어 있을 때 배팅 중이 아니라면 표시는 하되 흐리게 — 결과를 내가 알 수 있게"]
    #   연결한 뒤로 연결 데스크(연습)는 걸었는데 실전은 안 건 판 → ghost (흐린 O/X). 수익·건수·연패·다음 금액 계산에는 안 들어간다(rows 와 따로 줌).
    ghost = []
    if name:
        try:
            since_ts = float(_live.get('since') or 0)
            real = {int(r.get('gid') or 0) for r in rows}
            src = desk_rows(name, 600) if full else list(d.get('rows') or [])
            for r in src:
                g = int(r.get('gid') or 0)
                if r.get('kind') != 'bet' or r.get('win') is None or g in real or float(r.get('t') or 0) < since_ts:
                    continue
                ghost.append({'gid': g, 'pick': r.get('pick'), 'rate': r.get('rate'), 'prev': r.get('prev'), 'actual': r.get('actual'), 'fav': r.get('fav'),
                              'rate_hi': r.get('rate_hi'), 'rate_lo': r.get('rate_lo'), 'win': bool(r.get('win')), 'desk_amount': r.get('amount'),
                              'at': int(float(r.get('t') or 0) * 1000), 'ghost': True})
        except Exception as e:
            print(f'[practice] 실전 안 건 판 표시 오류: {e}')
            ghost = []

    stats = _live_stats
    money = {}
    try:
        from services import remote_desk as _rd
        st = _rd.public() or {}
        money = {k: st.get(k) for k in ('tableMoney', 'sessionProfit', 'hlProfit', 'running', 'paused', 'betState', 'computer', 'stopAfterWin') if k in st}
    except Exception:
        pass
    all_rows = [{**r, 'day': _day_of(r.get('at'))} for r in rows]
    since = int(_live.get('since') or 0)
    with _lock:
        dl = (_load().get(name) if name else None) or {}
    pz_live = _pz_for(dl) if name else {}
    return {'desk': name, 'rows': out_rows[-(300 if full else 40):], 'ghost': ghost[-(300 if full else 40):],
            'today': stats([r for r in all_rows if r['day'] == today]),
            'total': stats([r for r in all_rows if int(r.get('at') or 0) >= since * 1000]), 'money': money,
            'since': since, 'target': _live.get('target') or 0, 'limit': _live.get('limit') or 0, 'stopped': _live.get('stopped') or '',
            'both': bool(_live.get('both')), 'paused': bool(_live.get('paused')), 'stop_after_win': bool(_live.get('stop_after_win')),
            'cap': (int(_live['cap']) if _live.get('cap') else (int(pz_live.get('cap')) if pz_live.get('cap') else None)), 'cap_default': pz_live.get('cap'),
            'cap_table': cap_table(dl, pz_live) if name else {},
            'books': list(_live.get('books') or [])[-30:]}


def _day_of(at):
    try:
        import datetime as _dt
        t = float(at or 0); t = t / 1000 if t > 1e11 else t
        return _dt.datetime.fromtimestamp(t, _KST).strftime('%Y-%m-%d')
    except Exception:
        return ''


def summary():
    with _lock:
        desks = _load()
        out = []
        # 예전에 적힌 줄(조합 값이 없던 때)은 최근 블록 기록에서 찾아 붙인다
        _mx = {}
        for _r in list(_rows):
            try:
                if _r.get('combo_w') is not None: _mx[int(_r.get('gid') or 0)] = _mix_of(_r)
            except (TypeError, ValueError, AttributeError):
                pass
        def _mixk(r):
            if r.get('hilo') or r.get('rate'): return {}
            if r.get('cw') is not None: return {k: r.get(k) for k in ('cw', 'c1', 'aw')}
            try:
                return _mx.get(int(r.get('gid') or 0)) or {}
            except (TypeError, ValueError):
                return {}
        for d in desks.values():
            _roll_day(d, _today())
            rows = d.get('rows') or []
            out.append({
                'name': d['name'], 'title': re.sub(r'\(14-\d\)?$', '', d['name']), 'no': str(d.get('no') or ''), 'old_no': str(d.get('old_no') or ''), 'kind': _kind(d),
                'fixed': bool(engine.PRESETS.get(d.get('preset') or 'server', {}).get('fixed')), 'on': bool(d.get('on', True)), 'note': d.get('note', ''),
                'preset': d.get('preset') or 'server', 'preset_label': engine.PRESETS.get(d.get('preset') or 'server', {}).get('label', '지금 설정 그대로'),
                'preset_desc': engine.PRESETS.get(d.get('preset') or 'server', {}).get('desc', ''), 'spec': desk_spec(d), 'plan_name': d.get('plan_name'), 'plan': d['plan'],
                'pyo_log': (d.get('pyo_log') or [])[-15:] if d.get('pyo_log') is not None or d.get('preset') in ('pyo1', 'pyo2') else None, 'pyo_now': d.get('pyo_now'),
                'start': d['start'], 'balance': round(d['balance'], 2), 'refills': int(d.get('refills') or 0),
                'total_pl': round(float(d.get('pl') or 0), 2),
                'step': d['step'], 'next_amount': d['plan'][d['step']] if d['step'] < len(d['plan']) else None,
                'lose_run': d['lose_run'], 'max_lose': d['max_lose'], 'bets': d['bets'], 'wins': d['wins'],
                'rate': round(d['wins'] * 100.0 / d['bets'], 1) if d['bets'] else None,
                'downs': d['downs'], 'l4': d['l4'], 'l6': d['l6'],
                'today': {'date': d['day'], 'pl': round(d['day_pl'], 2), 'bets': d['day_bets'], 'wins': d['day_wins'],
                          'downs': d['day_downs'], 'max_lose': d['day_max_lose'], 'max_amt': round(float(d.get('day_max_amt') or 0), 2)},
                'max_amt': round(float(d.get('max_amt') or 0), 2), 'seq_loss': round(float(d.get('seq_loss') or 0), 2),
                'seqs': (d.get('seqs') or [])[-15:], 'cur_seq': d.get('cur_seq'),
                'days': d.get('days') or {},
                'recent': [{'gid': r.get('gid'), 'kind': r.get('kind'), 'pick': r.get('pick'), 'actual': r.get('actual'),
                            'win': r.get('win'), 'amount': r.get('amount'), 'delta': r.get('delta'), 'balance': r.get('balance'),
                            'step': r.get('step'), 'down': r.get('down') or r.get('kind') == 'down', 't': r.get('t'),
                            'rate': r.get('rate'), 'prev': r.get('prev'), 'fav': r.get('fav'), 'rate_hi': r.get('rate_hi'), 'rate_lo': r.get('rate_lo'),
                            'hilo': r.get('hilo'), 'lost': r.get('lost'), 'need': r.get('need'), 'dir': r.get('dir'), **_mixk(r)} for r in rows[-30:]],
                # 쉰 블록(안 건 판): 화면이 건 판과 블록 번호순으로 섞어 흐린 칸으로 그린다. 옛 화면·콘솔은 이 칸을 안 읽어 그대로다.
                'rest': ([dict({k: r.get(k) for k in ('gid', 'kind', 'pick', 'actual', 'win', 'dir', 'why', 't')}, **_mixk(r)) for r in (d.get('ghost') or [])[-60:]]
                         if engine.PRESETS.get(d.get('preset') or 'server', {}).get('ox_rest') else None),
                'last_gid': d.get('last_gid') or 0, 'created': d.get('created'),
            })
        # [2026-12-31] 번호순: rb-1, rb-2 … 다음 hl-1, hl-2 …
        out.sort(key=lambda x: (0 if x['kind'] == 'rb' else 1, _no_key(x.get('no'))[1]))
        return out


def create(name, start=100, plan='home', note='', preset='server'):
    name = str(name or '').strip()[:20]
    if not name:
        return {'ok': False, 'error': '이름이 없어요'}
    try:
        start = float(start)
    except (TypeError, ValueError):
        start = 100.0
    if start <= 0:
        start = 100.0
    with _lock:
        desks = _load()
        if name in desks:
            return {'ok': False, 'error': '같은 이름이 있어요'}
        if len(desks) >= 40:
            return {'ok': False, 'error': '연습 데스크는 40개까지'}
        if preset in engine2.FIXED and plan == 'home':
            plan = 'bot'   # 고정 설정 데스크는 봇 금액표로
        desks[name] = _new(name, start, plan, note, preset)
        _number_desks(desks)
        _save()
    return {'ok': True}


def reset(name, start=None, plan=None):
    with _lock:
        desks = _load()
        d = desks.get(name)
        if not d:
            return {'ok': False, 'error': '없는 데스크'}
        desks[name] = _new(name, float(start) if start else d['start'], plan if plan else (d.get('plan_name') if d.get('plan_name') != 'custom' else d['plan']), d.get('note', ''), d.get('preset') or 'server')
        desks[name]['no'] = d.get('no')   # 번호는 그대로
        if d.get('old_no'): desks[name]['old_no'] = d['old_no']
        desks[name]['last_gid'] = d.get('last_gid') or 0   # 지난 블록은 다시 안 셈
        desks[name]['on'] = bool(d.get('on', True))
        _save()
    return {'ok': True}


def reset_all():
    """[사용자 요청 2026-12-29] 모든 데스크를 시작 금액·0단계로 (오늘 기록 포함 초기화, 멈춤 상태는 유지)."""
    with _lock:
        desks = _load()
        for name, d in list(desks.items()):
            nd = _new(name, d['start'], d.get('plan_name') if d.get('plan_name') != 'custom' else d['plan'], d.get('note', ''), d.get('preset') or 'server')
            nd['last_gid'] = d.get('last_gid') or 0
            nd['on'] = bool(d.get('on', True))
            desks[name] = nd
        _save()
    return {'ok': True, 'n': len(desks)}


def run_all(on):
    """[사용자 요청 2026-12-29] 모든 데스크 한꺼번에 멈춤/재개."""
    with _lock:
        desks = _load()
        for d in desks.values():
            d['on'] = bool(on)
        _save()
    return {'ok': True, 'n': len(desks), 'on': bool(on)}


def run(name, on):
    """[사용자 요청 2026-12-28] 연습 켜고 끄기. 끄면 그동안 블록은 안 셈(단계·잔고 그대로 멈춤)."""
    with _lock:
        desks = _load()
        d = desks.get(name)
        if not d:
            return {'ok': False, 'error': '없는 데스크'}
        d['on'] = bool(on)
        _save()
    return {'ok': True, 'on': d['on']}


def remove(name):
    with _lock:
        desks = _load()
        if name not in desks:
            return {'ok': False, 'error': '없는 데스크'}
        desks.pop(name)
        if not desks:
            desks['연습'] = _new('연습', 100, 'home')
        _save()
    return {'ok': True}


def _reset_for_test():
    global _desks
    with _lock:
        _desks = None
        _live.clear(); _live.update({'desk': None, 'rows': [], 'books': []})   # 실전 연결 상태도 테스트마다 초기화


def line():
    """텔레그램 정기 보고용 한 줄 (데스크마다). 없으면 ''."""
    try:
        parts = []
        for x in summary():
            t = x['today']
            parts.append(f"🧪 연습 {x['name']}{'' if x['on'] else '(멈춤)'}: 잔고 {x['balance']:.1f}C (오늘 {t['pl']:+.1f}C {t['wins']}/{t['bets']} · 다운 {t['downs']} · 최장 {t['max_lose']}) · {x['step']}단계")
        return '\n'.join(parts)
    except Exception:
        return ''


def presets():
    return [{'key': k, 'label': v['label'], 'desc': v['desc']} for k, v in engine.PRESETS.items()]


def _kind(d):
    """데스크 종류: 'hl'(HI/LO 데스크) · 'rb'(색 데스크)."""
    return 'hl' if engine.PRESETS.get(d.get('preset') or 'server', {}).get('hilo') else 'rb'


def _no_key(no):
    """번호 정렬 키: 'rb-3' → ('rb', 3, 0) · 옛 번호 14 / '14-1' → ('', 14, 1)."""
    t = str(no or '').split('-')
    if t and t[0] in ('rb', 'hl'):
        return (t[0], int(t[1]) if len(t) > 1 and t[1].isdigit() else 999, 0)
    return ('', int(t[0]) if t and t[0].isdigit() else 999, int(t[1]) if len(t) > 1 and t[1].isdigit() else 0)


def _number_desks(desks):
    """[2026-12-31 사용자 "rb-1 이런 식, hl-1 이런 식으로"] 색 데스크는 rb-1, rb-2 … · HL 데스크는 hl-1, hl-2 … 로 따로 번호를 매긴다.
    한 번 받은 번호는 이름이 바뀌거나 다른 데스크가 지워져도 그대로. 새 데스크는 그 종류의 가장 큰 번호 + 1.
    옛 번호(1~19, 14-1 등)는 old_no 로 남겨 화면에 '옛 14-1번'으로 같이 보여 준다 — 옛 번호 순서대로 새 번호를 준다."""
    for kind in ('rb', 'hl'):
        mine = [d for d in desks.values() if _kind(d) == kind]
        used = [_no_key(d.get('no'))[1] for d in mine if str(d.get('no') or '').startswith(kind + '-')]
        nxt = (max(used) if used else 0) + 1
        todo = [d for d in mine if not str(d.get('no') or '').startswith(kind + '-')]
        todo.sort(key=lambda d: (_no_key(d.get('no'))[1:] if d.get('no') else (10 ** 6, 0), float(d.get('created') or 0)))
        for d in todo:
            if d.get('no') and not d.get('old_no'):
                d['old_no'] = str(d['no'])
            d['no'] = f'{kind}-{nxt}'; nxt += 1


def ensure_defaults():
    """[3단계] 처음엔 비교용 데스크 묶음을 자동으로 만들어 둔다 (이미 있으면 안 만듦)."""
    with _lock:
        desks = _load()
        # [사용자 요청 2026-12-29] '하이로우'라는 말은 빼기 → 데스크 이름도 HL로 (실전 연결 이름도 같이)
        for n in [n for n in list(desks) if n.startswith('하이로우')]:
            nn = 'HL' + n[len('하이로우'):]
            if nn in desks:
                desks.pop(n); continue
            d = desks.pop(n); d['name'] = nn; desks[nn] = d
            if _live.get('desk') == n:
                _live['desk'] = nn
            _save()
        if _live.get('desk') and not _live.get('since'):
            # [2026-12-29 사용자 "시간은 왜 저렇게"] 연결 시각 기록이 이번 배포부터라 0분으로 보이던 것 → 첫 실제 건 시각(없으면 지금)부터 센다
            import time as _t
            ats = [int(r.get('at') or 0) for r in (_live.get('rows') or []) if r.get('at')]
            _live['since'] = int(min(ats) / 1000) if ats else int(_t.time())
            _save()
        gone = [n for n, x in desks.items() if n in ('하이로우정액', '하이로우2번회수', '하이로우3번회수') or x.get('preset') in ('hilo_flat', 'hilo_split2', 'hilo_split3')]
        for n in gone:   # [2026-12-29 사용자] 정액·나눠회수 데스크는 없앰
            desks.pop(n)
        if gone: _save()
        desks = _load()
        for key, name in (('arrow12', '화살표12'), ('sz_rest', '짧은줄쉼'), ('sz_recv', '짧은줄역방향'), ('sz_auto', '짧은줄자동'), ('sz_nolose', '1등연패무시'), ('color_mom', '색몰림'), ('pyo1', '표마왕규칙'), ('pyo2', '표마왕규칙2'), ('gray3', '회색선3'), ('gray2', '회색선2'), ('graph1', '그래프규칙'), ('auto_base', '지금설정자동'), ('hilo_boost', 'HL마틴'), ('hilo_r15', 'HL1.5만'), ('hilo_perrate', 'HL배당별'), ('hilo_r15cap4', 'HL1.5만4단계'), ('hilo_no12cap4', 'HL1.2제외4단계'), ('hilo_no12cap4_low', 'HL1.2제외+낮은카드쉼'), ('hilo_r15rec5', 'HL1.5회수5단계'), ('hilo_r15rec5_win', 'HL1.5회수5단계성공뒤'), ('hilo_r15rec5_rep', 'HL1.5회수5단계같은숫자쉼'), ('hilo_r15rec4_rep_jk3_1c', 'HL1.5회수4단계1C조커쉼'), ('hilo_paroli', 'HL이긴뒤올리기'), ('hilo_stair', 'HL계단'), ('hilo_wait2', 'HL2패본뒤들어가기'), ('hilo_once', 'HL한번만회수'), ('hilo_cap4', 'HL4단계한도'), ('hilo_cap4_even', 'HL4단계한도본전(14-1)'), ('hilo_cap4_even_jk3', 'HL4단계한도본전조커뒤3장쉼(14-2)'), ('hilo_cap4_jk3', 'HL한도조커쉼0.5먹기(14-3)'), ('hilo_cap4_jk3_rep', 'HL조커쉼+55·JJ쉼(14-4)'), ('hilo_winm', 'HL성공뒤'), ('recv_only', '역방향고정')):
            if name not in desks and not any(x.get('preset') == key for x in desks.values()):
                desks[name] = _new(name, 100, engine.PRESETS.get(key, {}).get('plan') or 'home', '', key)
        # [2026-12-31 사용자] 고정 설정 데스크(다운 0 조합) — 봇 금액표(8단계 89.5C)로
        for key, (label, _desc, _diff) in engine2.FIXED.items():
            if not any(x.get('preset') == key for x in desks.values()):
                nm = label[:20]
                if nm in desks:
                    nm = key
                desks[nm] = _new(nm, 100, 'bot', '', key)
        # [2027-01-01 사용자 "금액을 조정 — 내 14번처럼"] 금액 방식이 바뀐 데스크는 옛 금액으로 쌓인 회수 대기를 한 번 지운다
        #   (안 지우면 바뀐 첫 판에 옛 손실 수십~수백 C 를 한꺼번에 되찾으려 함). 잔고·성적 기록은 그대로 둠.
        for x in desks.values():
            av = engine.PRESETS.get(x.get('preset') or 'server', {}).get('amt_v')
            if av and x.get('amt_v') != av:
                x['seq_loss'] = 0.0; x['seq_n'] = 0; x['cur_seq'] = None; x['by_rate'] = {}
                x['max_amt_old'] = x.get('max_amt'); x['max_amt'] = 0.0; x['day_max_amt'] = 0.0
                x['amt_v'] = av; x['amt_since'] = datetime.now(_KST).strftime('%m-%d %H:%M')
        _number_desks(desks)
        _save()
