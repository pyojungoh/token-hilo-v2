// 색 줄 → 정/꺽 영향 (서버 계산). 최근 목록은 맨 왼쪽이 최신.
const COLOR_TEXT = { RED: '레드', BLACK: '블랙' };
const COLOR_CLASS = { RED: 'v-red', BLACK: 'v-black' };

const pct = (r) => `${Math.round(r * 100)}%`;

function patternHtml(pattern) {
    return [...pattern].map((ch) => `<span class="ri-m ${ch === '정' ? 'v-jung' : ch === '꺽' ? 'v-kkeok' : ''}">${ch}</span>`).join('');
}

function lengthText(s) {
    return `${s.length}${s.capped ? '개 이상' : '개'}`;
}

function nextHtml(title, n) {
    if (!n.samples) return `<div class="ri-next"><b>${title}</b> <span class="muted">과거 사례 없음</span></div>`;
    const parts = n.match.map((x) => `<span class="ri-m ${x.key === '정' ? 'v-jung' : 'v-kkeok'}">${x.key}</span> ${x.count}번 (${pct(x.ratio)})`);
    return `<div class="ri-next"><b>${title}</b> 과거 ${n.samples}번 → 다음 카드 ${parts.join(' · ')}
        <span class="muted">· 같은 색 이어짐 ${pct(n.continue_ratio)}</span></div>`;
}

function distHtml(list) {
    return list.map((x) => `<div class="ri-dist-row">
        <span class="ri-dist-key">${/^[정꺽?]+$/.test(x.key) ? patternHtml(x.key) : x.key}</span>
        <span class="ri-dist-bar"><span style="width:${pct(x.ratio)}"></span></span>
        <span class="ri-dist-num">${x.count}번 ${pct(x.ratio)}</span>
    </div>`).join('');
}

function sameHtml(title, s) {
    if (!s.samples) return `<div class="ri-same"><h3>${title}</h3><p class="muted">과거 사례 없음</p></div>`;
    const recent = s.recent.map((r) => `<span class="ri-recent" title="${r.start}~${r.end}회차">
        <span class="ri-dot ${COLOR_CLASS[r.color]}"></span>${patternHtml(r.pattern)}</span>`).join('');
    const repeat = s.recent.length ? `최근 ${s.recent_repeat}번 연속 ${s.recent[0].type}` : '';
    return `<div class="ri-same">
        <h3>${title} <small>과거 ${s.samples}번</small></h3>
        <div class="ri-cols">
            <div><div class="caption">정/꺽 모양</div>${distHtml(s.patterns.slice(0, 6))}</div>
            <div><div class="caption">유형</div>${distHtml(s.types)}</div>
        </div>
        <div class="caption">최근 (왼쪽 = 최신) · ${repeat}</div>
        <div class="ri-recent-list">${recent}</div>
    </div>`;
}

function cellHtml(c) {
    if (!c.samples) return '<td class="muted">-</td>';
    const pats = c.patterns.map((x) => `${patternHtml(x.key)} ${x.count}`).join(' · ');
    const types = c.types.map((x) => `${x.key} ${pct(x.ratio)}`).join(' · ');
    return `<td><div>${pats}</div><div class="muted small">${c.samples}번 · ${types}</div></td>`;
}

function tableHtml(rows, current) {
    const body = rows.map((row) => {
        const on = Math.min(current.length, rows.length) === row.length ? 'on' : '';
        return `<tr class="${on}"><th>${row.length}${row.capped ? '+' : ''}개</th>${cellHtml(row.RED)}${cellHtml(row.BLACK)}</tr>`;
    }).join('');
    return `<table class="ri-table"><thead><tr><th>색 줄 길이</th><th>레드</th><th>블랙</th></tr></thead><tbody>${body}</tbody></table>`;
}

export function renderRunImpact(state) {
    const el = document.getElementById('run-impact');
    const a = state.run_impact;
    if (!a) {
        el.innerHTML = '<p class="muted">데이터 모으는 중</p>';
        return;
    }
    const c = a.current;
    const color = COLOR_TEXT[c.color];
    el.innerHTML = `
        <div class="ri-current">
            <span class="ri-dot big ${COLOR_CLASS[c.color]}"></span>
            지금 <b>${color} ${c.length}개째</b> <span class="muted">(${c.start}~${c.end}회차)</span>
            · 정/꺽 ${patternHtml(c.pattern)} <span class="h-chip">${c.type}</span>
        </div>
        ${nextHtml(`같은 상황 (${c.length}개째 + ${c.pattern})`, a.next.prefix)}
        ${nextHtml(`길이만 같음 (${c.length}개째)`, a.next.length)}
        <div class="ri-grid">
            ${sameHtml(`${color} ${lengthText(a.same_color)}짜리 색 줄`, a.same_color)}
            ${sameHtml(`색 무관 ${lengthText(a.any_color)}짜리 색 줄`, a.any_color)}
        </div>
        <h3>길이별 정/꺽 모양 <small>완료된 색 줄 ${a.runs_total}개 기준</small></h3>
        ${tableHtml(a.by_length, c)}`;
}
