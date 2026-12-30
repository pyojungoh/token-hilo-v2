#!/usr/bin/env python3
"""HL 연습 데스크(17번 HL1.5회수5단계 등) 규칙을 카드 20,000장에 돌려 보는 계산기 — 서버 practice.py 의 HL 분기와 같은 식.
사용: python3 hl_sim.py            # 17번 기준 + 변형(같은 숫자 연속 뒤 쉼 등)
규칙 키: only(거는 배당) · rec_only(회수 중 배당) · cap(포기 단계) · even(본전만) · after_win(직전 정배 성공 뒤에만)
         rep_rest=N (같은 숫자가 연속으로 나온 뒤 N장 쉼) · rep_win=1 (같은 숫자 연속 뒤엔 정배 가상 성공이 나올 때까지 쉼)"""
import json, sys

HILO_RATE = {'HI': {2: 1.05, 3: 1.2, 4: 1.33, 5: 1.5, 6: 1.65, 7: 1.9, 8: 2.0, 9: 2.3, 11: 3.5, 12: 6, 13: 10},
             'LO': {3: 10, 4: 6, 5: 3.5, 6: 2.3, 7: 2.0, 8: 1.9, 9: 1.65, 11: 1.5, 12: 1.33, 13: 1.2, 1: 1.05}}
_RANK = {2: 1, 3: 2, 4: 3, 5: 4, 6: 5, 7: 6, 8: 7, 9: 8, 11: 9, 12: 10, 13: 11, 1: 12}


def fav(prev):
    if not prev or prev.get('joker'): return None
    r = _RANK.get(prev.get('number'))
    return None if r is None or r == 7 else ('HI' if r <= 6 else 'LO')


def pick(prev):
    if not prev or prev.get('joker'): return None
    n = prev.get('number')
    return 'HI' if n in (3, 4, 5) else ('LO' if n in (11, 12, 13) else None)


def result(pk, prev, cur):
    rate = HILO_RATE[pk][prev['number']]
    if not cur or cur.get('joker'): return False, rate
    a, b = _RANK.get(cur.get('number')), _RANK.get(prev.get('number'))
    if a is None or b is None or a == b: return False, rate
    return ((a > b) if pk == 'HI' else (a < b)), rate


def same(a, b):
    return bool(a and b and not a.get('joker') and not b.get('joker') and a.get('number') == b.get('number'))


def run(cards, pz):
    base = float(pz.get('martin', 0.5)); loss = 0.0; n = 0
    pl = 0.0; low = 0.0; giveup = 0; bets = 0; wins = 0; run_ = 0; mx = 0; max_amt = 0.0; rest = 0; rest_win = False
    seqs = []
    for i in range(2, len(cards)):
        prev, cur, pp = cards[i - 1], cards[i], cards[i - 2]
        # 같은 숫자 연속(prev == pp) → 쉼
        if pz.get('rep_rest') and same(prev, pp):
            rest = int(pz['rep_rest'])
        if pz.get('rep_win') and same(prev, pp):
            rest_win = True
        hp = pick(prev)
        if hp and pz.get('after_win'):
            f = fav(pp)
            hp = hp if (f and result(f, pp, prev)[0]) else None
        if not hp:
            continue
        if pz.get('rep_next') and same(prev, pp):
            continue   # 같은 숫자가 연속으로 나온 바로 다음 장만 쉼 (그 뒤엔 그대로)
        hw, hr = result(hp, prev, cur)
        if pz.get('only') and hr not in pz['only']: continue
        if pz.get('rec_only') and loss > 0 and hr not in pz['rec_only']: continue
        if rest > 0:
            rest -= 1; continue
        if rest_win:
            f = fav(prev)
            if f and result(f, prev, cur)[0]: rest_win = False
            continue
        if pz.get('cap') and n >= int(pz['cap']):
            giveup += 1; seqs.append(-loss); loss = 0.0; n = 0
        amt = base if loss <= 0 else round((loss + (0 if pz.get('even') else base)) / (hr - 1) + 1e-9, 2)
        bets += 1; max_amt = max(max_amt, amt)
        if hw:
            pl += amt * (hr - 1); wins += 1; run_ = 0
            got = amt * (hr - 1) - (0 if pz.get('even') else base)
            loss = 0.0 if loss <= 0 else max(0.0, loss - got)
            if loss < 0.05: loss = 0.0
        else:
            pl -= amt; run_ += 1; mx = max(mx, run_); loss += amt
        n = 0 if loss <= 0 else n + (0 if hw else 1)
        low = min(low, pl)
    return dict(bets=bets, rate=wins / bets * 100 if bets else 0, pl=pl, low=low, giveup=giveup, mx=mx, max_amt=max_amt)


def main():
    rows = json.load(open(sys.argv[1] if len(sys.argv) > 1 else '/tmp/cards20k.json'))['rows']
    rows.sort(key=lambda r: int(r['gameID']))
    cards = [{'number': r.get('number'), 'joker': bool(r.get('joker'))} for r in rows]
    d17 = {'martin': 0.5, 'only': [1.5, 1.33], 'cap': 5, 'even': True, 'rec_only': [1.5]}
    scen = [('17번 그대로', d17), ('같은숫자 바로 다음 장만 쉼', dict(d17, rep_next=1)), ('18번+바로 다음 장만 쉼', dict(d17, after_win=True, rep_next=1)),
            ('같은숫자 뒤 1장 쉼', dict(d17, rep_rest=1)), ('같은숫자 뒤 2장 쉼', dict(d17, rep_rest=2)), ('같은숫자 뒤 3장 쉼', dict(d17, rep_rest=3)),
            ('같은숫자 뒤 정배성공까지 쉼', dict(d17, rep_win=1)),
            ('18번(성공 뒤에만)', dict(d17, after_win=True)), ('18번+같은숫자 1장 쉼', dict(d17, after_win=True, rep_rest=1))]
    print(f"카드 {len(cards)}장 ({rows[0]['gameID']}~{rows[-1]['gameID']}) · 조커 {sum(c['joker'] for c in cards)}장 · 같은 숫자 연속 {sum(same(cards[i], cards[i-1]) for i in range(1, len(cards)))}번")
    print(f"{'규칙':26} {'건':>5} {'성공률':>6} {'수익C':>8} {'최저C':>8} {'포기':>4} {'최장':>4} {'최대금액':>7}")
    for name, pz in scen:
        s = run(cards, pz)
        print(f"{name:26} {s['bets']:5d} {s['rate']:5.1f}% {s['pl']:+8.1f} {s['low']:8.1f} {s['giveup']:4d} {s['mx']:4d} {s['max_amt']:7.1f}")
    # 반쪽씩(앞 1만·뒤 1만)도 — 한 표본의 운인지 보려고
    for lab, part in (('앞 1만장', cards[:10000]), ('뒤 1만장', cards[10000:])):
        print(f"--- {lab}")
        for name, pz in scen:
            s = run(part, pz)
            print(f"{name:26} {s['bets']:5d} {s['rate']:5.1f}% {s['pl']:+8.1f} {s['low']:8.1f} {s['giveup']:4d} {s['mx']:4d} {s['max_amt']:7.1f}")


if __name__ == '__main__':
    main()
