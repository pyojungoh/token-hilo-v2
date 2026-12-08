"""실행: python -m pytest tests  (또는 python tests/test_research.py). Cursor API 는 부르지 않고 가짜 답으로 검사."""
import json
import os
import sys
import tempfile

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from services.research.backtest import evaluate, p_value  # noqa: E402
from services.research.features import features, rows  # noqa: E402
from services.research.registry import Registry  # noqa: E402
from services.research.rules import describe, matches, normalize  # noqa: E402
from services.research.service import ResearchService  # noqa: E402

C = {'R': 'RED', 'B': 'BLACK'}


def cards(s, start=1000):
    out = []
    for i, x in enumerate(s):
        c = {'gameID': start + i, 'color': C[x]}
        if i >= 15:
            c['match'] = C[s[i - 15]] == c['color']
        out.append(c)
    return out


def test_features():
    f = features(cards('RBRBRBRBRBRBRBRBRBRRRBB'))
    assert f['cur_run'] == 2 and f['cur_color'] == 'BLACK' and f['prev_runs'][0] == 3
    assert f['last_rel'].startswith('XXYYY') and f['pong_len'] == 0 and f['state'] == 'line_2'
    assert f['run_types'].startswith('LPPP') and f['chunk_lines'] == 2 and f['groups'] == []


def test_shape_groups():
    # 퐁당 20 → 줄2 줄2(덩어리 2줄) → 1개 → 줄3(줄 1개) → 1개 → 지금 1개째
    f = features(cards('RB' * 10 + 'RRBBRBBBRB'))
    assert f['groups'] == [1, 2] and f['run_types'].startswith('PLPLL') and f['chunk_lines'] == 0


def test_normalize_rejects_bad_rules():
    for bad in ({'when': {}, 'predict': 'same'}, {'when': {'cur_run': [2, 3]}, 'predict': 'maybe'},
                {'when': {'hack': 1}, 'predict': 'same'}, {'when': {'last_rel': 'XZ'}, 'predict': 'flip'},
                {'when': {'cur_run': [1, 1]}, 'predict': 'RED'}, {'when': {'red15': [8, None]}, 'predict': 'same'}):
        try:
            normalize(bad)
        except ValueError:
            continue
        raise AssertionError(bad)
    r = normalize({'name': 'a', 'when': {'cur_run': [2, None], 'phases': ['L_long', None]}, 'predict': 'flip'})
    assert '→ 직전 색과 반대' in describe(r)


def test_matches_prefix_and_range():
    r = normalize({'when': {'cur_run': [2, 2], 'last_rel': 'XXY', 'prev_runs': [3]}, 'predict': 'flip'})
    assert matches(r, features(cards('RBRBRBRBRBRBRBRBRBRRRBB')))


def test_backtest_finds_real_signal_and_rejects_noise():
    rs = rows(cards('RRBB' * 120))                       # 늘 2개에서 꺾임
    good = evaluate(normalize({'when': {'cur_run': [2, 2]}, 'predict': 'flip'}), rs)
    assert good['passed'] and good['test']['rate'] == 1.0
    bad = evaluate(normalize({'when': {'cur_run': [2, 2]}, 'predict': 'same'}), rs)
    assert not bad['passed'] and '학습 구간 적중률' in bad['verdict']
    assert p_value(10, 10) < 0.01 and p_value(5, 10) > 0.5


class _Rates:
    pass


def _service(answer):
    d = tempfile.mkdtemp()
    reg = Registry(os.path.join(d, 'rules.json'))
    svc = ResearchService(registry=reg, ask=lambda p: (answer if '2단계: 최종' in p else PROBES, 1000), available=lambda: (True, ''),
                          log_file=os.path.join(d, 'log.jsonl'), usage_file=os.path.join(d, 'u.json'), run_async=False)
    return svc, reg


PROBES = json.dumps({'thinking': '퐁당 길이 확인',
                     'probes': [{'name': '긴 퐁당', 'when': {'pong_len': [3, None]}, 'predict': 'flip'},
                                {'name': '2개째', 'when': {'cur_run': [2, 2]}, 'predict': 'flip'},
                                {'name': '틀린 형식', 'when': {'red15': [8, None]}, 'predict': 'same'}]},
                    ensure_ascii=False)

ANSWER = json.dumps({'observation': '2개 줄 뒤 꺾임', 'next_idea': '3개 줄',
                     'rules': [{'name': '2개 꺾임', 'idea': '줄이 2개에서 끝남', 'when': {'cur_run': [2, 2]}, 'predict': 'flip'},
                               {'name': '이상한 것', 'when': {'nope': 1}, 'predict': 'same'},
                               {'name': '반대', 'when': {'cur_run': [2, 2]}, 'predict': 'same'}]}, ensure_ascii=False)


def test_session_adopts_only_validated_rules():
    svc, reg = _service(ANSWER)
    cs = cards('RRBB' * 120)
    assert svc.maybe_run(cs, force=True) is True
    s = svc.report()['sessions'][0]
    assert s['status'] == 'ok' and 'RRBB' not in s['prompt'][-100:]
    adopted = [h for h in s['hypotheses'] if h.get('adopted')]
    assert len(adopted) == 1 and 'error' in s['hypotheses'][1]
    assert [r['name'] for r in reg.active()] == ['2개 꺾임']
    assert svc.maybe_run(cs) is False                     # 간격 안 지남
    svc.maybe_run(cs, force=True)                         # 같은 규칙 다시 내면 채택 안 함
    assert len(reg.active()) == 1
    assert '이미 켜져 있는' in svc.report()['sessions'][0]['hypotheses'][0]['result']['verdict']


def test_hidden_test_period_not_in_prompt():
    svc, _ = _service(ANSWER)
    cs = cards('RRBB' * 85 + 'RBRB' * 35)                 # 최근(검증) 구간만 퐁당
    svc.maybe_run(cs, force=True)
    flow = svc.report()['sessions'][0]['prompt'].split('1이 이어지면 퐁당): ')[1].split('\n')[0]
    assert '1 1 1' not in flow and '2 2 2' in flow


def test_probes_counted_on_train_only_and_sent_to_final_step():
    svc, _ = _service(ANSWER)
    svc.maybe_run(cards('RRBB' * 85 + 'RBRB' * 35), force=True)   # 긴 퐁당은 검증 구간에만 있음
    s = svc.report()['sessions'][0]
    long_pong, second, bad = s['probes']
    assert long_pong['all']['n'] == 0                                  # 숨긴 구간은 안 셈
    assert second['all']['rate'] == 1.0 and second['early']['n'] and second['late']['n']
    assert 'error' in bad
    assert '확인을 요청한 조건의 학습 구간 결과' in s['prompt'] and '2개째' in s['prompt']
    assert s['thinking'] == '퐁당 길이 확인'


def test_retired_rule_can_be_adopted_again():
    svc, reg = _service(ANSWER)
    svc.maybe_run(cards('RRBB' * 120), force=True)
    rule = reg.active()[0]
    svc.refresh_live(cards('RRBB' * 120 + 'RRRBBB' * 30))
    assert reg.active() == []
    hyp = svc.judge([{'name': rule['name'], 'when': rule['when'], 'predict': rule['predict']}], cards('RRBB' * 120))[0]
    assert hyp['adopted'] is True and len(reg.active()) == 1


def test_live_retire():
    svc, reg = _service(ANSWER)
    svc.maybe_run(cards('RRBB' * 120), force=True)
    later = cards('RRBB' * 120 + 'RRRBBB' * 30)           # 채택 후 패턴이 바뀜 → 2개째에 이어짐
    retired = svc.refresh_live(later)
    assert retired and svc.pending_retired()
    assert reg.active() == [] and '실전' in reg.retired()[0]['retired_why']


def test_orchestra_brief_is_in_front_of_the_train_data():
    svc, _ = _service(ANSWER)
    svc.maybe_run(cards('RRBB' * 120), force=True, brief='색 줄 color_run 최근 40%')
    prompt = svc.report()['sessions'][0]['probe_prompt']
    assert '오케스트라 지시' in prompt and 'color_run' in prompt
    assert prompt.find('오케스트라 지시') < prompt.find('학습 구간 데이터')


def test_urgent_bypasses_interval_and_daily_max():
    """4연패 긴급 연구는 30분·하루 한도를 넘어도 연다. 사용 횟수는 안 센다."""
    import services.prediction.streak_gate as sg
    d = tempfile.mkdtemp()
    sg.GATE_FILE = os.path.join(d, 'gate.json')
    sg._state = None
    sg.force_idle()
    sg.on_streak(4, 9999)
    svc, _ = _service(ANSWER)
    cs = cards('RRBB' * 120)
    assert svc.maybe_run(cs, force=True) is True
    assert svc.status()['used_today'] == 1
    assert svc.maybe_run(cs) is False
    # 하루 한도를 꽉 채운 것처럼 보이게
    svc._usage = {'date': svc._usage['date'], 'count': 99}
    assert svc.maybe_run(cs, force=True) is False
    assert svc.maybe_run(cs, urgent=True, brief='긴급: 4연패') is True
    assert svc.status()['used_today'] == 99
    assert svc.report()['sessions'][0].get('urgent') is True
    assert sg.status()['phase'] == 'idle'  # 긴급 세션 끝나면 바로 다시 참여


def test_analyzer_votes_only_after_adoption():
    import services.prediction.research_analyzer as ra
    from services.prediction.context import Context
    svc, reg = _service(ANSWER)
    cs = cards('RRBB' * 120)
    svc.maybe_run(cs, force=True)
    ra.registry = reg
    last = cs[-1]['gameID']
    before = Context(last, cs[:-1], None, cs[:-1])
    assert ra.ai_research(before)[0] is None
    after = cards('RRBB' * 121)
    ctx = Context(last + 2, after[:-2], None, after[:-2])   # ...RRBB|RR → 2개째, 꺾임 예상
    assert ra.ai_research(ctx)[0] == 'BLACK'


if __name__ == '__main__':
    for name, fn in list(globals().items()):
        if name.startswith('test_'):
            fn()
            print('통과', name)
