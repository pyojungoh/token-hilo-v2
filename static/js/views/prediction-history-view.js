// 예측 히스토리 표 (서버 계산). 맨 위 = 최신. 최근 행은 실시간 갱신, 이전 기록은 '더 보기'로 서버에서 불러온다.
const COLOR_TEXT = { RED: '레드', BLACK: '블랙', JOKER: '조커' };
const COLOR_CLASS = { RED: 'v-red', BLACK: 'v-black', JOKER: 'v-joker' };
const METHOD_SHORT = {
    adaptive: '종합', adaptive_rev: '종합↔', majority: '다수결', majority_rev: '다수결↔',
    best_single: '최고분석기', follow: '줄따라', flip: '퐁당따라', ml: 'AI', llm: 'Cursor AI',
    orchestra: '지휘', day: '하루패턴', recent: '최근패턴', tail: '끝규칙', ride: '줄타기',
    supervise: '감독', intervene: 'AI개입', research: '연패대응', similar: '색바뀜', flow: '흐름', wave: '장단',
    exact: '같은그림', picture_note: '내그림', streak_hot: '잘맞는분석기', balance_grow: '늘어나는색',
    balance_opp_line: '반대색줄', pong_short_surge: '짧은퐁당대비', flow_exit: '흐름전환',
    wide_flow: '넓은흐름', color_line: '색·정꺽줄',
    line_hold: '줄유지',
    picture: '그림', run: '연속줄', rhythm: '오늘패턴', switch: '전환',
};

let older = [];          // '더 보기'로 불러온 이전 행
let olderHasMore = null;
let liveOnly = false;
let lastState = null;
let shownRows = [];

function colorChip(color) {
    if (!color) return '<span class="ph-c none">-</span>';
    return `<span class="ph-c ${COLOR_CLASS[color]}">${COLOR_TEXT[color]}</span>`;
}

function marked(color, actual) {
    if (!color) return colorChip(color);
    if (actual !== 'RED' && actual !== 'BLACK' && actual !== 'JOKER') return colorChip(color);
    const ok = color === actual;
    return `${colorChip(color)}<b class="ph-ox ${ok ? 'win' : 'lose'}">(${ok ? 'O' : 'X'})</b>`;
}

function balanceColorCell(v) {
    if (!v || !v.color) return '<td class="muted" title="15장 색 밸런스 분석기 — 보류">보류</td>';
    const mk = v.hit == null ? '' : `<b class="ph-ox ${v.hit ? 'win' : 'lose'}">(${v.hit ? 'O' : 'X'})</b>`;
    return `<td title="15장 색 밸런스 분석기 픽">${colorChip(v.color)}${mk}</td>`;
}

function resultCell(r) {
    if (r.skip) {
        const would = r.hit == null ? '' : ` <small>(${r.hit ? 'O' : 'X'})</small>`;
        return `<td class="ph-skip" title="${(r.skip_reasons || []).join(' · ')}">쉼${r.actual ? would : ''}</td>`;
    }
    if (!r.actual) return '<td class="ph-wait">대기</td>';
    if (r.hit == null) return '<td class="muted">-</td>';
    return `<td class="ph-res ${r.hit ? 'win' : 'lose'}">${r.hit ? 'O' : 'X'}</td>`;
}

function streakCell(r) {
    if (!r.streak) return '<td class="muted ph-sec">-</td>';
    const win = r.streak.kind === 'win';
    return `<td class="ph-sec ${win ? 'pd-win' : 'pd-lose'}">${r.streak.length}${win ? '연승' : '연패'}</td>`;
}

function pongCell(r) {
    // 긴 퐁당 감시 (시험용). 번갈아 PONG_WATCH_MIN 이상이면 꺾기 색을 적고 O/X. 아직이면 번갈이 횟수만.
    if (r.pong_pick) {
        const ok = r.pong_hit;
        const mk = r.pong_hit == null ? '' : `<b class="ph-ox ${ok ? 'win' : 'lose'}">(${ok ? 'O' : 'X'})</b>`;
        return `<td class="ph-pong" title="퐁당 ${r.pong_alt}번째 → 꺾기">${colorChip(r.pong_pick)}${mk}</td>`;
    }
    if (r.pong_alt >= 3) return `<td class="ph-pong muted" title="번갈아 ${r.pong_alt}번째">${r.pong_alt}</td>`;
    return '<td class="ph-pong muted">·</td>';
}

function flowCell(r) {
    // 지문 대비 감시 (시험용). 같은 상황이 최근 여러 번 나와 한쪽으로 쏠렸으면 그 색 + O/X.
    if (r.flow_pick) {
        const ok = r.flow_hit;
        const mk = r.flow_hit == null ? '' : `<b class="ph-ox ${ok ? 'win' : 'lose'}">(${ok ? 'O' : 'X'})</b>`;
        return `<td class="ph-pong" title="같은 지문 과거 ${r.flow_n}번 쏠림 → 대비">${colorChip(r.flow_pick)}${mk}</td>`;
    }
    return '<td class="ph-pong muted">·</td>';
}

function voteCell(v) {
    if (!v) return '<td class="ph-opt muted">·</td>';
    if (!v.color) return `<td class="ph-opt ph-v muted${v.late ? ' late' : ''}">보류</td>`;
    const mark = v.hit == null ? '' : v.hit ? 'win' : 'lose';
    return `<td class="ph-opt ph-v ${mark}${v.late ? ' late' : ''}" title="${v.late ? '분석기 추가 후 채운 투표 (당시 최종 픽 불참)' : ''}">
        <span class="ph-dot ${COLOR_CLASS[v.color]}"></span>${v.hit == null ? '' : v.hit ? 'O' : 'X'}</td>`;
}

function rowHtml(r, names) {
    const byName = Object.fromEntries(r.votes.map((v) => [v.name, v]));
    const tally = r.tally ? `${r.tally.RED}:${r.tally.BLACK}` : '-';
    return `<tr class="${r.sim ? 'sim' : ''} ${r.actual ? '' : 'pending'}">
        <td><span class="gid-full">${r.gameID}</span><span class="gid-short">${String(r.gameID).slice(-3)}</span>${r.sim ? ' <small class="muted">재현</small>' : ''}</td>
        <td>${colorChip(r.pick)}${r.method === 'majority' ? ' <small class="muted">다수결</small>' : ''}</td>
        <td>${colorChip(r.actual)}</td>${resultCell(r)}
        ${balanceColorCell(byName['balance_color'])}
        <td class="small ph-sec${['intervene','supervise','ride','tail','recent','day','orchestra','research','similar','flow','wave','exact','flow_exit','wide_flow','color_line','line_hold','streak_hot','picture_note','balance_grow','balance_opp_line','pong_short_surge'].includes(r.method) ? ' ph-iv' : ''}" title="${r.final_reason || ''}">${METHOD_SHORT[r.method] || METHOD_SHORT[r.final_method] || '-'}</td>
        <td class="ph-sec">${r.grade || r.adaptive_grade || '-'}</td>
        <td>${marked(r.adaptive, r.actual)}</td>
        <td title="${r.situation_why || ''}">${marked(r.situation, r.actual)}</td>
        <td>${marked(r.majority, r.actual)}</td>
        <td class="ph-opt muted">${tally}${r.tiebreak ? '*' : ''}</td>${streakCell(r)}
        ${names.map((n) => voteCell(byName[n])).join('')}
        ${pongCell(r)}
        ${flowCell(r)}
    </tr>`;
}

function render() {
    const el = document.getElementById('prediction-history');
    const p = lastState?.prediction;
    if (!p) {
        el.innerHTML = '<p class="muted">예측 불러오는 중</p>';
        return;
    }
    const analyzers = p.analyzers.filter((a) => a.name !== 'balance_color');
    const names = analyzers.map((a) => a.name);
    const recent = p.history.rows.filter((r) => !liveOnly || !r.sim);
    const seen = new Set(recent.map((r) => r.gameID));
    const rows = recent.concat(older.filter((r) => !seen.has(r.gameID)));
    const hasMore = olderHasMore ?? p.history.has_more;
    shownRows = rows;
    el.querySelector('tbody').innerHTML = rows.map((r) => rowHtml(r, names)).join('')
        || `<tr><td colspan="${14 + names.length}" class="muted">기록 없음</td></tr>`;
    el.querySelector('thead').innerHTML = `<tr><th>회차</th><th>예측</th><th>실제</th><th>결과</th><th title="15장 색 밸런스 분석기 픽 — O/X로 적중 표시">15색</th><th class="ph-sec" title="그 회차 자동 전환이 고른 방식 (마우스를 올리면 이유)">방식</th><th class="ph-sec">확신</th><th>종합</th><th title="퐁당에서 두 분석기가 같은 색일 때, 줄 3개 이상은 흐름 로테이션(색), 줄 2개째는 정/꺽 줄 이어짐. 나머지는 메인 픽">상황</th><th>다수결</th><th class="ph-opt">표 R:B</th><th class="ph-sec">연승/연패</th>
        ${analyzers.map((a) => `<th class="ph-opt ph-an" title="${a.label}">${a.label}</th>`).join('')}<th title="긴 퐁당 감시 (시험용). 번갈아 여러 번이면 꺾기를 적어 O/X 로 본다. 메인 픽에는 안 씀">퐁당</th><th title="지문 대비 감시 (시험용). 같은 상황이 최근 여러 번 나와 한쪽으로 쏠렸으면 그 색. 메인 픽에는 안 씀">지문</th></tr>`;
    el.querySelector('.ph-more').hidden = !hasMore;
    el.querySelector('.ph-count').textContent = `${rows.length}행 표시`;
}

async function loadMore() {
    const last = shownRows.length ? shownRows[shownRows.length - 1].gameID : null;
    const q = new URLSearchParams({ limit: '100', ...(last ? { before: String(last) } : {}), ...(liveOnly ? { live: '1' } : {}) });
    const res = await fetch(`/api/prediction-history?${q}`);
    const data = await res.json();
    older = older.concat(data.rows);
    olderHasMore = data.has_more;
    render();
}

export function setupPredictionHistory() {
    const el = document.getElementById('prediction-history');
    el.innerHTML = `<div class="ph-tools">
            <label><input type="checkbox" class="ph-live"> 실시간 예측만</label>
            <label><input type="checkbox" class="ph-full"> 분석기 칸까지 보기</label>
            <span class="ph-count muted small"></span>
        </div>
        <div class="ph-wrap"><table class="ph-table"><thead></thead><tbody></tbody></table></div>
        <p class="desc ph-legend">표 R:B = 당시 투표 수 (* 동점 처리) · 분석기 칸: 점 = 그 분석기 예측 색, O/X = 적중 · 흐린 칸 = 나중에 채운 투표</p>
        <button class="btn ph-more" type="button" hidden>이전 기록 더 보기</button>`;
    el.querySelector('.ph-more').addEventListener('click', loadMore);
    el.querySelector('.ph-full').addEventListener('change', (e) => {
        el.querySelector('.ph-wrap').classList.toggle('full', e.target.checked);
        el.querySelector('.ph-legend').classList.toggle('show', e.target.checked);
    });
    el.querySelector('.ph-live').addEventListener('change', (e) => {
        liveOnly = e.target.checked;
        older = [];
        olderHasMore = null;
        render();
    });
}

export function renderPredictionHistory(state) {
    lastState = state;
    render();
}
