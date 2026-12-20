"""모바일 버튼 분석기 교체: 코드 REPICK 보다 나중에 누른 것이 이긴다."""
from datetime import datetime

from services.prediction import daily_combo as dc


def test_request_overrides_older_code_repick(monkeypatch, tmp_path):
    monkeypatch.setattr(dc, 'REQ_FILE', str(tmp_path / 'r.json'))
    monkeypatch.setattr(dc, 'REPICK', '2026-12-20 10:33')
    monkeypatch.setattr(dc, 'REPICK_KIND', 'lose')
    monkeypatch.setattr(dc, '_req', {'at': '', 'kind': ''})
    assert dc.current_repick() == ('2026-12-20 10:33', 'lose')
    dc.request_repick('normal', now=datetime(2026, 12, 20, 11, 0, 5, tzinfo=dc.KST))
    assert dc.current_repick() == ('2026-12-20 11:00:05', 'normal')
    monkeypatch.setattr(dc, 'REPICK', '2026-12-20 11:10')      # 나중에 코드로 바꾸면 코드가 이김
    assert dc.current_repick() == ('2026-12-20 11:10', 'lose')
    dc.request_repick('weird', now=datetime(2026, 12, 20, 11, 20, tzinfo=dc.KST))
    assert dc.current_repick()[1] == 'normal'


def test_recommend_rules():
    from services.prediction.flow_report import recommend
    def rep(n0, r0, n1, r1, nmx=4, rmx=4, pong=24):
        return {'blocks': [{'normal': {'rate': n0}, 'recv': {'rate': r0}, 'pong_pct': pong},
                           {'normal': {'rate': n1}, 'recv': {'rate': r1}}],
                'last30': {'normal': {'max_lose': nmx}, 'recv': {'max_lose': rmx}}}
    assert recommend(rep(.46, .54, .48, .52))['kind'] == 'lose'
    assert recommend(rep(.46, .54, .48, .52))['recv'] == 'on'
    assert recommend(rep(.55, .45, .52, .48))['kind'] == 'normal'
    assert recommend(rep(.55, .45, .52, .48))['recv'] == 'off'
    assert recommend(rep(.50, .50, .50, .50, nmx=6, rmx=3))['kind'] == 'lose'
    assert recommend(rep(.50, .50, .50, .50, nmx=3, rmx=6))['kind'] == 'normal'
    assert recommend(rep(.48, .52, .5, .5, pong=35))['kind'] == 'pong'
    assert recommend({'blocks': [], 'last30': {}}, chop=True)['chop'] is True


def test_recommend_prefers_fewer_long_streaks():
    from services.prediction.flow_report import recommend
    rep = {'blocks': [{'normal': {'rate': .55, 'lose4': 3}, 'recv': {'rate': .45, 'lose4': 0}, 'pong_pct': 20},
                      {'normal': {'rate': .52, 'lose4': 1}, 'recv': {'rate': .48, 'lose4': 1}}],
           'last30': {'normal': {'max_lose': 5}, 'recv': {'max_lose': 3}}}
    assert recommend(rep)['kind'] == 'lose'      # 승률은 정상이 높아도 긴 연패가 리시버 쪽이 훨씬 적으면 리시버
