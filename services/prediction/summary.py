"""예측 화면용 요약: 메인 픽 성적, 방식 자동 전환·후보 방식별 성적, 종합 픽 vs 다수결, 확신도별 성적, 분석기별 승률(지금 상황 포함), 교집합, 히스토리."""
from config import (
    BET_RECENT_N, FINAL_VOTE_RECENT, PREDICT_HISTORY_SEND, PREDICT_RECENT_SEND, PREDICT_STATS_RECENT,
    SWITCH_LOSE_STREAK, SWITCH_MARGIN, SWITCH_METHODS, SWITCH_RECENT,
)
from services.prediction.agreement import agreement
from services.prediction.analyzers import ANALYZERS, LABELS
from services.prediction import daily_live, receiver
from services.prediction.cross_rules import KEYS as X_KEYS, LABELS as X_LABELS, cross_picks
from services.prediction.daily_combo import DEFAULT_RULE, REGIME_DROP, combo_color, is_pong, streak_masks, two_two, mix_pick, pick_today, rule_text
from services.prediction.bet_record import bet_record
from services.prediction.ensemble import analyzer_rates
from services.prediction.history import build_rows, page
from services.prediction.situation import STATES
from services.prediction.situation_pick import situation_pick
from services.prediction.stats import summarize
from services.prediction.switcher import METHODS

CAL_GRADES = ('강', '중', '하')
GRADES = CAL_GRADES
_OLD_GRADES = ('초강', '약', '높음', '낮음')


WARMUP = 10   # 연패 분석기 교체 직후 쉬는 횟수 (5개 다수결 픽이 뜬 판 기준)

def _grade_bucket(r):
    """보정표·등급 카드용. 옛 초강/약/높음/낮음은 중으로 접는다."""
    g = r.get('grade') or (r.get('confidence') or {}).get('grade')
    if g in CAL_GRADES:
        return g
    if g in _OLD_GRADES:
        return '중'
    return None


def _hit_pack(hits):
    n = len(hits)
    h = sum(1 for x in hits if x)
    return {'n': n, 'hits': h, 'rate': round(h / n, 4) if n else None}


def _calibration(colored):
    """등급·방식·제안 소스별 최근 적중 (창 = FINAL_VOTE_RECENT*4)."""
    window = FINAL_VOTE_RECENT * 4
    recent = colored[-window:] if window else colored
    by_grade = {}
    for g in CAL_GRADES:
        hits = [r['pick'] == r['actual'] for r in recent
                if r.get('pick') in ('RED', 'BLACK') and _grade_bucket(r) == g]
        by_grade[g] = _hit_pack(hits)
    by_method = {}
    for r in recent:
        m = r.get('method')
        if not m or r.get('pick') not in ('RED', 'BLACK'):
            continue
        by_method.setdefault(m, []).append(r['pick'] == r['actual'])
    by_method = {m: _hit_pack(hs) for m, hs in sorted(by_method.items())}
    by_source = {}
    for r in recent:
        actual = r.get('actual')
        if actual not in ('RED', 'BLACK'):
            continue
        for p in r.get('proposals') or ():
            name, pick = p.get('name'), p.get('pick')
            if not name or pick not in ('RED', 'BLACK'):
                continue
            by_source.setdefault(name, []).append(pick == actual)
    by_source = {n: _hit_pack(hs) for n, hs in sorted(by_source.items())}
    return {'by_grade': by_grade, 'by_method': by_method, 'by_source': by_source}


def _method_stats(colored):
    def outcomes(key):
        return [r[key] == r['actual'] for r in colored if r.get(key)]
    adaptive = [(r['adaptive'], r['adaptive']['pick'] == r['actual']) for r in colored
                if (r.get('adaptive') or {}).get('pick')]
    main = [(_grade_bucket(r), r['pick'] == r['actual']) for r in colored if r.get('pick')]
    by_grade = [{'grade': g, **summarize([h for gr, h in main if gr == g], PREDICT_STATS_RECENT)} for g in GRADES]
    finals = [r['final'] for r in colored if (r.get('final') or {}).get('pick')]
    switch = [f['pick'] == r['actual'] for r in colored for f in [r.get('final') or {}] if f.get('pick')]
    changes = sum(1 for a, b in zip(finals, finals[1:]) if a['method'] != b['method'])
    candidates = [{'method': m, 'label': label, 'selectable': m in SWITCH_METHODS,
                   **summarize([r['candidates'][m] == r['actual'] for r in colored
                                if (r.get('candidates') or {}).get(m)], PREDICT_STATS_RECENT)}
                  for m, label in METHODS.items()]
    situation = _situation_stats(colored)
    return {
        'switch': {**summarize(switch, PREDICT_STATS_RECENT), 'changes': changes,
                   'rule': {'lose_streak': SWITCH_LOSE_STREAK, 'margin': SWITCH_MARGIN, 'recent': SWITCH_RECENT}},
        'candidates': candidates,
        'adaptive': summarize([h for _, h in adaptive], PREDICT_STATS_RECENT),
        'majority': summarize(outcomes('majority'), PREDICT_STATS_RECENT),
        'situation': situation,
        'by_grade': by_grade,
    }


def _situation_stats(colored):
    """상황 픽은 메인 픽을 세 상황에서만 바꾼 비교다. 조커는 colored 에 없다."""
    hits, live, changed = [], [], []
    for r in colored:
        s = situation_pick(r.get('votes'), r.get('state'), r.get('pick'))
        if s['pick'] not in ('RED', 'BLACK'):
            continue
        hit = s['pick'] == r['actual']
        hits.append(hit)
        if not r.get('sim'):
            live.append(hit)
        if s['replaced'] and not s['same']:
            changed.append(hit)
    return {**summarize(hits, PREDICT_STATS_RECENT),
            'live_n': len(live), 'live_wins': sum(live),
            'live_rate': round(sum(live) / len(live), 4) if live else None,
            'changed': len(changed), 'changed_wins': sum(changed),
            'changed_rate': round(sum(changed) / len(changed), 4) if changed else None}


def _streaks_abstain(seq):
    """seq: 'W'(승)/'L'(패)/'A'(보류). 보류는 연승·연패를 끊고 0으로 리셋."""
    max_win = max_lose = win_run = lose_run = 0
    for x in seq:
        if x == 'W':
            win_run += 1
            lose_run = 0
            max_win = max(max_win, win_run)
        elif x == 'L':
            lose_run += 1
            win_run = 0
            max_lose = max(max_lose, lose_run)
        else:
            win_run = lose_run = 0
    if not seq or seq[-1] == 'A':
        cur = {'kind': None, 'length': 0}
    elif seq[-1] == 'W':
        cur = {'kind': 'win', 'length': win_run}
    else:
        cur = {'kind': 'lose', 'length': lose_run}
    return {'current': cur, 'max_win': max_win, 'max_lose': max_lose}


def _leader_pick_hist(colored, names, recent=50):
    """매 회차 '연승 1위' 분석기의 픽을 따라갔을 때의 O/X(1/0) 시리즈. 분석기가 바뀌어도 1위 자리 기준."""
    streak = {n: 0 for n in names}
    outc = {n: [] for n in names}

    def r15(name):
        o = (outc.get(name) or [])[-15:]
        return (sum(o) / len(o)) if o else -1.0

    series = []
    for r in colored:
        actual = r['actual']
        byname = {v['name']: v.get('color') for v in (r.get('votes') or [])}
        voters = [(n, byname.get(n)) for n in names if byname.get(n) in ('RED', 'BLACK')]
        if voters:
            best = max(voters, key=lambda nc: (streak[nc[0]], r15(nc[0])))
            series.append(1 if best[1] == actual else 0)
        for n in names:
            c = byname.get(n)
            if c in ('RED', 'BLACK'):
                win = c == actual
                outc[n].append(win)
                streak[n] = streak[n] + 1 if win else 0
            else:
                streak[n] = 0
    return series[-recent:]


def _ox_panels(colored, names, recent=50, nxt=None, hist_n=1000):
    """카드그래프 밑 OX 패널 + 현재 픽 + 1000판 기록/연승·연패 통계.
    합의/꼴찌 시리즈는 조건 미충족 판을 빈칸으로 두고, 빈칸이 연승·연패를 끊는 기준으로 센다.
    cold = 매 회차 '흐름 꼴찌(가중 승률 최저·현재 연패 최장)' 분석기가 15회 승률 39% 이하일 때 그 픽의 O/X."""
    streak = {n: 0 for n in names}      # 연승(보류 리셋)
    lstreak = {n: 0 for n in names}     # 연패(보류 리셋)
    outc = {n: [] for n in names}
    ew_num = {n: 0.0 for n in names}
    ew_den = {n: 0.0 for n in names}
    LAM = 0.85

    def r15(name):
        o = (outc.get(name) or [])[-15:]
        return (sum(o) / len(o)) if o else -1.0

    def rate15(name):
        o = (outc.get(name) or [])[-15:]
        return (sum(o) / len(o)) if o else None

    def ewv(name):
        return (ew_num[name] / ew_den[name]) if ew_den[name] else None

    def coldkey(name):
        e = ewv(name)
        return (e if e is not None else 2.0, -lstreak[name])

    recs = []       # (pred_color, leader_streak_color, leader_rate_color, actual)
    cold_series = []
    cold_all_series = []
    vote4_series = []
    combo_a_series = []
    combo_b_series = []
    combo_c_series = []
    combo_d_series = []
    merge4_series = []
    merge3_series = []
    merge6_series = []

    def _ok50(ser, end=None):
        """ser[:end] 에서 '실제 건 판' 최근 25판 승률이 50% 넘으면 True.
        쉼(빈칸)은 건너뛰고 건 판만 25개 센다. 건 판이 없으면 넣어 준다."""
        i = len(ser) if end is None else end
        w = n = 0
        while i > 0 and n < 25:
            i -= 1
            x = ser[i]
            if x:
                n += 1
                if x == 'O':
                    w += 1
        return n == 0 or w / n > 0.5

    def enc(c):
        return 1 if c == 'RED' else (-1 if c == 'BLACK' else 0)

    def dec(v):
        return 'RED' if v == 1 else ('BLACK' if v == -1 else None)

    src_rows = []   # 회차별 소스 색(1/-1/0): 예측·1위연승·1위승률·꼴찌≤39·꼴찌전체·분석기들
    acts = []

    def _major3(cols):
        """4종 중 3개 이상 픽이 나왔을 때만 다수결 (동점이면 None)."""
        if sum(1 for c in cols if c in ('RED', 'BLACK')) < 3:
            return None
        return _major(cols)

    def _major(cols):
        """픽 있는 것 중 많이 나온 색. 하나뿐이면 그 색, 동점·없음이면 None."""
        r, b = cols.count('RED'), cols.count('BLACK')
        return 'RED' if r > b else ('BLACK' if b > r else None)

    def _all3(cols):
        """세 픽이 모두 있고 전부 같은 색이면 그 색."""
        if all(c in ('RED', 'BLACK') for c in cols) and len(set(cols)) == 1:
            return cols[0]
        return None

    def _vote4(cols):
        """5픽(예측·1순위연승·1순위승률·꼴찌조건·꼴찌전체) 중 4개 이상 같은 색이면 그 색."""
        if cols.count('RED') >= 4:
            return 'RED'
        if cols.count('BLACK') >= 4:
            return 'BLACK'
        return None

    x_rows, x_now = cross_picks(colored, (nxt or {}).get('gameID'))
    for r in colored:
        actual = r['actual']
        byname = {v['name']: v.get('color') for v in (r.get('votes') or [])}
        voters = [(n, byname.get(n)) for n in names if byname.get(n) in ('RED', 'BLACK')]
        ls_c = lr_c = None
        if voters:
            ls_c = max(voters, key=lambda nc: (streak[nc[0]], r15(nc[0])))[1]
            lr_c = max(voters, key=lambda nc: (r15(nc[0]), streak[nc[0]]))[1]
        pred_c = r.get('pick') if r.get('pick') in ('RED', 'BLACK') else None
        recs.append((pred_c, ls_c, lr_c, actual))

        # 꼴찌 픽: 지금 픽 낸 분석기 중 가중 승률 최저(동률이면 연패 최장) = 꼴찌.
        # cold = 15회 승률 39% 이하일 때만, cold_all = 승률 상관없이 매 회차.
        pickers = [n for n, _ in voters]
        cc = cc_all = ''
        cold_c = cold_all_c = None
        if pickers:
            worst = min(pickers, key=coldkey)
            cold_all_c = byname[worst]
            cc_all = 'O' if cold_all_c == actual else 'X'
            rw = rate15(worst)
            if rw is not None and rw <= 0.39:
                cc = cc_all
                cold_c = cold_all_c
        cold_series.append(cc)
        cold_all_series.append(cc_all)
        v4 = _vote4([pred_c, ls_c, lr_c, cold_c, cold_all_c])
        vote4_series.append(('O' if v4 == actual else 'X') if v4 else '')
        ca = _all3([pred_c, ls_c, cold_c])
        combo_a_series.append(('O' if ca == actual else 'X') if ca else '')
        cb = _all3([pred_c, ls_c, cold_all_c])
        combo_b_series.append(('O' if cb == actual else 'X') if cb else '')
        # 짧은 연승·연패 탐색 결과: c=예측+흐름로테이션(정/꺽)+줄높이모양(색), d=정/꺽줄이어짐+상황분석
        cc3 = _all3([pred_c, byname.get('rotation_match'), byname.get('shape_color')])
        combo_c_series.append(('O' if cc3 == actual else 'X') if cc3 else '')
        cd2 = _all3([byname.get('match_run'), byname.get('situation')])
        combo_d_series.append(('O' if cd2 == actual else 'X') if cd2 else '')
        m4 = _major([ca, cb, cc3, cd2])
        merge4_series.append(('O' if m4 == actual else 'X') if m4 else '')
        m3 = _major3([ca, cb, cc3, cd2])
        merge3_series.append(('O' if m3 == actual else 'X') if m3 else '')
        # 6종 종합: 정꺽+상황·3개+·4종합침·A·B·C 중 그 시점 최근 25판 승률 50% 이하는 빼고 다수결, 동점이면 쉼
        # (각 줄에는 이번 판 칸이 이미 붙었으므로 [-26:-1] = 이번 판 직전 25판)
        six = ((cd2, combo_d_series), (m3, merge3_series), (m4, merge4_series),
               (ca, combo_a_series), (cb, combo_b_series), (cc3, combo_c_series))
        m6 = _major([c for c, ser in six if _ok50(ser, len(ser) - 1)])
        merge6_series.append(('O' if m6 == actual else 'X') if m6 else '')
        src_rows.append((enc(pred_c), enc(ls_c), enc(lr_c), enc(cold_c), enc(cold_all_c))
                        + tuple(enc(byname.get(n)) for n in names)
                        + tuple(enc(c) for c in x_rows[len(src_rows)]))
        acts.append(enc(actual))

        for n in names:
            c = byname.get(n)
            if c in ('RED', 'BLACK'):
                win = c == actual
                outc[n].append(win)
                streak[n] = streak[n] + 1 if win else 0
                lstreak[n] = 0 if win else lstreak[n] + 1
                ew_num[n] = (1.0 if win else 0.0) + LAM * ew_num[n]
                ew_den[n] = 1.0 + LAM * ew_den[n]
            else:
                streak[n] = 0
                lstreak[n] = 0

    # 현재(다음 회차) 픽
    ls_now = lr_now = None
    bn_now = {v['name']: v.get('color') for v in ((nxt or {}).get('votes') or [])}
    voters_now = [(n, bn_now.get(n)) for n in names if bn_now.get(n) in ('RED', 'BLACK')]
    if voters_now:
        ls_now = max(voters_now, key=lambda nc: (streak[nc[0]], r15(nc[0])))[1]
        lr_now = max(voters_now, key=lambda nc: (r15(nc[0]), streak[nc[0]]))[1]
    pred_now = (nxt or {}).get('pick') if (nxt or {}).get('pick') in ('RED', 'BLACK') else None

    cold_now = cold_all_now = None
    pickers_now = [n for n, _ in voters_now]
    if pickers_now:
        worst_now = min(pickers_now, key=coldkey)
        cold_all_now = bn_now.get(worst_now)
        rwn = rate15(worst_now)
        if rwn is not None and rwn <= 0.39:
            cold_now = bn_now.get(worst_now)
    vote4_now = _vote4([pred_now, ls_now, lr_now, cold_now, cold_all_now])
    combo_a_now = _all3([pred_now, ls_now, cold_now])
    combo_b_now = _all3([pred_now, ls_now, cold_all_now])
    combo_c_now = _all3([pred_now, bn_now.get('rotation_match'), bn_now.get('shape_color')])
    combo_d_now = _all3([bn_now.get('match_run'), bn_now.get('situation')])
    merge4_now = _major([combo_a_now, combo_b_now, combo_c_now, combo_d_now])
    merge3_now = _major3([combo_a_now, combo_b_now, combo_c_now, combo_d_now])
    six_now = ((combo_d_now, combo_d_series), (merge3_now, merge3_series), (merge4_now, merge4_series),
               (combo_a_now, combo_a_series), (combo_b_now, combo_b_series), (combo_c_now, combo_c_series))
    merge6_now = _major([c for c, ser in six_now if _ok50(ser)])

    def _agree(a, b):
        if a in ('RED', 'BLACK') and b in ('RED', 'BLACK'):
            return a if a == b else 'MISMATCH'
        return None

    current = {
        'pred': pred_now,
        'leader_streak': ls_now,
        'leader_rate': lr_now,
        'agree_streak': _agree(pred_now, ls_now),
        'agree_rate': _agree(pred_now, lr_now),
        'cold': cold_now,
        'cold_all': cold_all_now,
        'vote4': vote4_now,
        'combo_a': combo_a_now,
        'combo_b': combo_b_now,
        'combo_c': combo_c_now,
        'combo_d': combo_d_now,
        'merge4': merge4_now,
        'merge3': merge3_now,
        'merge6': merge6_now,
    }

    # 오늘의 조합 6개 (하루 한 번, 최근 1000판 실제 베팅 기준 4연패+ 최소) + 그 6개 종합
    src_keys = ['pred', 'leader_streak', 'leader_rate', 'cold', 'cold_all'] + list(names) + X_KEYS
    src_label = {'pred': '예측', 'leader_streak': '1위연승', 'leader_rate': '1위승률',
                 'cold': '꼴찌≤39', 'cold_all': '꼴찌전체', **X_LABELS}
    since = (nxt or {}).get('gameID') or ((colored[-1].get('gameID') or 0) + 1 if colored else None)
    picked = pick_today(src_keys, src_rows, acts, since=since) if src_rows else []
    now_row = ((enc(pred_now), enc(ls_now), enc(lr_now), enc(cold_now), enc(cold_all_now))
               + tuple(enc(bn_now.get(n)) for n in names) + tuple(enc(c) for c in x_now))
    try:   # [사용자 요청 2026-12-23] 예비 채굴기: 기록만 (실제 신호에는 안 씀) · [2026-12-24] 신호가 늦어져 기본 끔
        from services.prediction import prerun
        from services.prediction import rules as _prr
        if _prr.on('c_prerun'):
            prerun.step(src_keys, src_rows, now_row, acts, since, (picked[0].get('mode') if picked else None) or 'normal')
    except Exception as e:
        print(f'[prerun] 오류: {e}')
    daily_keys = []
    daily_series = {}
    daily_cols = {}
    raw_cols = {}   # 줄 타기 전 원래 픽 (리시버용)
    from services.prediction import rules as _rules0, line_ride as _ride
    _ride_on = _rules0.on('c_line_ride') and bool(picked) and (picked[0].get('mode') or 'normal') == 'normal'
    _ride_k = _rules0.num('line_ride_k')
    labels = {}
    daily_meta = []
    for j, pk in enumerate(picked):
        key = f'daily{j + 1}'
        daily_keys.append(key)
        cols = [combo_color(row, pk['idx']) for row in src_rows]
        now_c = combo_color(now_row, pk['idx'])
        raw_cols[key] = list(cols)
        current[f'daily_raw{j + 1}'] = dec(now_c)
        if _ride_on:   # [사용자 요청] 정상 분석기 각각: 꺾기 실패하면 줄 끝날 때까지 줄 타기
            now_c = _ride.ride_now(cols, acts, now_c, _ride_k)
            cols = _ride.ride_series(cols, acts, _ride_k)
        daily_cols[key] = cols
        daily_series[key] = [('O' if c == a else 'X') if c else '' for c, a in zip(cols, acts)]
        current[key] = dec(now_c)
        lab = ' + '.join(src_label.get(s) or LABELS.get(s, s) for s in pk['sources'])
        labels[key] = f'오늘{j + 1} · {lab}'
        daily_meta.append({'key': key, 'label': lab, 'bets': pk['bets'], 'wins': pk['wins'],
                           'ge4': pk['ge4'], 'max_lose': pk['max_lose'],
                           'recent_bets': pk.get('recent_bets'), 'recent_wins': pk.get('recent_wins'),
                           'recent_max': pk.get('recent_max')})
    def _mix6(cols):
        """6조합 다수결. 단, 픽이 3개만 나왔는데 2:1로 갈리면 쉼. 동점도 쉼."""
        got = [c for c in cols if c in ('RED', 'BLACK')]
        if len(got) == 3 and len(set(got)) == 2:
            return None
        return _major(got)

    # 고정 규칙: 분석기를 바꾼 회차(since)부터는 화면에 실제로 떴던 픽으로 연패·사망·2연패 제외·종합을 판단
    # (다시 계산한 픽이 아니라 그때 보여 준 픽 기준. 픽이 안 떴던 판은 쉼)
    _since0 = (picked[0].get('since_gid') if picked else None) or 0
    _gl = [r.get('gameID') or 0 for r in colored]
    if _since0 and len(_gl) == len(acts):
        _snap = daily_live.snapshots(_gl, _since0)
        for jj, (k, pk) in enumerate(zip(daily_keys, picked)):
            st = max(_since0, pk.get('own_since') or 0)
            cols = list(daily_cols[k])
            rcols = list(raw_cols[k])
            rk = f'daily_raw{jj + 1}'
            for i, g in enumerate(_gl):
                if g >= st and g in _snap:
                    cols[i] = enc(_snap[g].get(k))
                    rcols[i] = enc(_snap[g].get(rk, _snap[g].get(k)))
                elif g >= st:
                    cols[i] = 0
                    rcols[i] = 0
            daily_cols[k] = cols
            raw_cols[k] = rcols
            daily_series[k] = [('O' if c == a else 'X') if c else '' for c, a in zip(cols, acts)]
    mrule = (picked[0].get('mix_rule') if picked else None) or DEFAULT_RULE
    # [사용자 규칙] 메뉴 > 규칙: 켜고 끈 규칙 반영 (기본값 = 지금까지 동작 그대로)
    from services.prediction import rules as _rules
    _ru = _rules.get()
    mrule = dict(mrule)
    if not _ru['n_skip21']:
        mrule['skip21'] = False
    mrule['all_same'] = _ru['n_all_same']
    drop_j = {j for j, pk in enumerate(picked) if set(pk['sources']) & REGIME_DROP} if _ru['n_regime'] else set()
    # [사용자 규칙] 리시버를 끈 다음 회차(reset_gid)부터 사망·연패를 0에서 다시 셈 (규칙은 그대로 적용)
    _reset_g = int((receiver.get() or {}).get('reset_gid') or 0) if _ru['r_off_reset'] else 0
    _gl2 = [r.get('gameID') or 0 for r in colored]
    _reset_i = None
    if _reset_g and len(_gl2) == len(acts) and _gl2 and _reset_g <= _gl2[-1] + 1:
        _reset_i = next((i for i, g in enumerate(_gl2) if g >= _reset_g), len(acts))
    smask, smask_now = streak_masks([daily_cols[k] for k in daily_keys], acts, n=_rules.num('n_cold_n'), reset_at=_reset_i)
    if not _ru['n_cold']:
        smask, smask_now = [set() for _ in acts], set()
    # 고정 규칙: 고른 뒤(since 회차부터) 자기 최고 연패(고를 때 1000판 최대 연패)를 넘으면 그 조합은 그 뒤로 안 씀
    since_g = (picked[0].get('since_gid') if picked else None) or 0
    gid_list = [r.get('gameID') or 0 for r in colored]
    retired_at = {}
    pong_mode = bool(picked) and picked[0].get('mode') == 'pong'
    lose_mode = bool(picked) and picked[0].get('mode') in ('lose', 'pong')
    # 연패 모드: 조합은 '뒤집어서' 고른 것이라, 원래 픽의 연승(=뒤집었을 때 연패)이 자기 최고를 넘으면 사망
    bad = 'O' if lose_mode else 'X'
    for j, (k, pk) in enumerate(zip(daily_keys, picked)):
        lose = 0
        start_g = max(since_g, pk.get('own_since') or 0, _reset_g if _reset_i is not None else 0)   # 혼자 바꿔 넣은 조합은 넣은 때부터 · 리시버 끈 뒤면 그때부터
        for i, cell in enumerate(daily_series[k]):
            if gid_list[i] < start_g or not cell:
                continue
            if pong_mode and not is_pong(acts, i, _rules.num('c_pong_k')):
                continue   # 퐁당 분석기: 퐁당 판에서만 고른 것이라 사망도 퐁당 판으로만 셈
            lose = lose + 1 if cell == bad else 0
            if lose > (pk.get('max_lose') or 0):
                retired_at[j] = i + 1   # 다음 판부터 뺌
                break
    retired_keys = [daily_keys[j] for j in retired_at]
    mix = []
    for i, a in enumerate(acts):
        cols6 = [0 if (j in smask[i] or (_ru['n_dead'] and retired_at.get(j, 10 ** 9) <= i)) else daily_cols[k][i]
                 for j, k in enumerate(daily_keys)]
        if drop_j and two_two(acts, i):
            cols6 = [0 if j in drop_j else c for j, c in enumerate(cols6)]
        m = dec(mix_pick(cols6, mrule))
        mix.append(('O' if m == dec(a) else 'X') if m else '')
    regime_now = bool(drop_j) and two_two(acts, len(acts))
    excluded_now = {}
    for j, k in enumerate(daily_keys):
        if j in retired_at and _ru['n_dead']:
            excluded_now[k] = '사망'
        elif j in smask_now:
            excluded_now[k] = f"{_rules.num('n_cold_n')}연패 중"
        elif regime_now and j in drop_j:
            excluded_now[k] = '2장 줄 구간'
    cur6 = [0 if (j in smask_now or (_ru['n_dead'] and j in retired_at)) else enc(current[k]) for j, k in enumerate(daily_keys)]
    if drop_j and two_two(acts, len(acts)):
        cur6 = [0 if j in drop_j else c for j, c in enumerate(cur6)]
    current['daily_mix'] = dec(mix_pick(cur6, mrule))
    # 리시버: 멈춤·사망 조합까지 5개 전부 '그냥 다수결' → 반대 색.
    # [사용자 규칙] 리시버는 5개가 전부 같은 색일 때도, 3개 중 2:1일 때도 건다 (종합의 쉼 규칙 안 씀). 동점만 쉼.
    _opp = {'RED': 'BLACK', 'BLACK': 'RED'}

    def _plain_major(cols):
        r = sum(1 for v in cols if v == 1)
        b = sum(1 for v in cols if v == -1)
        return 0 if r == b else (1 if r > b else -1)

    def _recv_major(cols):
        """리시버가 뒤집을 다수결: 메뉴 > 규칙에서 2:1·전부 같음을 끄면 그때는 쉼(0)."""
        r = sum(1 for v in cols if v == 1)
        b = sum(1 for v in cols if v == -1)
        if not _ru['r_bet21'] and r + b == 3 and r and b:
            return 0
        if not _ru['r_bet_all_same'] and len(cols) >= 5 and (r == len(cols) or b == len(cols)):
            return 0
        return _plain_major(cols)
    recv_series = []
    # 리시버는 줄 타기 전 원래 픽으로 (줄 타기는 정상 분석기용)
    for i, a in enumerate(acts):
        m = dec(_recv_major([raw_cols[k][i] for k in daily_keys]))
        r = _opp.get(m)
        recv_series.append(('O' if r == dec(a) else 'X') if r else '')
    recv_now = _opp.get(dec(_recv_major([enc(current.get(f'daily_raw{j + 1}', current[k])) for j, k in enumerate(daily_keys)])))
    # [사용자 규칙] OX판 '정상 종합(규칙 무시)': 사망·2연패·쉼 규칙 상관없이 5개 전부 그냥 다수결 (동점만 빈칸). 상황 보기용
    plain_series = []
    for i, a in enumerate(acts):
        m = dec(_plain_major([daily_cols[k][i] for k in daily_keys]))
        plain_series.append(('O' if m == dec(a) else 'X') if m else '')
    plain_now = dec(_plain_major([enc(current[k]) for k in daily_keys]))
    normal_now = current['daily_mix']
    rv = receiver.get()
    current['daily_mix_normal'] = normal_now
    current['daily_mix_recv'] = recv_now
    current['daily_recv_on'] = bool(rv.get('on'))
    if rv.get('on'):
        current['daily_mix'] = recv_now
    labels['daily_mix'] = ('[퐁당 조합 · 리시버용 · 퐁당일 때만] ' if pong_mode else '[연패 조합 · 리시버용] ' if lose_mode else '') + f'오늘 {len(daily_keys)}조합 종합 ({rule_text(mrule)} · {_rules.num("n_cold_n")}연패 중·사망(최고연패 넘은) 조합 뺌 · 2장 줄 구간엔 꼴찌≤39 조합 뺌)'

    def ox(c, actual):
        if c not in ('RED', 'BLACK'):
            return ''
        return 'O' if c == actual else 'X'

    keys = ['pred', 'leader_streak', 'leader_rate', 'agree_streak', 'agree_rate']

    def cell(kind, p, ls, lr, a):
        if kind == 'pred':
            return ox(p, a)
        if kind == 'leader_streak':
            return ox(ls, a)
        if kind == 'leader_rate':
            return ox(lr, a)
        if kind == 'agree_streak':
            return ox(p, a) if (p and ls and p == ls) else ''
        return ox(p, a) if (p and lr and p == lr) else ''

    full = {k: [cell(k, p, ls, lr, a) for (p, ls, lr, a) in recs] for k in keys}
    full['cold'] = cold_series
    full['cold_all'] = cold_all_series
    full['vote4'] = vote4_series
    full['combo_a'] = combo_a_series
    full['combo_b'] = combo_b_series
    full['combo_c'] = combo_c_series
    full['combo_d'] = combo_d_series
    full['merge4'] = merge4_series
    full['merge3'] = merge3_series
    full['merge6'] = merge6_series
    full.update(daily_series)
    full['daily_mix'] = mix
    full['mix_normal'] = list(mix)          # 정상 종합 (리시버 상관없이)
    full['mix_recv'] = recv_series          # 리시버였다면
    full['mix_plain'] = plain_series        # 정상 종합 · 규칙 무시 (OX판 상황 보기용)
    current['mix_plain'] = plain_now
    labels['mix_plain'] = '정상 종합 (사망·연패·쉼 규칙 무시 · 5개 전부 다수결 · 상황 보기용)'
    current['mix_normal'] = normal_now
    current['mix_recv'] = recv_now
    labels['mix_normal'] = '정상 종합 (리시버 상관없이)'
    labels['mix_recv'] = '리시버 (5개 전부 다수결의 반대 · 전부 같은 색·2:1도 걸고 동점만 쉼)'
    # 두 그래프 연동 기록용 분석기 3개
    for xi, xk in enumerate(X_KEYS):
        full[xk] = [('O' if row[xi] == r['actual'] else 'X') if row[xi] else '' for row, r in zip(x_rows, colored)]
        current[xk] = x_now[xi]
        labels[xk] = X_LABELS[xk]
    all_keys = keys + ['cold', 'cold_all', 'vote4', 'combo_a', 'combo_b', 'combo_c', 'combo_d', 'merge4', 'merge3', 'merge6'] + daily_keys + ['daily_mix', 'mix_normal', 'mix_recv', 'mix_plain'] + X_KEYS

    def runs(cells, mark):
        cur = mx = c3 = c4 = c5 = 0
        for x in cells:
            if x == mark:
                cur += 1
                mx = max(mx, cur)
            else:
                if cur >= 3:
                    c3 += 1
                if cur >= 4:
                    c4 += 1
                if cur >= 5:
                    c5 += 1
                cur = 0
        if cur >= 3:
            c3 += 1
        if cur >= 4:
            c4 += 1
        if cur >= 5:
            c5 += 1
        return {'max': mx, 'ge3': c3, 'ge4': c4, 'ge5': c5}

    def stats(cells):
        played = sum(1 for x in cells if x in ('O', 'X'))
        wins = sum(1 for x in cells if x == 'O')
        bets = [x for x in cells if x in ('O', 'X')]  # 쉼(빈칸)은 건너뛰고 건 판끼리 이어서 = 실제 베팅 기준
        return {'total': len(cells), 'played': played, 'wins': wins, 'losses': played - wins,
                'win': runs(cells, 'O'), 'lose': runs(cells, 'X'),
                'bet_win': runs(bets, 'O'), 'bet_lose': runs(bets, 'X')}

    history = {k: {'cells': full[k][-hist_n:], 'stats': stats(full[k][-hist_n:])} for k in all_keys}

    out = {k: full[k][-recent:] for k in all_keys}
    out['current'] = current
    out['history'] = history
    out['labels'] = labels
    out['daily_since'] = picked[0].get('since_gid') if picked else None
    out['daily_mode'] = (picked[0].get('mode') if picked else None) or 'normal'
    out['daily_retired'] = retired_keys
    # [사용자 규칙] 연패 분석기로 바꾼 직후 처음 WARMUP번(5개 다수결 픽이 뜬 판)은 종합 픽을 쉼.
    # (오늘 기록: 바꾼 뒤 1~10번째 리시버 34% → 고른 직후엔 반대로 맞는 경향)
    warm_left = 0
    if lose_mode and not pong_mode and since_g and _ru['c_warmup'] and len(gid_list) == len(acts):
        # [사용자 규칙 2026-12-22] 쉼은 픽이 나오든 말든 1판 = 1번
        seen = sum(1 for g in gid_list if g >= since_g)
        warm_left = max(0, _rules.num('c_warmup_n') - seen)
        if warm_left:
            current['daily_mix'] = None
            current['daily_mix_recv'] = None
            current['daily_mix_normal'] = None
    # [사용자 규칙 2026-12-22] 정상 분석기로 바뀐 직후 N판은 쉬고 흐름을 본다
    #   (백테스트 2,930판: 15판 쉼 → 4연패+ 3.98→3.39/100번, 세 구간 모두 줄어듦)
    warm_unit = '판'
    if (not lose_mode and not pong_mode and since_g and _ru.get('c_warmup_norm')
            and len(gid_list) == len(acts)):
        passed = sum(1 for g in gid_list if g >= since_g)
        nleft = max(0, _rules.num('c_warmup_norm_n') - passed)
        if nleft:
            warm_left, warm_unit = nleft, '판'
            current['daily_mix'] = None
            current['daily_mix_recv'] = None
            current['daily_mix_normal'] = None
    out['daily_warmup_left'] = warm_left
    out['daily_warmup_unit'] = warm_unit
    # 퐁당 분석기: 다음 판이 퐁당(직전 3장 번갈아)일 때만 종합 픽, 아니면 쉼
    pong_wait = bool(pong_mode and _ru['c_pong_only'] and not is_pong(acts, len(acts), _rules.num('c_pong_k')))
    if pong_wait:
        current['daily_mix'] = None
        current['daily_mix_recv'] = None
        current['daily_mix_normal'] = None
    out['daily_pong_wait'] = pong_wait
    # 리시버 상태 + 정상 줄 흐름 (최근 20판: 4연패+ 2번 → 리시버 켜기 고려 / 3연승+ 2번 → 정상 흐름 회복 중)
    nm20 = full['mix_normal'][-20:]
    out['receiver'] = {'on': bool(rv.get('on')), 'at': rv.get('at'), 'gid': rv.get('gid'),
                       'suggest_on': receiver.runs(nm20, 'X', 4) >= 2,
                       'normal_recovering': receiver.runs(nm20, 'O', 3) >= 2}
    # 분위기: 분석기 21개 픽을 모두 합친 최근 30판 / 100판 승률
    a0 = 5
    a1 = 5 + len(names)

    def _ana(n):
        tot = hit = 0
        for row, t in zip(src_rows[-n:], acts[-n:]):
            for v in row[a0:a1]:
                if v:
                    tot += 1
                    hit += v == t
        return {'n': tot, 'rate': round(hit / tot, 3) if tot else None}
    # 판당 1표 승률 (그 판에 건 픽들 중 맞은 비율) — 같은 소스를 쓰는 조합들이 한 판에 몰려
    # 여러 표로 세어져 널뛰던 문제를 막는다. 가중: 최근 20판에 1..20 가중치(최근일수록 무겁게)
    def _per_round(rows):
        out_r = []
        for row, t in rows:
            got = [v for v in row if v]
            out_r.append(sum(v == t for v in got) / len(got) if got else None)
        return out_r

    def _wrate(seq, n=20):
        xs = [x for x in seq if x is not None][-n:]
        if not xs:
            return None
        ws = range(1, len(xs) + 1)
        return round(sum(w * x for w, x in zip(ws, xs)) / sum(ws), 3)

    def _plain(seq, n=100):
        xs = [x for x in seq if x is not None][-n:]
        return round(sum(xs) / len(xs), 3) if xs else None
    ana_r = _per_round([(row[a0:a1], t) for row, t in zip(src_rows, acts)])
    combo_r = _per_round([([daily_cols[k][i] for k in daily_keys], t) for i, t in enumerate(acts)]) if daily_keys else []
    out['mood'] = {'ana20': _ana(20), 'ana30': _ana(30), 'ana100': _ana(100),
                   'ana_w': _wrate(ana_r), 'ana_100r': _plain(ana_r),
                   'combo_w': _wrate(combo_r), 'combo_100r': _plain(combo_r),
                   'combo_n': len([x for x in combo_r[-100:] if x is not None])}
    # [2027-01-01 23:44 사용자 "그래프나 종합 OX 들도 갖고 온 분석기의 과거 내역으로 바뀌어야 방향 잡기가 좋을 텐데, 내가 하던 게 이어지는 것 같아"]
    #   종합 OX 판·조합 % 숫자는 이미 새 분석기의 과거로 다시 계산되는데, 그래프(블록마다 찍어 둔 값)만 예전 분석기 값이 이어졌다.
    #   → 교체 전 블록들에 대해 '지금 분석기였다면 그때 화면에 떴을 조합 % · 100블록 평균'을 같은 식으로 계산해 그래프 쪽에 넘긴다.
    #     (그 블록의 신호가 나갈 때 값 = 그 블록 결과가 나오기 전까지의 기록으로 계산 — 화면 숫자와 같은 기준)
    try:
        # [2027-01-02 01:05 사용자 "분석기 교체를 해도 그래프가 바뀌질 않지"] 교체한 순간(_since0 = 다음 블록)에도 바로 계산한다.
        #   전엔 '교체 뒤 블록이 하나라도 끝난 뒤'에만 넘겨서, 교체 직후 한 블록(약 20초) 동안 예전 분석기 선이 그대로 보였다.
        if daily_keys and _since0 and len(_gl) == len(acts) and _gl:
            _bk = [[_gl[i], _wrate(combo_r[:i]), _plain(combo_r[:i])] for i in range(max(0, len(acts) - 160), len(acts)) if _gl[i] < _since0]
            from services.prediction import pattern_log as _plb
            _plb.set_back(_since0, [p for p in _bk if p[1] is not None])
            # [2027-01-02 10:53 사용자] 꺾임 대기 중 분석기를 바꾸면 새 분석기의 과거로 바로 방향을 읽는다 → 교체 전 블록의 '새 묶음이었다면 정방향 종합이 맞았나'도 같이 넘김
            _nm = full.get('mix_normal') or []
            if len(_nm) == len(acts):
                out['pyo_back'] = {'since': int(_since0), 'nm': {int(_gl[i]): _nm[i] for i in range(max(0, len(acts) - 120), len(acts)) if _gl[i] < _since0 and _nm[i] in ('O', 'X')}}
    except Exception as e:
        print(f'[summary] 그래프 과거 다시 계산 오류: {e}')
    out['daily_since_keys'] = {k: pk.get('own_since') for k, pk in zip(daily_keys, picked) if pk.get('own_since')}
    out['daily_excluded'] = excluded_now
    out['mix_rule'] = dict(mrule)   # 지금 종합 규칙(같은 색 최소·차이 최소·2:1 쉼·전부 같으면 쉼) — 쉼 설명 문구가 실제 이유를 말하게 하려고 같이 내보냄
    # 회차 번호·실제 색 (화면에 떴던 픽으로 다시 채점할 때 씀)
    tail = colored[-hist_n:]
    out['gids'] = [r.get('gameID') for r in tail]
    out['acts'] = ''.join('R' if r['actual'] == 'RED' else 'B' for r in tail)
    out['daily_meta'] = daily_meta
    return out


def _ewma(outcomes, lam=0.85):
    """최근 가중 승률(무한지평): 최근 판일수록 비중을 크게. outcomes=최근 결과(보류 제외, True=승).
    num=x+lam*num 재귀라 꼴찌 백테스트의 증분 EWMA와 매 시점 값이 같다."""
    if not outcomes:
        return None
    num = den = 0.0
    for x in outcomes:
        num = (1 if x else 0) + lam * num
        den = 1 + lam * den
    return round(num / den, 4) if den else None


def _analyzer_rows(colored, nxt, past):
    state = nxt.get('state') if nxt else None
    rates = analyzer_rates(past, state, [n for n, _, _ in ANALYZERS])
    used = {u['name'] for u in (nxt or {}).get('adaptive', {}).get('used', [])} if nxt else set()
    rows = []
    vmaps = []  # 회차마다 이름→투표 (같은 이름이 둘이면 첫 번째, 기존 next() 와 동일)
    for r in colored:
        m = {}
        for x in r['votes']:
            m.setdefault(x['name'], x)
        vmaps.append(m)
    for name, label, _ in ANALYZERS:
        outcomes, abstain, seq = [], 0, []
        for r, vm in zip(colored, vmaps):
            v = vm.get(name)
            if v is None or not v['color']:
                abstain += 1
                seq.append('A')
                continue
            win = v['color'] == r['actual']
            outcomes.append(win)
            seq.append('W' if win else 'L')
        vote = next((x for x in nxt['votes'] if x['name'] == name), None) if nxt else None
        rows.append({'name': name, 'label': label, 'abstain': abstain, 'next': vote, 'used': name in used,
                     'trend_rate': rates[name]['p_global'], 'state_rate': rates[name]['p_state'],
                     'rate15': round(sum(outcomes[-15:]) / len(outcomes[-15:]), 4) if outcomes[-15:] else None,
                     'n15': len(outcomes[-15:]),
                     'rate_ewma': _ewma(outcomes),
                     'rate50': round(sum(outcomes[-50:]) / len(outcomes[-50:]), 4) if outcomes[-50:] else None,
                     'n50': len(outcomes[-50:]),
                     'wins50': sum(outcomes[-50:]),
                     'hist50': [1 if o else 0 for o in outcomes[-50:]],
                     'state_n': rates[name]['n_state'], **summarize(outcomes, PREDICT_STATS_RECENT), **_streaks_abstain(seq)})
    return rows


def _next(nxt):
    if not nxt:
        return None
    out = {k: nxt.get(k) for k in ('gameID', 'pick', 'tally', 'tiebreak', 'votes', 'sim', 'grade', 'prob',
                                   'grade_info', 'pong20', 'shape_read',
                                   'state', 'majority', 'adaptive', 'method', 'final', 'candidates', 'best_single', 'ml', 'llm', 'last_color',
                                   'skip', 'skip_info', 'confidence', 'intervene', 'supervisor', 'flow_ai', 'shape', 'recency', 'orchestra',
                                   'lose_streak', 'supervisor_asked', 'regime', 'rhythm', 'streak_response', 'similar',
                                   'flow_watch', 'wide_flow', 'color_line', 'joker_risk', 'wave', 'exact', 'picture_note',
                                   'flow_exit', 'line_hold', 'streak_hot', 'balance_grow', 'balance_opp_line',
                                   'pong_short_surge', 'proposals', 'final_vote', 'ultra')}
    out['state_label'] = STATES.get(nxt.get('state'))
    out['method_labels'] = METHODS
    out['situation'] = situation_pick(nxt.get('votes'), nxt.get('state'), nxt.get('pick'))
    return out


def _intervene_stats(colored):
    """연패 중 회차: 흐름 기억 픽 vs 자동 전환 픽 (각 회차 직전 기록만으로 계산) + 실제로 개입한 회차 성적."""
    rows = [r for r in colored if (r.get('intervene') or {}).get('pick') and (r.get('final') or {}).get('pick')]
    live = [r['hit'] for r in colored if r.get('method') == 'intervene' and r.get('hit') is not None and not r.get('skip')]
    return {'memory': summarize([r['intervene']['pick'] == r['actual'] for r in rows], PREDICT_STATS_RECENT),
            'switch': summarize([r['final']['pick'] == r['actual'] for r in rows], PREDICT_STATS_RECENT),
            'live': summarize(live, PREDICT_STATS_RECENT)}


# OX 패널·1위 픽은 최근 1000판 기록과 현재 상태만 필요 → 최근 3000판만 훑어도 결과 동일(검증), 계산은 ~10배 빠름
OX_WINDOW = 3000


def build_lite(recs, nxt):
    """모바일용 가벼운 판: 다음 픽·최종 성적·OX 패널만 (전체 payload 보다 훨씬 빨리 만든다)."""
    resolved = [r for r in recs if r.get('actual') is not None]
    colored = [r for r in resolved if r['actual'] in ('RED', 'BLACK')]
    played = []
    for r in resolved:
        if not r.get('pick') or r.get('skip'):
            continue
        if r.get('actual') == 'JOKER':
            played.append(False)
        elif r.get('hit') is not None:
            played.append(r['hit'])
    jokers = [r['gameID'] for r in resolved[-1500:] if r.get('actual') == 'JOKER']
    return {
        'next': _next(nxt),
        'final': summarize(played, PREDICT_STATS_RECENT),
        'ox_panels': dict(_ox_panels(colored[-OX_WINDOW:], [n for n, _, _ in ANALYZERS], 50, nxt), jokers=jokers),
    }


def build_payload(recs, nxt, past, ox=None):
    resolved = [r for r in recs if r.get('actual') is not None]
    colored = [r for r in resolved if r['actual'] in ('RED', 'BLACK')]
    # 조커는 패로 넣어 성적·연패에 반영 (예전 hit=None 기록도 보정)
    judged = []
    for r in resolved:
        if not r.get('pick'):
            continue
        if r.get('actual') == 'JOKER':
            judged.append({**r, 'hit': False})
        elif r.get('hit') is not None:
            judged.append(r)
    played = [r for r in judged if not r.get('skip')]
    jokers = [r['gameID'] for r in resolved[-1500:] if r.get('actual') == 'JOKER']
    return {
        'next': _next(nxt),
        'final': summarize([r['hit'] for r in played], PREDICT_STATS_RECENT),
        'all': summarize([r['hit'] for r in judged], PREDICT_STATS_RECENT),
        'skipped': summarize([r['hit'] for r in judged if r.get('skip')], PREDICT_STATS_RECENT),
        'live': summarize([r['hit'] for r in played if not r.get('sim')], PREDICT_STATS_RECENT),
        'bet': bet_record(resolved, BET_RECENT_N),
        'methods': _method_stats(colored),
        'intervene': _intervene_stats(colored),
        'analyzers': _analyzer_rows(colored, nxt, past),
        'top_pick_hist': _leader_pick_hist(colored[-OX_WINDOW:], [n for n, _, _ in ANALYZERS], 50),
        'ox_panels': ox if ox is not None else dict(
            _ox_panels(colored[-OX_WINDOW:], [n for n, _, _ in ANALYZERS], 50, nxt), jokers=jokers),
        'agreement': agreement(colored, ANALYZERS),
        'calibration': _calibration(colored),
        # 첫 페이지(최근 N행)만 보내므로 끝부분+여유분만 행으로 만든다 (연승/연패 칸은 여유분 안에서 이어져 값 동일)
        'history': page(build_rows(recs[-(PREDICT_HISTORY_SEND + 500):]), limit=PREDICT_HISTORY_SEND),
        'recent': [{k: r.get(k) for k in ('gameID', 'pick', 'actual', 'hit', 'sim', 'grade', 'skip')}
                   for r in reversed(resolved[-PREDICT_RECENT_SEND:])],
        'counts': {'live': sum(1 for r in resolved if not r.get('sim')),
                   'sim': sum(1 for r in resolved if r.get('sim'))},
    }
