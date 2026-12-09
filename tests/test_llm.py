"""실행: python tests/test_llm.py. Cursor API 는 부르지 않고 가짜 응답으로 검사."""
import os
import sys
import tempfile

import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import services.prediction.llm_service as svc  # noqa: E402
from services.prediction.llm_prompt import build_prompt, parse_answer  # noqa: E402
from services.prediction.llm_report import report  # noqa: E402


@pytest.fixture(autouse=True)
def _enable_llm(monkeypatch):
    """기본 설정은 LLM_ENABLED=0 이라, 모듈 단위 테스트만 켠다."""
    monkeypatch.setattr(svc, 'LLM_ENABLED', 1)


class FakeTracker:
    def __init__(self):
        self.rec = {'gameID': 30, 'actual': None, 'lose_streak': 4, 'state': 'pong',
                    'votes': [{'name': 'good', 'color': 'RED'}],
                    'final': {'pick': 'BLACK', 'method': 'adaptive'}}
        self.asked = False
        self.saved = None

    def supervisor_inputs(self):
        if self.asked or self.rec.get('lose_streak', 0) < 3:
            return None
        table = [{'name': 'good', 'wins': 8, 'n': 10, 'rate': 0.8}]
        return 30, self.rec, {'good': '잘맞는분석'}, table

    def mark_supervisor_asked(self, gid):
        self.asked = True
        return self.rec['actual'] is None

    def actuals(self, gids):
        return getattr(self, '_actuals', {})

    def set_supervisor(self, gid, info):
        if self.rec['actual'] is not None:
            return False
        self.saved = info
        pick = 'RED' if 'good' in info['analyzers'] else None
        return {'pick': pick, 'analyzers': info['analyzers']}


def _service(tracker, answer='{"seats": {"color": "good"}, "reason": "최근 성적이 좋음"}', resolved_first=False):
    def ask(prompt):
        assert '잘맞는분석' in prompt and 'seats' in prompt
        if resolved_first:
            tracker.rec['actual'] = 'RED'
        return answer, 1200
    d = tempfile.mkdtemp()
    return svc.LlmService(tracker, ask=ask, available=lambda: (True, ''), usage_file=os.path.join(d, 'usage.json'),
                          run_async=False, log_file=os.path.join(d, 'log.jsonl'))


CARDS = [{'gameID': g, 'color': c} for g, c in zip(range(27, 30), ['BLACK', 'RED', 'RED'])]


def test_parse_answer_keeps_known_ids_only():
    names, reason = parse_answer('{"analyzers": ["good", "없는것"], "reason": "줄"}', {'good'})
    assert names == ['good'] and reason == '줄'
    assert parse_answer('색은 RED', {'good'})[0] == []


def test_prompt_asks_for_analyzers_not_a_color():
    t = FakeTracker()
    p = build_prompt(t.rec, ['RED', 'RED', 'BLACK'], {'good': '잘맞는분석'},
                     [{'name': 'good', 'wins': 8, 'n': 10, 'rate': 0.8}])
    assert 'seats' in p and 'good' in p and '다음 카드 색을 직접 고르지 마라' in p
    assert '자리' in p and '지난 지휘' in p


def test_records_answer_and_counts_usage():
    t = FakeTracker()
    s = _service(t)
    assert s.maybe_request(CARDS) is True
    assert t.saved['analyzers'] == ['good'] and s.status()['used_today'] == 1
    assert s.maybe_request(CARDS) is False


def test_no_cap_and_only_when_four_streak_starts():
    t = FakeTracker()
    s = _service(t)
    s._usage = {'date': svc.date.today().isoformat(), 'count': 500}
    assert s.maybe_request(CARDS) is True
    t.asked = False
    t.saved = None
    t.rec['lose_streak'] = 2
    assert s.maybe_request(CARDS) is False
    t.rec['lose_streak'] = 3
    assert s.maybe_request(CARDS) is True


def test_late_answer_discarded():
    t = FakeTracker()
    s = _service(t, resolved_first=True)
    s.maybe_request(CARDS)
    assert t.saved is None and '결과가 나옴' in s.status()['last_error']


def test_stops_after_key_rejected():
    t = FakeTracker()

    def ask(prompt):
        raise RuntimeError('startup_error: Invalid User API Key')
    d = tempfile.mkdtemp()
    s = svc.LlmService(t, ask=ask, available=lambda: (True, ''), usage_file=os.path.join(d, 'usage.json'),
                       run_async=False, log_file=os.path.join(d, 'log.jsonl'))
    s.maybe_request(CARDS)
    st = s.status()
    assert st['enabled'] is False and '거부' in st['reason']
    assert s.maybe_request(CARDS) is False
    assert s.log()[0]['status'] == 'error'


def test_past_hit_goes_into_the_next_question():
    t = FakeTracker()
    prompts = []

    def ask(prompt):
        prompts.append(prompt)
        return '{"seats": {"color": "good"}, "reason": "줄이 이어짐"}', 10
    d = tempfile.mkdtemp()
    s = svc.LlmService(t, ask=ask, available=lambda: (True, ''), usage_file=os.path.join(d, 'usage.json'),
                       run_async=False, log_file=os.path.join(d, 'log.jsonl'))
    assert s.maybe_request(CARDS) is True
    t.asked = False
    t._actuals = {30: 'RED'}
    assert s.maybe_request(CARDS) is True
    assert '30회' in prompts[1] and '맞음' in prompts[1] and '줄이 이어짐' in prompts[1]
    assert 'color=good' in prompts[1]


def test_lesson_names_wrong_seat_and_later_hits():
    t = FakeTracker()
    t.played_span = lambda *args: (3, 8)
    prompts = []

    def ask(prompt):
        prompts.append(prompt)
        return '{"seats": {"color": "good"}, "reason": "줄이 이어짐"}', 10
    d = tempfile.mkdtemp()
    s = svc.LlmService(t, ask=ask, available=lambda: (True, ''), usage_file=os.path.join(d, 'usage.json'),
                       run_async=False, log_file=os.path.join(d, 'log.jsonl'))
    assert s.maybe_request(CARDS) is True
    t.asked = False
    t._actuals = {30: 'BLACK'}
    assert s.maybe_request(CARDS) is True
    text = prompts[1]
    assert 'color=good' in text and '틀린 자리: good' in text and '3/8' in text


def test_activity_log_kept_and_scored():
    t = FakeTracker()
    s = _service(t)
    s.maybe_request(CARDS)
    log = s.log()
    assert log[0]['status'] == 'ok' and log[0]['pick'] == 'RED' and '잘맞는분석' in log[0]['prompt']
    again = svc.LlmService(t, available=lambda: (True, ''), usage_file=s._usage_file, log_file=s._log_file)
    assert again.entries()[0]['gameID'] == 30
    r = report(log, s.entries(), {30: 'RED'})
    assert r['calls'][0]['hit'] is True and r['wins'] == 1 and r['judged'] == 1


if __name__ == '__main__':
    for name, fn in list(globals().items()):
        if name.startswith('test_'):
            fn()
            print('통과', name)
