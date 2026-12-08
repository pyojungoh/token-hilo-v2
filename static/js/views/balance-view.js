// 15장 색 밸런스 + 최근 줄/퐁당 추세 (서버 계산). 그래프 왼쪽 = 최신. 막대 색 = 많은 쪽.
const COLOR_TEXT = { RED: '빨강', BLACK: '검정', JOKER: '조커' };
const COLOR_CLASS = { RED: 'v-red', BLACK: 'v-black', JOKER: 'v-joker' };
const pct = (r) => (r == null ? '-' : `${Math.round(r * 100)}%`);

function chip(color) {
    if (!color) return '<span class="pd-color none">보류</span>';
    return `<span class="pd-color ${COLOR_CLASS[color]}">${COLOR_TEXT[color]}</span>`;
}

function meterHtml(b) {
    const total = b.red + b.black || 1;
    return `<div class="bl-meter">
        <span class="bl-red" style="width:${(b.red / total) * 100}%">빨강 ${b.red}</span>
        <span class="bl-black" style="width:${(b.black / total) * 100}%">검정 ${b.black}</span>
    </div>`;
}

function seriesHtml(b) {
    return `<div class="bl-series">${b.series.map((s) => {
        const n = s.red + s.black || 1;
        const cls = s.red === s.black ? 'even' : s.red > s.black ? 'red' : 'black';
        const share = Math.max(s.red, s.black) / n;
        return `<span class="bl-bar ${cls}" title="빨강 ${s.red} · 검정 ${s.black}"><span style="height:${share * 100}%"></span></span>`;
    }).join('')}</div>`;
}

function leavingHtml(b) {
    if (!['RED', 'BLACK'].includes(b.leaving)) {
        return `<p class="muted small">15장에서 빠질 카드가 ${COLOR_TEXT[b.leaving] || '-'}라, 다음 카드 색이 그대로 한 장 더해집니다.</p>`;
    }
    const other = b.leaving === 'RED' ? 'BLACK' : 'RED';
    return `<p class="small">15장에서 빠질 카드는 ${chip(b.leaving)} · 다음도 그 색이면 밸런스는 그대로, ${chip(other)}이면 그 색이 한 장 늘고 ${COLOR_TEXT[b.leaving]}이 한 장 줍니다.</p>`;
}

function linesHtml(b) {
    const rows = (b.lines || []).map((r) => `${COLOR_TEXT[r.color]} ${r.length}`).join(' · ') || '없음';
    const usual = b.typical == null ? '비교할 장줄이 아직 적습니다' : `가까운 기록일수록 크게 보면 보통 ${b.typical}장에서 색이 바뀌었습니다`;
    const mids = (b.middles || []).map((r) => `${r.length}장 뒤 ${COLOR_TEXT[r.color]}`).join(' · ') || '없음';
    const midUsual = b.middle_typical == null ? '' : `<br>가운데는 보통 ${b.middle_typical}장 유지되다 이탈했습니다`;
    const learned = b.memory ? `<br>${b.memory.label}. 회차가 쌓일수록 이 비율이 갱신됩니다` : '';
    return `<p class="small">최근 장줄 (왼쪽이 최근): ${rows}<br>${usual}</p>
        <p class="small">최근 가운데 이탈 (왼쪽이 최근): ${mids}${midUsual}${learned}</p>`;
}

function tableHtml(title, rows) {
    return `<div><div class="caption">${title}</div><table class="bl-table">
        <thead><tr><th>상태</th><th>횟수</th><th>적중</th></tr></thead>
        <tbody>${rows.map((r) => `<tr><th>${r.label}</th><td>${r.n}</td>
            <td class="${r.rate >= 0.55 ? 'pd-win' : r.rate != null && r.rate <= 0.45 ? 'pd-lose' : ''}">${pct(r.rate)}</td></tr>`).join('')}</tbody>
    </table></div>`;
}

function momentumHtml(m) {
    if (!m) return '<p class="muted">기록 부족</p>';
    return `<div class="bl-now">최근 ${m.window}번 중 같은 색 이어짐 <b>${m.same}번 (${pct(m.rate)})</b> →
        <b class="bl-regime ${m.regime}">${m.label}</b> → 다음 ${chip(m.pick)}</div>`;
}

function homeHtml(b, ai) {
    const pick = ai?.pick || b.pick;
    return `<div class="home-bl-head">
            <b>15장 밸런스</b>
            <span class="muted small">왼쪽 = 최신 · 막대 색 = 많은 쪽</span>
        </div>
        <div class="bl-now home-bl-now"><b>${b.phase_label}</b> · ${b.dir_label} → 다음 ${chip(pick)}</div>
        ${meterHtml(b)}
        ${seriesHtml(b)}
        ${momentumHtml(b.momentum)}`;
}

export function renderBalance(state) {
    const el = document.getElementById('balance');
    const home = document.getElementById('home-balance');
    const b = state.balance;
    if (!b) {
        if (el) el.innerHTML = '<p class="muted">데이터 모으는 중</p>';
        if (home) home.innerHTML = '';
        return;
    }
    const v = b.verify;
    const ai = state.prediction?.next?.flow_ai;
    if (home) home.innerHTML = homeHtml(b, ai);
    if (!el) return;
    const aiLine = ai ? `<p class="small"><b>AI 흐름</b> ${chip(ai.pick)} ${ai.reason || ''}
        <span class="muted">· 지난 판단을 기억하고, 회차가 늘면 그 성적을 다시 본다</span></p>` : '';
    el.innerHTML = `<div class="bl-grid">
        <div>
            <div class="bl-now"><b>${b.phase_label}</b> · ${b.dir_label} → 다음 ${chip(ai?.pick || b.pick)}</div>
            <p class="small">${b.why}</p>
            ${aiLine}
            ${meterHtml(b)}
            ${leavingHtml(b)}
            ${linesHtml(b)}
            <div class="caption">15장 개수 (왼쪽 = 지금, 막대 색 = 많은 쪽). 기울기 판단은 최근 색이 7번째 카드보다 무겁다</div>
            ${seriesHtml(b)}
            <div class="caption">최근 줄/퐁당 추세</div>
            ${momentumHtml(b.momentum)}
        </div>
        <div>
            <p class="small">검증: 위 판단이 과거 다음 색과 맞은 비율 <b>${pct(v.rule.rate)}</b>
                <span class="muted">(${v.rule.hits}/${v.rule.n}, 최근 ${b.cards}장)</span></p>
            <div class="bl-tables">${tableHtml('판단', v.by_mode)}${tableHtml('많은 쪽이 다음에도 나온 비율', v.by_lead)}</div>
        </div>
    </div>`;
}
