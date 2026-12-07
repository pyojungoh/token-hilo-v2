// Cursor AI 활동 기록 (서버가 기록·판정). 맨 위 = 최신.
const COLOR_TEXT = { RED: '레드', BLACK: '블랙', JOKER: '조커' };
const COLOR_CLASS = { RED: 'v-red', BLACK: 'v-black', JOKER: 'v-joker' };
const STATUS_CLASS = { ok: 'ok', asking: 'asking', parse_fail: 'bad', timeout: 'bad', late: 'bad', error: 'bad' };
const pct = (r) => (r == null ? '-' : `${(r * 100).toFixed(1)}%`);
const esc = (s) => String(s ?? '').replace(/[&<>"]/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]));

function chip(color) {
    return color ? `<span class="pd-color ${COLOR_CLASS[color]}">${COLOR_TEXT[color]}</span>` : '-';
}

function timeText(at) {
    return new Date(at * 1000).toLocaleTimeString('ko-KR', { hour12: false });
}

function rowHtml(c) {
    const mark = c.hit == null ? '-' : c.hit ? '<b class="pd-win">O</b>' : '<b class="pd-lose">X</b>';
    const note = c.status === 'error' ? c.error : c.reason;
    return `<tr>
        <td>${c.gameID}</td><td>${timeText(c.at)}</td>
        <td><span class="ll-status ${STATUS_CLASS[c.status] || ''}">${c.status_text}</span></td>
        <td>${chip(c.pick)}</td><td class="ll-reason">${esc(note) || '-'}</td>
        <td>${c.ms ? `${(c.ms / 1000).toFixed(1)}초` : '-'}</td><td>${chip(c.actual)}</td><td>${mark}</td>
    </tr>`;
}

function promptHtml(c) {
    if (!c?.prompt) return '';
    const answer = c.answer ? `<div class="caption">받은 답 원문</div><pre class="ll-pre">${esc(c.answer)}</pre>` : '';
    return `<details><summary class="muted small">${c.gameID}회차에 보낸 질문 전문 보기</summary>
        <pre class="ll-pre">${esc(c.prompt)}</pre>${answer}</details>`;
}

export function renderLlmLog(state) {
    const el = document.getElementById('llm-log');
    const p = state.prediction;
    const log = p?.llm_log;
    const s = p?.llm_status;
    if (!log || !s) {
        el.innerHTML = '<p class="muted">불러오는 중</p>';
        return;
    }
    const onOff = s.enabled ? `<b class="pd-win">켜짐</b>` : `<b class="pd-lose">꺼짐</b> (${esc(s.reason)})`;
    const counts = log.by_status.map((b) => `${b.text} ${b.n}`).join(' · ');
    el.innerHTML = `
        <p class="small">상태 ${onOff} · ${s.busy ? '<b>지금 묻는 중…</b> · ' : ''}오늘 ${s.used_today}회 호출 · 횟수 제한 없음 ·
            결과 전에 받은 답 적중률 <b>${pct(log.rate)}</b> <span class="muted">(${log.wins}/${log.judged})</span></p>
        <p class="muted small">${p.job?.name ? `이번 명령 <b>${esc(p.job.name)}</b>. ` : ''}하는 일: ${esc(s.note || '')}
            질문에는 15장 밸런스와, 지난 지휘가 맞았는지가 들어갑니다.
            모델 자체는 다시 학습되지 않고, 그 맞은 기록이 다음 질문의 기억이 됩니다.</p>
        ${counts ? `<p class="muted small">기록 ${log.total}회: ${counts}</p>` : ''}
        ${log.calls.length ? `<table class="ll-table">
            <thead><tr><th>회차</th><th>시각</th><th>상태</th><th>답</th><th>이유</th><th>걸린 시간</th><th>실제</th><th>적중</th></tr></thead>
            <tbody>${log.calls.map(rowHtml).join('')}</tbody></table>` : '<p class="muted">아직 호출 기록이 없습니다</p>'}
        ${promptHtml(log.calls[0])}`;
}
