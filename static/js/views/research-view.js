// AI 연구 노트 (서버가 연구·검증·채택). 세션은 맨 위 = 최신.
const pct = (r) => (r == null ? '-' : `${(r * 100).toFixed(1)}%`);
const esc = (s) => String(s ?? '').replace(/[&<>"]/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]));
const timeText = (at) => (at ? new Date(at * 1000).toLocaleString('ko-KR', { hour12: false }) : '-');
const score = (s) => (s && s.n ? `${pct(s.rate)} <small class="muted">${s.hits}/${s.n}</small>` : '<small class="muted">아직 0회</small>');

function statusHtml(st, total) {
    if (!st.enabled) return `<p class="small">상태 <b class="pd-lose">꺼짐</b> (${esc(st.reason)})</p>`;
    const next = st.busy ? '<b>지금 연구 중… (2단계, 1~3분)</b>' : `다음 자동 연구 ${timeText(st.next_at)}`;
    const err = st.error ? ` · <span class="pd-lose">${esc(st.error)}</span>` : '';
    return `<p class="small">상태 <b class="pd-win">켜짐</b> · ${next} · ${st.every_min}분마다 · 오늘 ${st.used_today}/${st.daily_max}회 · 누적 ${total}회${err}
        <button type="button" class="rs-run" ${st.busy ? 'disabled' : ''}>지금 연구 시키기</button></p>
        <p class="muted small">검증: A·B 두 구간 각 60%+, p≤0.01(가설 수 보정), 그림자 60판 55%+ 후 투표</p>`;
}

function ruleStatus(r) {
    const st = r.status || 'shadow';
    if (st === 'active') return '<span class="pd-win">활성</span>';
    const live = r.live || {};
    const n = live.n || 0;
    const rate = live.rate == null ? '-' : pct(live.rate);
    return `<span class="muted">그림자 (${n}/60, ${rate})</span>`;
}

function activeHtml(active, retired) {
    const rows = active.map((r) => `<tr><td><b>${esc(r.name)}</b><div class="muted small">${esc(r.idea)}</div></td>
        <td class="small">${esc(r.desc)}</td><td class="small">${ruleStatus(r)}</td>
        <td>${score(r.test)}</td><td>${score(r.live)}</td><td class="small">${timeText(r.adopted_at)}</td></tr>`).join('');
    const table = active.length ? `<table class="ll-table"><thead><tr><th>채택 규칙</th><th>조건 → 예측</th><th>상태</th><th>검증 구간</th><th>채택 후 실전</th><th>채택 시각</th></tr></thead>
        <tbody>${rows}</tbody></table>` : '<p class="muted small">채택된 규칙 없음 — 검증을 통과한 가설이 아직 없습니다</p>';
    const gone = retired.length ? `<details><summary class="muted small">퇴출된 규칙 ${retired.length}개</summary>
        ${retired.map((r) => `<p class="small">${esc(r.name)}: ${esc(r.desc)} — <span class="pd-lose">퇴출 · ${esc(r.retired_why)}</span></p>`).join('')}</details>` : '';
    return table + gone;
}

function hypHtml(h) {
    if (!h.rule) return `<li class="small"><span class="ll-status bad">형식 오류</span> ${esc(h.error)}</li>`;
    const r = h.result;
    const badge = h.adopted ? '<span class="ll-status ok">채택</span>' : '<span class="ll-status bad">탈락</span>';
    return `<li class="small">${badge} <b>${esc(h.rule.name)}</b> — ${esc(h.desc)}
        <div class="muted">${esc(h.rule.idea)}</div>
        <div>학습 ${score(r.train)} · 검증A ${score(r.test_a || r.test)} · 검증B ${score(r.test_b || r.test)}
            · p ${pct(r.p)}${r.p_adj != null ? ` (보정 ${pct(r.p_adj)})` : ''} → ${esc(r.verdict)}</div></li>`;
}

function probesHtml(s) {
    if (!s.probes?.length) return '';
    const rows = s.probes.map((p) => (p.error
        ? `<tr><td>${esc(p.name)}</td><td colspan="4" class="pd-lose small">형식 오류: ${esc(p.error)}</td></tr>`
        : `<tr><td>${esc(p.name)}</td><td class="small">${esc(p.desc)}</td><td>${score(p.all)}</td><td>${score(p.early)}</td><td>${score(p.late)}</td></tr>`)).join('');
    return `<details><summary class="small">1단계: AI 가 세어 달라고 한 조건 ${s.probes.length}개 <span class="muted">— ${esc(s.thinking)}</span></summary>
        <table class="ll-table"><thead><tr><th>이름</th><th>조건 → 예측</th><th>학습 전체</th><th>앞쪽 절반</th><th>뒤쪽 절반</th></tr></thead>
        <tbody>${rows}</tbody></table></details>`;
}

function sessionHtml(s, i) {
    const head = `<b>${timeText(s.at)}</b> <small class="muted">학습 ${s.train_n ?? '-'}회 / 검증 ${s.test_n ?? '-'}회 · ${s.took}초</small>`;
    if (s.status !== 'ok') return `<div class="rs-session">${head}<p class="pd-lose small">${esc(s.error)}</p></div>`;
    const step1 = s.probe_prompt ? `<div class="caption">1단계 질문</div><pre class="ll-pre">${esc(s.probe_prompt)}</pre>
        <div class="caption">1단계 답</div><pre class="ll-pre">${esc(s.probe_answer)}</pre>` : '';
    const raw = i === 0 && s.prompt ? `<details><summary class="muted small">보낸 질문·받은 답 원문</summary>${step1}
        <div class="caption">${step1 ? '2단계 질문' : '질문'}</div><pre class="ll-pre">${esc(s.prompt)}</pre>
        <div class="caption">${step1 ? '2단계 답' : '답'}</div><pre class="ll-pre">${esc(s.answer)}</pre></details>` : '';
    return `<div class="rs-session">${head}
        ${probesHtml(s)}
        <p class="small"><span class="caption">AI 관찰</span> ${esc(s.observation)}</p>
        <ul class="rs-hyps">${(s.hypotheses || []).map(hypHtml).join('')}</ul>
        ${s.next_idea ? `<p class="muted small">다음 연구 방향: ${esc(s.next_idea)}</p>` : ''}${raw}</div>`;
}

function ago(at) {
    const min = Math.max(0, Math.round((Date.now() / 1000 - at) / 60));
    if (min < 1) return '방금';
    if (min < 60) return `${min}분 전`;
    return `${Math.floor(min / 60)}시간 ${min % 60}분 전`;
}

function renderHeroResearch(r) {
    const el = document.getElementById('pd-research');
    const L = r.latest;
    if (!L) {
        el.innerHTML = r.status.busy ? '<div class="hr-head"><b>AI 연구</b><span class="muted">첫 연구 중…</span></div>' : '';
        return;
    }
    const busy = r.status.busy ? ' · <span class="hr-busy">지금 새 연구 중…</span>' : '';
    const rules = L.rules.map((x) => `<li class="${x.adopted ? 'ok' : ''}">
        <span class="hr-rule"><span class="muted">만약</span> ${esc(x.when)}${x.predict ? ` <span class="muted">→ 예상:</span> <b>${esc(x.predict)}</b>` : ''}</span>
        <span class="hr-res">${x.adopted ? '✔' : '✘'} ${esc(x.result)}</span></li>`).join('');
    const using = L.active.length
        ? `지금 예측에 쓰는 AI 규칙 ${L.active.length}개`
        : '지금 예측에 쓰는 AI 규칙은 아직 없음 (검증을 통과한 규칙이 없어서)';
    el.innerHTML = `<div class="hr-head"><b>마지막 AI 연구</b><span class="muted">${ago(L.at)}${busy}</span></div>
        ${L.plain ? `<p class="hr-plain">${esc(L.plain)}</p>` : ''}
        <p class="hr-sum">AI 가 규칙 ${L.tried}개를 내서 과거 기록으로 시험 → <b class="${L.adopted ? 'pd-win' : ''}">${L.adopted}개 통과</b></p>
        <ul class="hr-rules">${rules}</ul>
        <p class="muted tiny">${using} · 규칙은 AI 가 못 본 최근 기록에서도 맞아야 통과</p>`;
}

function renderTopButton(st) {
    const btn = document.getElementById('research-top');
    btn.hidden = !st.enabled;
    btn.disabled = st.busy;
    btn.textContent = st.busy ? 'AI 연구 중…' : 'AI 연구';
    btn.classList.toggle('busy', st.busy);
    btn.title = st.busy ? '연구 중 (1~3분)' : `AI 에게 지금 패턴 연구 시키기 · 오늘 ${st.used_today}/${st.daily_max}회`;
}

export function renderResearch(state) {
    const el = document.getElementById('research');
    const r = state.prediction?.research;
    if (!r) {
        el.innerHTML = '<p class="muted">불러오는 중</p>';
        return;
    }
    renderTopButton(r.status);
    renderHeroResearch(r);
    el.innerHTML = `${statusHtml(r.status, r.total_sessions)}
        <p class="muted small">1단계: AI 가 오래된 기록(학습 구간)을 보고 세어 볼 조건을 요청하면 서버가 학습 구간에서만 세어 돌려줍니다.
            2단계: AI 가 그 결과로 최종 규칙을 내면, 서버가 AI 가 못 본 최근 기록(검증 구간)으로 채점합니다.
            검증 A·B 두 구간에서 각각 맞아야 채택되고, 채택 뒤 60판 그림자(55%+)를 통과한 뒤에만 투표합니다. 승격 후 실전이 50% 아래로 떨어지면 뺍니다.
            줄·퐁당·모양 반복을 한 종류로 몰지 않습니다.</p>
        <div class="caption">채택된 규칙</div>${activeHtml(r.active, r.retired)}
        <div class="caption">연구 기록</div>
        ${r.sessions.length ? r.sessions.map(sessionHtml).join('') : '<p class="muted small">아직 연구 기록이 없습니다</p>'}`;
}

async function run(e) {
    if (!e.target.classList.contains('rs-run')) return;
    e.target.disabled = true;
    e.target.textContent = '요청 중…';
    try {
        await fetch('/api/research/run', { method: 'POST' });
    } catch (err) {
        e.target.textContent = '요청 실패';
    }
}

export function setupResearch() {
    document.getElementById('research').addEventListener('click', run);
    document.getElementById('research-top').addEventListener('click', run);
}
