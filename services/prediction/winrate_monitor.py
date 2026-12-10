"""승률 건강검진 + 작업 일지 (진단 → 판단 → 기록, 사람처럼).
최근 여러 창(기본 50/100/300판)의 메인 픽 승률을 Wilson 95% 구간으로 본다.
- 큰 창(WINRATE_BIG판) '상한선'이 WINRATE_BAD 미만이면 '진짜 저하'(노이즈 아님)로 보고
  어느 방식·구간이 까먹는지 원인 단서를 찾아 일지에 남긴다.
- 그 외 낮은 건 '정상(노이즈 범위)'로 넘긴다. 50판은 ±14%p라 그 자체로는 판단하지 않는다.
상태(ok/bad/warming)가 바뀔 때만 일지에 한 줄 쌓아 매 회차 도배를 막는다.
records_asc: 회차 오름차순, 각 원소에 hit·skip·method·shape(state) 를 기대한다."""
import json
import os
import time
from math import sqrt

from config import WINRATE_BAD, WINRATE_BIG, WINRATE_LOG, WINRATE_LOG_MAX

WINDOWS = sorted({50, 100, WINRATE_BIG})
STATE_KO = {'pong': '퐁당', 'line_2': '2줄', 'line_3p': '3줄+', 'line_end': '줄끝', 'line': '줄', '-': '기타'}
METHOD_KO = {'switch': '자동전환', 'recent': '최근패턴', 'orchestra': '지휘', 'rhythm': '오르내림',
             'wave': '장단', 'color_line': '색줄', 'intervene': 'AI개입', 'research': '연패대응',
             'ride': '줄타기', 'exact': '같은그림', 'flow': '흐름', 'line_hold': '줄유지'}


def _wilson(wins, n):
    if not n:
        return {'rate': None, 'lo': None, 'hi': None, 'n': 0}
    p = wins / n
    z = 1.96
    d = 1 + z * z / n
    c = (p + z * z / (2 * n)) / d
    h = z * sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return {'rate': round(p, 4), 'lo': round(max(0.0, c - h), 4), 'hi': round(min(1.0, c + h), 4), 'n': n}


def _played(records_asc):
    return [r for r in (records_asc or []) if r.get('hit') is not None and not r.get('skip') and not r.get('sim')]


def _state_of(r):
    return (r.get('shape') or {}).get('state') or r.get('state') or '-'


def _windows(played):
    out = {}
    for w in WINDOWS:
        sub = played[-w:]
        out[w] = _wilson(sum(1 for r in sub if r.get('hit')), len(sub))
    return out


def _worst(sub, keyfn, ko, min_n=30):
    agg = {}
    for r in sub:
        k = keyfn(r)
        d = agg.setdefault(k, [0, 0])
        d[0] += 1
        d[1] += 1 if r.get('hit') else 0
    worst = None
    for k, (n, w) in agg.items():
        if n >= min_n:
            rate = w / n
            if worst is None or rate < worst['rate']:
                worst = {'key': ko.get(k, k), 'rate': round(rate, 4), 'n': n}
    return worst


class WinrateMonitor:
    def __init__(self, path=WINRATE_LOG):
        self._path = path
        self._data = self._load()
        self._current = {}

    def _load(self):
        try:
            with open(self._path, encoding='utf-8') as f:
                return json.load(f)
        except (OSError, ValueError):
            return {'last_verdict': None, 'log': []}

    def _save(self):
        os.makedirs(os.path.dirname(self._path), exist_ok=True)
        tmp = self._path + '.tmp'
        with open(tmp, 'w', encoding='utf-8') as f:
            json.dump(self._data, f, ensure_ascii=False)
        os.replace(tmp, self._path)

    def check(self, records_asc):
        """매 회차 호출. 승률 창을 갱신하고, 상태가 바뀌면 일지에 한 줄 남긴다."""
        played = _played(records_asc)
        wins = _windows(played)
        self._current = wins
        big = wins.get(WINRATE_BIG) or {}
        n = big.get('n') or 0
        if n < WINRATE_BIG:
            verdict = 'warming'
        elif big.get('hi') is not None and big['hi'] < WINRATE_BAD:
            verdict = 'bad'
        else:
            verdict = 'ok'
        if verdict == self._data.get('last_verdict'):
            return verdict
        entry = {'at': time.time(), 'verdict': verdict,
                 'rate': big.get('rate'), 'lo': big.get('lo'), 'hi': big.get('hi'), 'n': n}
        if verdict == 'bad':
            sub = played[-WINRATE_BIG:]
            wm = _worst(sub, lambda r: r.get('method') or '-', METHOD_KO)
            ws = _worst(sub, _state_of, STATE_KO)
            entry['cause'] = {'method': wm, 'state': ws}
            cm = f"{wm['key']} {wm['rate'] * 100:.0f}%({wm['n']})" if wm else '-'
            cs = f"{ws['key']} {ws['rate'] * 100:.0f}%({ws['n']})" if ws else '-'
            entry['msg'] = (f"최근 {WINRATE_BIG}판 {big['rate'] * 100:.1f}% (상한 {big['hi'] * 100:.1f}% < "
                            f"{WINRATE_BAD * 100:.0f}%) — 진짜 저하. 주범 방식 {cm}, 구간 {cs}")
            entry['action'] = f"권장: {wm['key']} 비중 낮추기 / {cs} 구간 대응 점검 (자동적용은 꺼짐)" if wm else '권장: 원인 데이터 더 모으기'
        elif verdict == 'ok':
            entry['msg'] = f"최근 {WINRATE_BIG}판 {big['rate'] * 100:.1f}% — 정상 범위(노이즈). 개입 안 함"
        else:
            entry['msg'] = f"데이터 모으는 중 ({n}/{WINRATE_BIG}판)"
        self._data['log'] = ([entry] + self._data.get('log', []))[:WINRATE_LOG_MAX]
        self._data['last_verdict'] = verdict
        self._save()
        return verdict

    def report(self, send=12):
        return {'windows': self._current, 'verdict': self._data.get('last_verdict'),
                'log': self._data.get('log', [])[:send]}
