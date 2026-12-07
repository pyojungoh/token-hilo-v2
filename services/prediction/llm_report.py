"""Cursor AI 활동 기록 + 실제 결과를 붙여 화면용으로 정리. 적중률은 결과 전에 답이 도착한(ok) 호출만 센다."""
STATUS_TEXT = {
    'asking': '묻는 중', 'ok': '답 받음', 'parse_fail': '답 해석 실패', 'timeout': '너무 늦어 버림',
    'late': '결과가 먼저 나와 버림', 'error': '오류',
}


def _with_result(e, actuals):
    actual = actuals.get(e['gameID'])
    hit = e.get('pick') == actual if e['status'] == 'ok' and actual in ('RED', 'BLACK') else None
    return dict(e, actual=actual, hit=hit, status_text=STATUS_TEXT.get(e['status'], e['status']))


def report(recent, all_entries, actuals):
    """recent: 화면에 보낼 호출 (최신 먼저), all_entries: 기억하는 전체 호출, actuals: {회차: 실제 색}."""
    judged = [h for h in (_with_result(e, actuals)['hit'] for e in all_entries) if h is not None]
    counts = {}
    for e in all_entries:
        counts[e['status']] = counts.get(e['status'], 0) + 1
    return {
        'calls': [_with_result(e, actuals) for e in recent],
        'total': len(all_entries),
        'by_status': [{'status': s, 'text': STATUS_TEXT.get(s, s), 'n': n} for s, n in counts.items()],
        'wins': sum(judged), 'judged': len(judged),
        'rate': round(sum(judged) / len(judged), 4) if judged else None,
    }
