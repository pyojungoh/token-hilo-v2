// 최근 N판 패턴 (서버 계산·검증). 기호 줄은 왼쪽 = 최신.
const SYM_CLASS = { R: 'v-red', B: 'v-black', '정': 'v-jung', '꺽': 'v-kkeok' };
const pct = (r) => (r == null ? '-' : `${Math.round(r * 100)}%`);

function sym(s) {
    return `<span class="pt-s ${SYM_CLASS[s] || ''}">${s}</span>`;
}

function seqHtml(list) {
    return list.map(sym).join('');
}

function periodText(b) {
    if (!b) return '';
    if (b.diff >= 0) return `${b.p}칸 전과 같음 ${pct(b.agree)} (우연 ${pct(b.chance)})`;
    return `${b.p}칸 전과 다름 ${pct(1 - b.agree)} (우연 ${pct(1 - b.chance)})`;
}

function nowHtml(now) {
    if (!now) return '<div class="pt-now muted">지금 상황과 같은 과거 문맥 표본 부족</div>';
    const counts = Object.entries(now.counts).map(([k, n]) => `${sym(k)}${n}`).join(' ');
    return `<div class="pt-now">지금 끝 ${seqHtml(now.context)} → 다음 ${sym(now.pick)}
        <b>${pct(now.conf)}</b> <span class="muted">(과거 ${now.support}번: ${counts})</span></div>`;
}

function rulesHtml(rules) {
    if (!rules.length) return '<div class="muted small">쏠린 규칙 없음</div>';
    return rules.map((r) => `<div class="pt-rule">${seqHtml(r.context)} → ${sym(r.next)}
        <span class="muted">${pct(r.conf)} · ${r.support}번</span></div>`).join('');
}

function itemHtml(it) {
    const bt = it.backtest;
    const freq = it.freq.map((f) => `${sym(f.key)} ${pct(f.ratio)}`).join(' ');
    const btText = bt.tested
        ? `검증 ${bt.hits}/${bt.tested} 적중 <b>${pct(bt.rate)}</b> · 많이 나온 쪽 찍기 ${pct(bt.baseline_rate)}`
        : '검증할 표본 부족';
    return `<div class="pt-item v-${it.verdict.kind}">
        <div class="pt-head"><b>${it.label}</b> <span class="pt-verdict">${it.verdict.label}</span>
            <span class="muted small">최근 ${it.n}개</span></div>
        <div class="pt-seq">${seqHtml([...it.recent].reverse())}</div>
        ${nowHtml(it.now)}
        <div class="pt-bt">${btText}</div>
        <div class="pt-meta muted small">비율 ${freq}${it.period_best ? ` · 주기: ${periodText(it.period_best)}` : ''}</div>
        <details><summary>쏠린 규칙 ${it.rules.length}개</summary>${rulesHtml(it.rules)}</details>
    </div>`;
}

export function renderPatterns(state) {
    const el = document.getElementById('patterns');
    const p = state.patterns;
    if (!p) {
        el.innerHTML = '<p class="muted">데이터 모으는 중</p>';
        return;
    }
    const strong = p.items.filter((it) => it.verdict.kind === 'strong').map((it) => it.label);
    const head = strong.length
        ? `<div class="pt-summary strong">지금 일정한 패턴이 보이는 흐름: <b>${strong.join(', ')}</b></div>`
        : '<div class="pt-summary">지금은 검증을 통과한 일정한 패턴 없음</div>';
    el.innerHTML = head + `<div class="pt-grid">${p.items.map(itemHtml).join('')}</div>`;
}
