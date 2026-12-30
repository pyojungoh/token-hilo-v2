"""분위기·교체 알림을 텔레그램으로 보낸다 (메뉴 텔레그램 칸의 봇·채팅방 사용).

지난 흐름을 알려 주는 보고일 뿐, 다음 판 예측이 아니다.
  🛑 멈춤 경고   : 종합 최근 10번 중 3승 이하, 또는 지금 4연패 이상
  ⚠️ 분위기 나빠짐: 분석기 21개 전체 최근 20판 승률이 100판보다 8%p 넘게 낮음
  💀 사망       : 오늘 조합이 고른 뒤 자기 최고 연패를 넘음
  🚨 교체하세요 : 사망 3개 이상이면 무조건 (교체될 때까지 10분마다, 리시버 ON 중엔 무시)
  🔁 교체 고려   : 종합이 최근 20판 안에 4연패 이상을 2번 / 종합에 쓰는 조합이 2개 이하
  🔄 리시버 ON 고려 / ✅ 정상 흐름 회복 중(리시버 OFF 고려) / ⚠️ 실제 채굴 4연속 실패(역방향 중) / 🔥 리시버 연승
  ※ 리시버 ON 중에는 리시버 관련 알림과 리시버 정기 보고만 보낸다
  🔥 연승 올라옴 : 경고 뒤 종합이 3연승 (사용자 기준 회복 분위기, 기록용)
  ✅ 분위기 회복 : 경고 뒤 상태가 '좋음'(오늘 조합 55%↑·분석기 평소 이상·사망 1개 이하·종합 10번 6승↑)일 때만
  ⏰ 교체 후 1시간 / 📊 1시간마다 정기 보고
같은 종류는 10분에 한 번만, 교체 직후 10분은 교체 알림을 보내지 않는다.

[2026-12-21 사용자 요청: 쓸데없는 알림 줄이기]
  · 안 보냄: ⚠️ 분위기 나빠짐(분석기 21개 전체라 조합과 상관없음), 🔥 연승 올라옴(기록용), ✅ 분위기 회복, 🔥 리시버 연승
  · 조합전환 켜져 있으면 안 보냄: 🔄 조합% 전환 한 번 한 번(화면·배팅 로그에는 남음), 🔄 리시버 ON 고려, ✅ 리시버 OFF 고려, 🛑 멈춤 경고(쉬는 구간 알림이 대신)
  · 자동 교체(30분·사망) 켜져 있으면 안 보냄: 💀 사망 하나하나, 🚨 교체하세요, 🔁 교체 고려, ⏰ 교체 후 1시간 (자동으로 바꾸고 그 결과를 알려 줌)"""
import threading
import time

import requests

COOLDOWN = 600
DEAD_SWAP = 3   # 사망한 조합이 이만큼 되면 무조건 교체 알림
REPORT_EVERY = 3600
# [사용자 요청 2026-12-30 "텔레그램 싹 정리"] 서버가 보내는 건 ① 부스트 6연속 실패부터 결과 줄 ② 채굴 기록·잔고 어긋남 뿐.
#  - 📊 정기 보고·⏰ 교체 후 1시간: Claude 매시간 흐름 보고(답안지 포함)와 겹쳐서 끔
#  - 🛑 쉬는 구간/✅ 벗어남: 봇이 알아서 쉬는 거라 알림 끔 (화면·채굴 기록엔 그대로 남음)
SERVER_REPORT = False
CHOP_ALERT = False
_st = {'last': {}, 'dead': set(), 'warned': False, 'since': None, 'since_at': 0.0,
       'hour_sent': None, 'report_at': 0.0}
_lock = threading.Lock()


QUIET = (0, 7)   # [사용자 요청 2026-12-22] 한국 시간 0시~7시에는 이 알림(멈춤·교체·보고 등)을 안 보냄


_REPORT_FILE = None


def _report_file():
    global _REPORT_FILE
    if _REPORT_FILE is None:
        import os
        from config import DATA_DIR
        _REPORT_FILE = os.path.join(DATA_DIR, 'mood_report_at.txt')
    return _REPORT_FILE


def _load_report_at():
    try:
        with open(_report_file(), encoding='utf-8') as f:
            return float(f.read().strip() or 0)
    except (OSError, ValueError):
        return 0.0


def _save_report_at(ts):
    try:
        with open(_report_file(), 'w', encoding='utf-8') as f:
            f.write(str(ts))
    except OSError:
        pass


def _send(token, chat, text):
    from datetime import datetime, timedelta, timezone
    if QUIET[0] <= datetime.now(timezone(timedelta(hours=9))).hour < QUIET[1]:
        return
    try:
        from services.mining_words import convert   # [사용자 요청] 텔레그램 글도 채굴 말투로
        text = convert(text)
    except Exception:
        pass

    def run():
        try:
            requests.post(f'https://api.telegram.org/bot{token}/sendMessage',
                          json={'chat_id': chat, 'text': text}, timeout=10)
        except Exception as e:
            print(f'[mood_alerts] 텔레그램 실패: {e}')
    threading.Thread(target=run, daemon=True).start()


def _bets(cells):
    return [x for x in cells if x in ('O', 'X')]


def _streak(bets):
    if not bets:
        return '', 0
    last = bets[-1]
    n = 0
    for x in reversed(bets):
        if x != last:
            break
        n += 1
    return last, n


def _lose_runs(bets, at_least=4):
    out = cur = 0
    for x in bets + ['O']:
        if x == 'X':
            cur += 1
        else:
            out += cur >= at_least
            cur = 0
    return out


CHOP_N = 15   # 쉬는 구간: 최근 이만큼의 (5개 다수결) 픽 안에서 (30→15: 지난 연패가 오래 남아 계속 울렸음)
CHOP_K = 4    # 정상도 이만큼 이상 연패, 리시버도 이만큼 이상 연패(=정상 연승)가 있으면


def _real_lose_streak():
    """실제 배팅 기록에서 지금 이어지는 연속 실패 수 (결과 안 난 판·조커는 건너뜀)."""
    try:
        from services import bet_log
        rows = bet_log.recent(60)
    except Exception:
        return 0
    n = 0
    for r in rows or []:
        c, res = r.get('color'), r.get('result')
        if c not in ('RED', 'BLACK') or not res or res == 'JOKER':
            continue
        if res == c:
            break
        n += 1
    return n


def _max_run(bets, mark):
    m = c = 0
    for x in bets:
        c = c + 1 if x == mark else 0
        m = max(m, c)
    return m


def _chop_n():
    try:
        from services.prediction import rules as _rules
        return _rules.num('chop_n')
    except Exception:
        return CHOP_N


def chop_state(ox):
    """[사용자 규칙] '이러든 저러든 죽는 구간': 최근 30번(5개 조합 그냥 다수결 픽) 안에
    정상 4연패 이상과 리시버 4연패 이상(=정상 4연승 이상)이 둘 다 있으면 쉬는 구간. (최근 15번 기준)
    → (쉬는 구간인가, 정상 최장 연패, 리시버 최장 연패)"""
    try:   # 메뉴 > 규칙에서 바꾼 숫자
        from services.prediction import rules as _rules
        cn, ck = _rules.num('chop_n'), _rules.num('chop_k')
    except Exception:
        cn, ck = CHOP_N, CHOP_K
    cells = ((ox.get('history') or {}).get('mix_plain') or {}).get('cells') or []
    bets = _bets(cells)[-cn:]
    nmx, rmx = _max_run(bets, 'X'), _max_run(bets, 'O')
    return (len(bets) >= 10 and nmx >= ck and rmx >= ck), nmx, rmx


def _pct(r):
    return '-' if r is None else f'{round(r * 100)}%'


def _verdict(ox, md):
    """지금 상태를 한 단어로: 좋음 / 보통 / 나쁨 (+ 이유). 숫자는 판당 1표·최근 가중 승률."""
    hist = ox.get('history') or {}
    aw, a100 = md.get('ana_w'), md.get('ana_100r')
    cw, c100 = md.get('combo_w'), md.get('combo_100r')
    mb10 = _bets((hist.get('daily_mix') or {}).get('cells') or [])[-10:]
    w10 = mb10.count('O')
    t, n = _streak(_bets((hist.get('daily_mix') or {}).get('cells') or []))
    dead = len(ox.get('daily_retired') or [])
    bad, good = [], []
    if cw is not None and cw <= 0.45:
        bad.append(f'오늘 조합 {_pct(cw)}')
    if dead >= 2:
        bad.append(f'사망 {dead}개')
    if len(mb10) >= 6 and w10 <= 3:
        bad.append(f'종합 최근 {len(mb10)}번 {w10}승')
    if t == 'X' and n >= 3:
        bad.append(f'종합 {n}연패 중')
    if bad:
        return '🔴 나쁨', bad, (aw, a100, cw, c100, mb10, w10, t, n, dead)
    if (cw is not None and cw >= 0.55 and aw is not None and a100 is not None and aw >= a100
            and dead <= 1 and len(mb10) >= 6 and w10 >= 6 and not (t == 'X' and n >= 2)):
        good = [f'오늘 조합 {_pct(cw)}', f'분석기 {_pct(aw)}', f'종합 최근 {len(mb10)}번 {w10}승']
        return '🟢 좋음', good, (aw, a100, cw, c100, mb10, w10, t, n, dead)
    return '🟡 보통', [], (aw, a100, cw, c100, mb10, w10, t, n, dead)


def _arrow(x, base):
    if x is None or base is None:
        return ''
    return ' ↗' if x - base >= 0.05 else (' ↘' if x - base <= -0.05 else '')


def _summary(ox, md):
    """정기 보고: 쉬운 말로 — 상태 한 줄 + 숫자 몇 개."""
    v, why, (aw, a100, cw, c100, mb10, w10, t, n, dead) = _verdict(ox, md)
    excl = ox.get('daily_excluded') or {}
    cold = sum(1 for x in excl.values() if str(x).endswith('연패 중'))
    rv = ox.get('receiver') or {}
    mode = {'lose': '연패 조합(리시버용)', 'pong': '퐁당 조합(리시버용)'}.get(ox.get('daily_mode'), '정상 조합')
    now_s = f"{n}{'연승' if t == 'O' else '연패'}" if n else '-'
    lines = [f"지금 상태: {v}" + (f" ({', '.join(why)})" if why else ''),
             f"• 분석기 전체 승률: {_pct(aw)}{_arrow(aw, a100)} (평소 100판 {_pct(a100)})",
             f"• 오늘 조합 승률: {_pct(cw)}{_arrow(cw, c100)} (평소 100판 {_pct(c100)})",
             f"• 종합 최근 {len(mb10)}번: {w10}승 {len(mb10) - w10}패 · 지금 {now_s}",
             f"• 조합 {len(ox.get('daily_meta') or []) or 5}개 중 사망 {dead}개 · 연패로 쉬는 중 {cold}개",
             f"• {mode} · 리시버 {'ON' if rv.get('on') else 'OFF'}"]
    return '\n'.join(lines) + _practice_tail()


def _practice_tail():
    """[사용자 요청 2026-12-28] 연습 데스크 잔고 한 줄 (정기 보고 끝에)."""
    try:
        from services import practice
        t = practice.line()
        return ('\n' + t) if t else ''
    except Exception:
        return ''


def _recv_cells(ox):
    """리시버로 실제 화면에 떴던 픽의 결과 (O/X, 오래된 것 → 최근)."""
    try:
        from services.prediction import daily_live
        gids = ox.get('gids') or []
        acts = ox.get('acts') or ''
        pick = daily_live.recv_shown(gids) if gids else {}
        if len(acts) != len(gids):
            return []
        return [('O' if pick[g] == ('RED' if acts[i] == 'R' else 'BLACK') else 'X') for i, g in enumerate(gids) if g in pick]
    except Exception:
        return []


def _flip_text():
    """조합전환이 켜져 있으면 그 기준 (예전 '자동 리시버' 대신 지금 쓰는 것)."""
    try:
        from services.prediction import rules as _rl
        if _rl.on('r_flip'):
            return f"조합전환 ON ({_rl.num('flip_on')}%↓ ON · {_rl.num('flip_off')}%↑ OFF)"
    except Exception:
        pass
    return ''


def _recv_summary(ox, md):
    """리시버 ON 중 정기 보고: 리시버 상태만."""
    cells = _recv_cells(ox)
    since = ox.get('daily_since') or 0
    last10 = cells[-10:]
    w10 = last10.count('O')
    t, n = _streak(cells)
    cur = cells  # 화면에 떴던 리시버 픽 전체 (최근 1000판 안)
    cur_w = cur.count('O')
    mx = c = 0
    for x in cur:
        c = c + 1 if x == 'X' else 0
        mx = max(mx, c)
    rv = ox.get('receiver') or {}
    mode = {'lose': '연패 조합', 'pong': '퐁당 조합'}.get(ox.get('daily_mode'), '정상 조합')
    now_s = f"{n}{'연승' if t == 'O' else '연패'}" if n else '-'
    state = '🔴 안 맞음' if (t == 'X' and n >= 3) or (len(last10) >= 6 and w10 <= 3) else ('🟢 잘 맞음' if len(last10) >= 6 and w10 >= 6 else '🟡 보통')
    lines = [f"리시버 상태: {state}",
             f"• 리시버 최근 {len(last10)}번: {w10}승 {len(last10) - w10}패 · 지금 {now_s}",
             f"• 리시버로 뜬 판 전체: {len(cur)}번 {cur_w}승 · 최장 {mx}연패",
             f"• {mode} · " + (_flip_text() or f"자동 리시버 {'ON' if rv.get('auto') else 'OFF'}")]
    try:
        from services.prediction import rules as _rl2
        _ra = _recv_auto(_rl2)
    except Exception:
        _ra = False
    if rv.get('normal_recovering') and not _ra:
        lines.append('• 정상 종합이 회복 중 (20판 안 3연승 2번) → 리시버 OFF 고려')
    return '\n'.join(lines) + _practice_tail()



def _recv_auto(rl):
    """리시버를 규칙이 자동으로 켜고 끄는 중인가 (화살표 · 모양 전환 · 연패 분석기 리시버 고정 · 조합전환)."""
    return any(rl.on(k) for k in ('r_arrow', 'r_shape', 'r_lose_recv', 'r_flip'))


_money = {'bad': 0, 'sent': 0.0, 'at': 0.0, 'busy': False, 'alerted': False}


def money_gap(desk, rows):
    """[사용자 요청 2026-12-24] 이번 판: 실제 보유 변화 vs 봇 채굴 기록 합. → (차이원, 기록합, 보유변화) 또는 None.
    결과 안 난 배팅이 있으면 None (보유가 아직 안 바뀌었을 수 있음)."""
    d = desk or {}
    try:
        started = int(d.get('sessionStartedAt') or 0)
        start, money = d.get('sessionStart'), d.get('tableMoney')
        if not started or start is None or money is None:
            return None
        real = int(money) - int(start) + int(d.get('sessionCashout') or 0) - int(d.get('sessionDeposit') or 0) - int(d.get('hlShare') or 0)   # HL 몫 제외
    except (TypeError, ValueError):
        return None
    mine = [r for r in rows or [] if r.get('color') in ('RED', 'BLACK') and int(r.get('at') or 0) >= started]
    if any(not r.get('result') for r in mine):
        return None
    rec = sum(int(r.get('delta') or 0) for r in mine)
    return real - rec, rec, real


def _money_check(desk, token, chat, now):
    """배팅 기록 파일을 읽어야 해서 신호 계산을 막지 않게 따로 돌리고, 15초에 한 번만."""
    if now - _money.get('at', 0.0) < 15 or _money.get('busy'):
        return
    _money['at'] = now
    _money['busy'] = True
    threading.Thread(target=_money_run, args=(dict(desk or {}), token, chat, now), daemon=True).start()


def _money_run(desk, token, chat, now):
    try:
        _money_do(desk, token, chat, now)
    finally:
        _money['busy'] = False


def _money_do(desk, token, chat, now):
    try:
        # [2026-12-30] HL 실전 중에도 봄 — HL 이 움직인 돈은 hlShare 로 빼므로 색 기록과 맞아야 함 (#141 같은 '안 들어간 배팅'을 잡는다).
        # 다만 HL 이 걸어 두고 아직 카드가 안 나온 판이 있으면 보유만 먼저 빠져 있어 이번 확인은 건너뜀
        from services import practice as _pr
        if _pr.hl_pending():
            return
        from services import bet_log
        g = money_gap(desk, bet_log.recent(300))
    except Exception:
        return
    if g is None:
        return
    gap, rec, real = g
    # [사용자 요청 2026-12-28] 안 맞는 동안 계속 보내지 말고, 문제가 새로 생겼을 때 딱 한 번만 아주 짧게.
    # 다시 맞아지면(차이 1만원 미만) 풀어서, 다음에 또 어긋나면 그때 한 번 더.
    if abs(gap) < 10000:
        _money['bad'] = 0
        _money['alerted'] = False
        return
    _money['bad'] += 1
    if _money['bad'] >= 3 and not _money['alerted']:
        _money['alerted'] = True
        _money['sent'] = now
        _send(token, chat, f"⚠️ 채굴 기록과 잔고가 다름 (차이 {gap:+,}원) · 게임 화면 확인")


def check(ox, desk):
    """결과마다 부른다. 조건에 맞으면 텔레그램으로 보낸다."""
    token = (desk or {}).get('telegramToken')
    chat = (desk or {}).get('telegramChat')
    if not token or not chat or not ox:
        return
    now = time.time()
    _money_check(desk, token, chat, now)   # [사용자 요청 2026-12-24] 기록 ↔ 보유 어긋남 경고
    hist = ox.get('history') or {}
    md = ox.get('mood') or {}
    a20 = (md.get('ana20') or {}).get('rate')
    a100 = (md.get('ana100') or {}).get('rate')
    mix_cells = (hist.get('daily_mix') or {}).get('cells') or []
    mb10 = _bets(mix_cells)[-10:]
    w10 = mb10.count('O')
    t, n = _streak(_bets(mix_cells))
    retired = set(ox.get('daily_retired') or [])
    excluded = ox.get('daily_excluded') or {}
    keys = [k for k in hist if k.startswith('daily') and k != 'daily_mix']
    alive = len(keys) - len(excluded)
    since = ox.get('daily_since')
    msgs = []
    rmsgs = []   # 리시버 관련 알림 (리시버 ON 중엔 이것만 보냄)
    try:
        from services.prediction import rules as _rl
        flip = _rl.on('r_flip')
        auto = _rl.on('c_timed_swap') or _rl.on('r_flip_swap')
        # [사용자 지적] 리시버를 화살표·모양·연패 분석기 규칙이 자동으로 켜고 끄는 중이면
        # 옛 수동용 '리시버 ON 고려 / 정상 흐름 회복 중(OFF 고려)' 알림은 안 맞으니 안 보낸다.
        # (백테스트: '20판 안 3연승 2번' 뒤 10판 정상 적중 49.2% vs 평소 48.3% → 신호 아님)
        recv_auto = _recv_auto(_rl)
        cold_n = _rl.num('n_cold_n')
    except Exception:
        flip, auto, cold_n, recv_auto = False, False, 2, False
    recv_on = bool((ox.get('receiver') or {}).get('on'))
    with _lock:
        if since != _st['since']:
            _st.update(since=since, since_at=now, hour_sent=None, dead=set(retired))
        fresh = now - _st['since_at'] < COOLDOWN

        def ok(kind):
            if now - _st['last'].get(kind, 0) < COOLDOWN:
                return False
            _st['last'][kind] = now
            return True

        # [사용자 요청 2026-12-24] 4연패 알림은 안 보냄 (보면 감정이 들어감) → 6연속 실패부터 boost_alert 가 결과와 같이 보냄
        if False and t == 'X' and ((len(mb10) >= 6 and w10 <= 3) or n >= 4):
            if not flip and ok('stop'):
                msgs.append(f"🛑 멈춤 경고: 종합 최근 10번 {w10}승{len(mb10) - w10}패 · 지금 {n}{'연패' if t == 'X' else '연승'}. 쉬어 가는 걸 권해요")
            _st['warned'] = True
        if a20 is not None and a100 is not None and a20 - a100 <= -0.08:
            _st['warned'] = True   # 알림은 안 보냄 (분석기 21개 전체 승률이라 오늘 조합과 상관없음)
        for k in sorted(retired - _st['dead']):
            if not auto:
                msgs.append(f"💀 {k.replace('daily', '오늘')} 사망 (고른 뒤 자기 최고 연패를 넘음). 그 자리만 교체하거나 전체 교체 고려")
        _st['dead'] |= retired
        # 고정 규칙: 사망 3개 이상이면 무조건 교체 (결국 전부 사망하므로). 교체될 때까지 10분마다 다시 알림
        dead_now = [k for k in keys if k in retired]
        # 리시버 ON 중에는 무시 (리시버는 사망 조합도 다시 쓰므로)
        if not auto and not (ox.get('receiver') or {}).get('on') and len(dead_now) >= DEAD_SWAP and ok('dead_swap'):
            names = ', '.join(k.replace('daily', '') + '번' for k in sorted(dead_now))
            msgs.append(f"🚨 분석기 교체하세요: 사망 {len(dead_now)}개 ({names}). 사망 {DEAD_SWAP}개 이상이면 무조건 교체")
        if not fresh and not auto:
            runs20 = _lose_runs(_bets(mix_cells[-20:]))
            if runs20 >= 2 and ok('swap'):
                msgs.append(f"🔁 교체 고려: 종합이 최근 20판 안에 4연패 이상을 {runs20}번")
            elif keys and alive <= 2 and ok('swap'):
                # 빠진 이유를 따로 적는다 (사망이 없는데 '사망·2연패'로 묶어 써서 헷갈렸음)
                n_dead = sum(1 for x in excluded.values() if x == '사망')
                n_cold = sum(1 for x in excluded.values() if str(x).endswith('연패 중'))
                n_reg = len(excluded) - n_dead - n_cold
                parts = [f'사망 {n_dead}개'] if n_dead else []
                if n_cold:
                    parts.append(f'연패로 잠깐 쉬는 중 {n_cold}개')
                if n_reg:
                    parts.append(f'2장 줄 구간이라 뺀 {n_reg}개')
                msgs.append(f"🔁 교체 고려: 지금 종합에 쓰는 조합 {alive}개뿐 ({' · '.join(parts)})"
                            + ('' if n_dead else '\n사망한 조합은 없어요. 연패로 빠진 조합은 이기면 다시 들어와요'))
        # [사용자 규칙] 쉬는 구간(정상·리시버 둘 다 길게 지는 구간): 들어갈 때 한 번, 벗어날 때 한 번 (리시버 ON 이어도 보냄)
        chop, cn, cr = chop_state(ox)
        if not CHOP_ALERT:
            _st['chop'] = chop; _st['chop_sent'] = False
        elif chop and not _st.get('chop'):
            _st['chop'] = True
            # 들어갔다 나왔다 반복할 때 계속 울리지 않게: 들어감 알림은 15분에 한 번
            _st['chop_sent'] = ok('chop_in') if now - _st['last'].get('chop_in', 0) >= 900 else False
            if _st['chop_sent']:
                rmsgs.append(f'🛑 쉬는 구간: 최근 {_chop_n()}번 동안 정상 최장 {cn}연패 · 리시버 최장 {cr}연패.\n'
                         '정상으로 걸어도, 리시버로 걸어도 길게 지는 구간이에요. 쉬어 가세요')
        elif not chop and _st.get('chop'):
            _st['chop'] = False
            if _st.get('chop_sent'):
                rmsgs.append(f'✅ 쉬는 구간 벗어남: 최근 {_chop_n()}번 정상 최장 {cn}연패 · 리시버 최장 {cr}연패')
        # 자동 리시버 전환 알림 (쿨다운 없이 그대로)
        try:
            from services.prediction import receiver as _rcv
            evs = _rcv.pop_events()
            # 조합전환 중엔 켜고 끌 때마다 보내면 너무 많음 → 화면·배팅 로그에만 (자동 교체·조합 % 조정 알림은 보냄)
            rmsgs.extend(e for e in evs if not (flip and str(e).startswith('🔄')))
        except Exception:
            pass
        # 리시버
        rv = ox.get('receiver') or {}
        if not flip and not recv_auto and not rv.get('on') and rv.get('suggest_on') and ok('recv_on'):
            msgs.append('🔄 리시버 ON 고려: 정상 종합이 최근 20판 안에 4연패 이상을 2번')
        if rv.get('on'):
            if not flip and not recv_auto and rv.get('normal_recovering') and ok('recv_off'):
                rmsgs.append('✅ 정상 흐름 회복 중: 정상 종합이 최근 20판 안에 3연승 이상을 2번. 리시버 OFF 고려')
            # [사용자 요청 2026-12-23] 가상(역방향 신호만 본 것) 4연패로는 안 보낸다 → 실제로 걸어서 4연속 실패했을 때만
            rn = _real_lose_streak()
            if False and rn >= 4 and ok('recv_bad'):   # [사용자 요청 2026-12-24] 끔 (6연속 실패부터 boost_alert)
                rmsgs.append(f'⚠️ 실제 채굴 {rn}연속 실패 (역방향 중)')
        # 사용자 기준 '회복 분위기' = 경고 뒤 종합 연승이 갑자기 올라올 때 (3연승)
        if _st['warned'] and t == 'O' and n >= 3 and not _st.get('streak_sent'):
            _st['streak_sent'] = True   # 알림은 안 보냄 (기록용이라 필요 없음)
        if not _st['warned']:
            _st['streak_sent'] = False
        # 회복: 경고 뒤, 상태가 '좋음'일 때만 (오늘 조합 55%↑ · 분석기 평소 이상 · 사망 1개 이하 · 종합 최근 10번 6승↑ · 2연패 중 아님)
        if _st['warned']:
            v, why, _x = _verdict(ox, md)
            if v.startswith('🟢'):
                _st['warned'] = False   # 알림은 안 보냄
        if SERVER_REPORT and since and _st['hour_sent'] != since and now - _st['since_at'] >= 3600:
            _st['hour_sent'] = since
            if auto:
                pass   # 자동 교체 중엔 정기 보고로 충분
            elif recv_on:
                rmsgs.append('⏰ 분석기 교체 후 1시간 지남\n' + _recv_summary(ox, md))
            else:
                msgs.append('⏰ 분석기 교체 후 1시간 지남\n' + _summary(ox, md))
        if _st['report_at'] == 0:
            _st['report_at'] = _load_report_at() or (now - REPORT_EVERY + 300)   # [2026-12-28] 재시작해도 정기 보고 시계가 안 돌아가게(처음이면 5분 뒤)
        if SERVER_REPORT and now - _st['report_at'] >= REPORT_EVERY:
            first = False
            _st['report_at'] = now
            _save_report_at(now)
            if not first:
                if recv_on:
                    rmsgs.append('📊 리시버 정기 보고\n' + _recv_summary(ox, md))
                else:
                    msgs.append('📊 정기 보고\n' + _summary(ox, md))
    # [사용자 규칙] 리시버 ON 중에는 리시버 상태에 관련된 보고만 보낸다 (멈춤·분위기·사망·교체·회복 알림은 안 보냄)
    out = rmsgs if recv_on else msgs + rmsgs
    for m in out:
        _send(token, chat, m)



BOOST_FROM = 6   # [사용자 요청 2026-12-24] 이 연속 실패부터 결과마다 보냄
_boost_sent = set()


def _c(won):
    try:
        return f"{int(won) / 10000:.2f}C"
    except (TypeError, ValueError):
        return '-'


def boost_text(row, desk, prev=None):
    """배팅 결과 한 줄(row)로 보낼 글. 없으면 None.
    6연속 실패부터: 실패면 '❌ N연속 실패 · 건 금액 → 실패 · 보유 · 다음' / 성공이면 '✅ 성공 · 부스트 끝' /
    마지막 단계까지 실패면 '💥 부스트 실패'. prev = 바로 앞 배팅 결과 줄."""
    d = desk or {}
    if not row or row.get('color') not in ('RED', 'BLACK') or not row.get('result'):
        return None
    plan = [x for x in (d.get('martinPlan') or []) if x] if d.get('martinCustom') else []
    steps = len(plan) or 9
    step = int(row.get('step') or 0)
    amt = int(row.get('amount') or 0)
    money = _c(d.get('tableMoney'))
    win = row.get('result') == row.get('color')
    if not win:
        prev_step = int((prev or {}).get('step') or 0) if prev and prev.get('result') and prev.get('result') != prev.get('color') else 0
        if step >= steps or (step == 0 and prev_step >= steps - 1):
            lost = sum(plan) if plan else None
            return (f"💥 부스트 실패 · {steps}단계 모두 실패\n마지막 {_c(amt)} → 실패"
                    + (f" · 이번 부스트 −{_c(lost)}" if lost else '') + f"\n보유 {money}")
        if step >= BOOST_FROM:
            nxt = plan[step] if plan and step < len(plan) else None
            return (f"❌ {step}연속 실패 · {_c(amt)} → 실패\n보유 {money}"
                    + (f" · 다음 {_c(nxt)} ({step + 1}단계)" if nxt else ''))
        return None
    prev_step = int((prev or {}).get('step') or 0) if prev and prev.get('result') and prev.get('result') != prev.get('color') else 0
    if prev_step >= BOOST_FROM:
        return f"✅ 성공 · {prev_step}연속 실패 끝\n{_c(amt)} → +{_c(row.get('delta') or 0)}\n보유 {money} · 부스트 끝"
    return None


def boost_alert(row, desk):
    """배팅 결과가 들어올 때마다(소켓 bet_log) 부른다. 새벽에도 보냄(긴급)."""
    d = desk or {}
    token, chat = d.get('telegramToken'), d.get('telegramChat')
    if not token or not chat or not row or not row.get('result'):
        return
    rid = str(row.get('id') or row.get('gameID'))
    if rid in _boost_sent:   # 같은 줄을 봇이 두 번 보내도 한 번만
        return
    _boost_sent.add(rid)
    if len(_boost_sent) > 200:
        _boost_sent.clear()
    prev = None
    try:
        from services import bet_log
        g = int(row.get('gameID') or 0)
        for r in bet_log.recent(40):   # 최신이 앞
            if r.get('color') in ('RED', 'BLACK') and r.get('result') and int(r.get('gameID') or 0) < g:
                prev = r
                break
    except Exception:
        prev = None
    text = boost_text(row, d, prev)
    if not text:
        return

    def run():
        try:
            requests.post(f'https://api.telegram.org/bot{token}/sendMessage', json={'chat_id': chat, 'text': text}, timeout=10)
        except Exception as e:
            print(f'[boost_alert] 텔레그램 실패: {e}')
    threading.Thread(target=run, daemon=True).start()
