// 다음 회차 메인 픽(맨 위 히어로) + 메인 픽 성적 요약 (서버 계산). 최근 결과는 왼쪽 = 최신.
import { COLOR_CLASS, COLOR_TEXT, analyzerLabels, colorChip, esc, pct, streakText } from './pred-common.js';

function skipHtml(s) {
    if (!s) return '';
    const recent = `최근 ${s.recent_n}회 중 ${s.recent_skips}회 쉼`;
    if (s.skip) return `<div class="pd-skip"><b>이번 회차 쉼</b><small>${s.reasons.join(' · ')} · ${recent}</small></div>`;
    if (s.note) return `<p class="muted small">${s.note}</p>`;
    return '';
}

function gradeNote(n) {
    const c = n.confidence;
    if (!c?.signals) return '';
    const s = c.signals;
    const follow = s.follow ? '지금 색 따라감' : '지금 색 꺾음';
    if (s.method_rate == null) {
        return `${follow} · 이 방식 최근 기록 부족 (${s.method_n || 0}판)`;
    }
    const hits = Math.round(s.method_rate * s.method_n);
    return `${follow} · 이 방식 최근 ${s.method_n}판 중 ${hits}판 맞춤`;
}

function gradeChip(n) {
    if (!n?.grade) return '';
    const info = n.grade_info || {};
    const thin = info.rate == null || (info.why || '').includes('표본 부족');
    const detail = thin
        ? '표본 부족'
        : `최근 ${info.n}판 ${(info.rate * 100).toFixed(1)}%`;
    return `<span class="pd-grade g-${n.grade}">확신 ${n.grade} (${detail})</span>`;
}

function heroPick(n) {
    if (!n) return '<p class="muted">기록이 더 쌓이면 예측을 시작합니다</p>';
    return `<span class="caption">메인 픽${n.skip ? ' · 참고용' : ''}</span>
        <div class="hero-pick-row ${n.skip ? 'skipped' : ''}">${colorChip(n.pick, true)}${gradeChip(n)}</div>`;
}

function interveneHtml(n) {
    const sup = n.supervisor;
    if (n.method === 'supervise' && sup) {
        return `<div class="pd-intervene"><b>감독 · ${sup.streak}연패 전에 분석기 교체</b>
            <small>${sup.reason}</small></div>`;
    }
    if (n.method === 'research' && n.streak_response) {
        return `<div class="pd-intervene"><b>연패 대응 · ${n.streak_response.streak}연패</b>
            <small>${n.streak_response.reason}</small></div>`;
    }
    const iv = n.intervene;
    if (!iv || n.method !== 'intervene') return '';
    const why = n.streak_response?.reason || `흐름 기억 픽 ${iv.dir === 'same' ? '이어짐' : '꺾임'} — ${iv.reason}`;
    return `<div class="pd-intervene"><b>${(n.lose_streak || 0) >= 5 ? '연패 대응' : 'AI 개입'} 중 · ${iv.streak}연패</b>
        <small>${why}</small></div>`;
}

function easyMethod(n, labels) {
    const hot = n.streak_hot;
    const name = {
        streak_hot: '잘 맞는 분석기',
        balance_grow: '늘어나는 색',
        balance_opp_line: '반대색 줄',
        pong_short_surge: '짧은 퐁당 대비',
        orchestra: '지휘',
        exact: '같은 그림',
        picture_note: '내가 적은 그림',
        wave: '장단',
        flow_exit: '흐름 전환',
        wide_flow: '넓은 흐름',
        color_line: '색·정꺽 줄',
        line_hold: '줄 유지',
        flow: '흐름',
        ride: '줄타기',
        tail: '끝규칙',
        recent: '최근 패턴',
        rhythm: '오늘 패턴',
        picture: '그림',
        run: '연속줄',
        similar: '색바뀜',
        day: '하루 패턴',
        research: '연패 대응',
        supervise: '감독',
        intervene: '흐름 기억',
        switch: '자동 전환',
    }[n.method] || n.method || '-';
    if (n.method === 'streak_hot' && hot?.name) {
        const label = labels?.[hot.name] || hot.name;
        return `${name} (${label})`;
    }
    return name;
}

function easyWhy(n) {
    if (n.method === 'streak_hot' && n.streak_hot?.why) {
        // "3연패라 최근 40판 중 제일 잘 맞춘 ○○ (60%) → 빨강" 정도만 남긴다
        return n.streak_hot.why;
    }
    const map = [
        ['exact', n.exact?.why],
        ['picture_note', n.picture_note?.why],
        ['wave', n.wave?.why],
        ['pong_short_surge', n.pong_short_surge?.why],
        ['balance_opp_line', n.balance_opp_line?.why],
        ['balance_grow', n.balance_grow?.why],
        ['flow_exit', n.flow_exit?.why],
        ['wide_flow', n.wide_flow?.why],
        ['color_line', n.color_line?.why],
        ['line_hold', n.line_hold?.why],
        ['flow', n.flow_watch?.why],
        ['tail', n.tail?.reason],
        ['similar', n.similar?.why],
        ['orchestra', n.orchestra?.why],
        ['intervene', n.intervene?.reason],
        ['recency', n.recency?.why],
    ];
    for (const [m, why] of map) {
        if (n.method === m && why) return why;
    }
    if (n.method === 'balance_grow' && n.balance_grow?.why) return n.balance_grow.why;
    if (n.final?.reason) return n.final.reason;
    return '';
}

// ── 히어로 아래 설명: 문장 대신 칩·막대·점으로 한눈에 ──
const WIN_LABEL = { '15': '15', '30': '30', '50': '50' };
const DOM_KO = { RED: '빨강', BLACK: '검정', '정': '정', '꺽': '꺽', mix: '섞임', none: '-' };

function chip(text, cls = '') {
    return `<span class="hi-chip ${cls}">${text}</span>`;
}

// 두 값의 비율 막대. a 는 왼쪽(빨강/정), b 는 오른쪽(검정/꺽). dom = 위주.
function ratioBar(a, b, clsA, clsB, dom, labelA, labelB) {
    const t = (a || 0) + (b || 0);
    const pa = t ? Math.round((a / t) * 100) : 50;
    const domCls = dom === 'mix' || dom === 'none' ? 'mix' : 'dom';
    return `<div class="hi-bar ${domCls}" title="${labelA} ${(a || 0).toFixed(1)} : ${labelB} ${(b || 0).toFixed(1)}">
        <i class="${clsA}" style="width:${pa}%"></i><i class="${clsB}" style="width:${100 - pa}%"></i>
    </div>`;
}

function lineRows(cl) {
    if (!cl || !cl.scores) return '';
    const rows = [];
    const colorDom = { '15': cl.near, '30': cl.mid, '50': cl.far };
    const matchDom = { '15': cl.match_near, '30': cl.match_mid, '50': cl.match_far };
    for (const w of ['15', '30', '50']) {
        const c = cl.scores[w] || {};
        const m = (cl.match_scores || {})[w] || {};
        rows.push(`<div class="hi-line-row">
            <span class="hi-win">${WIN_LABEL[w]}장</span>
            ${ratioBar(c.RED, c.BLACK, 'r', 'k', colorDom[w], '빨강', '검정')}
            <span class="hi-dom ${colorDom[w] === 'RED' ? 'red' : colorDom[w] === 'BLACK' ? 'black' : ''}">${DOM_KO[colorDom[w]] || '-'}</span>
            ${ratioBar(m['정'], m['꺽'], 'j', 'g', matchDom[w], '정', '꺽')}
            <span class="hi-dom ${matchDom[w] === '정' ? 'jung' : matchDom[w] === '꺽' ? 'kkeok' : ''}">${DOM_KO[matchDom[w]] || '-'}</span>
        </div>`);
    }
    const pick = cl.pick ? `<span class="hi-arrow">→ ${colorChip(cl.pick)}</span>` : '';
    return `<div class="hi-section">
        <div class="hi-head"><span class="hi-ico">▥</span>색 줄 <small>빨강·검정</small> <span class="hi-sep"></span> 정/꺽 줄 <small>정·꺽</small> ${pick}</div>
        <div class="hi-line-rows">${rows.join('')}</div>
    </div>`;
}

function runDots(run, breakAt, color) {
    const n = Math.max(run || 0, 0);
    const cap = Math.max(breakAt || 0, n, 1);
    const cls = color === 'RED' ? 'r' : color === 'BLACK' ? 'k' : '';
    let dots = '';
    for (let i = 1; i <= Math.min(cap, 9); i++) {
        const on = i <= n;
        const edge = breakAt && i === breakAt ? ' edge' : '';
        dots += `<i class="hi-dot ${on ? 'on ' + cls : ''}${edge}"></i>`;
    }
    if (cap > 9) dots += '<i class="hi-dot more">…</i>';
    return dots;
}

function pongChip(n) {
    if (n.pong20 == null) return '';
    const p = Math.round(n.pong20 * 100);
    const cls = n.pong20 >= 0.6 ? 'pong high' : n.pong20 <= 0.3 ? 'pong low' : 'pong';
    return chip(`퐁당 ${p}%`, cls);
}

function flowSection(n) {
    const lh = n.line_hold || {};
    const hasCounts = lh.line_n != null || lh.pong_n != null;
    const run = lh.run || 0;
    const breakAt = n.wave?.break_at;
    const state = n.state_label ? chip(n.state_label, 'state') : '';
    const pong = pongChip(n);
    if (!hasCounts && !run && !state && !pong) return '';
    const stats = hasCounts ? `
        <div class="hi-stat"><b>${lh.line_n ?? 0}</b><small>최근 줄</small></div>
        <div class="hi-stat"><b>${lh.pong_n ?? 0}</b><small>퐁당</small></div>` : '';
    const runBox = run ? `
        <div class="hi-run">
            <div class="hi-dots">${runDots(run, breakAt, n.last_color)}</div>
            <small>지금 줄 <b>${run}</b>개째${breakAt ? ` · 보통 <b>${breakAt}</b>장에서 끊김` : ''}</small>
        </div>` : '';
    return `<div class="hi-section">
        <div class="hi-head"><span class="hi-ico">〰</span>지금 흐름 ${state}${pong}</div>
        <div class="hi-flow">${stats}${runBox}</div>
    </div>`;
}

function confGauge(n) {
    const s = n.confidence?.signals;
    if (!s) return '';
    const follow = s.follow ? chip('지금 색 따라감', 'follow') : chip('지금 색 꺾음', 'flip');
    if (s.method_rate == null) return `${follow} <small class="muted">기록 부족 (${s.method_n || 0}판)</small>`;
    const hits = Math.round(s.method_rate * s.method_n);
    const p = Math.round(s.method_rate * 100);
    const lvl = p >= 55 ? 'good' : p >= 50 ? 'mid' : 'bad';
    return `${follow}
        <span class="hi-gauge ${lvl}" title="이 방식 최근 ${s.method_n}판 중 ${hits}판 맞춤"><i style="width:${p}%"></i></span>
        <small><b>${hits}</b>/${s.method_n}</small>`;
}

function jokerBadge(jr) {
    // 조커는 매 판 같은 확률(약 1/54). 줄 길이·간격·뭉침 어느 것도 확률을 바꾸지 않아 등급을 두지 않는다.
    const far = jr?.far_rate;
    const seen = far ? `최근 800판 ${(far * 100).toFixed(1)}%` : '';
    return `<div class="hi-section hi-inline">
        <div class="hi-head"><span class="hi-ico">🃏</span>조커 ${chip('1/54 고정', 'joker low')}</div>
        <div class="hi-joker"><small>매 판 1.9% · 언제 나올지는 알 수 없음${seen ? ' · ' + seen : ''}</small></div>
    </div>`;
}

function shapeSection(n) {
    const s = n.shape_read;
    if (!s || !s.label) return '';
    const listStr = (s.recent_list || []).map((x) => (x ? '이어짐' : '꺾임')).join(' · ');
    let hist;
    if (s.same != null) {
        const totalStr = (s.total > s.n) ? ` <small class="muted">(총 ${s.total}번)</small>` : '';
        hist = `최근 <b>${s.n}</b>번${totalStr} → 이어짐 <b>${s.same}%</b> · 꺾임 <b>${s.flip}%</b>`;
    } else if (s.total >= 1) {
        hist = `과거 <b>${s.total}</b>번 나옴 <small class="muted">(통계 내긴 적음)</small>`;
    } else {
        hist = '처음 보는 모양';
    }
    const listLine = listStr
        ? `<div class="hi-note"><span class="hi-ico">📚</span>최근 나온 뒤 다음(최신순): <b>${listStr}</b></div>`
        : '';
    return `<div class="hi-section">
        <div class="hi-head"><span class="hi-ico">🧩</span>현재 모양 <small class="muted">기억 도구 · 예측 아님</small></div>
        <div class="hi-note"><b>${esc(s.label)}</b></div>
        <div class="hi-note"><span class="hi-ico">📊</span>${hist}</div>
        ${listLine}
    </div>`;
}

function heroInfo(n, labels, job) {
    if (!n) return '';
    const streak = n.lose_streak || 0;
    const top = [];
    if (n.skip) {
        const why = (n.skip_info?.reasons || []).slice(0, 1).join('') || '이번 판은 쉼';
        top.push(`<div class="hi-row hi-skip">${chip('쉼', 'skip')} <small>${why} (위 색은 참고)</small></div>`);
    }
    const method = chip(easyMethod(n, labels), 'method');
    const cmd = job?.name ? chip(`명령 · ${job.name}`, 'cmd') : '';
    const lose = streak >= 2 ? chip(`${streak}연패`, 'lose') : '';
    top.push(`<div class="hi-row">
        <span class="hi-label">방식</span>${method}${lose}
        <span class="hi-label">확신</span>${confGauge(n)}
        <span class="hi-spacer"></span>${cmd}
    </div>`);
    const why = easyWhy(n);
    const wide = n.wide_flow?.why ? `<div class="hi-note"><span class="hi-ico">◫</span>${n.wide_flow.why}</div>` : '';
    const reason = why ? `<div class="hi-note hi-why"><span class="hi-ico">💬</span>${why}</div>` : '';
    return `<div class="hi">
        ${top.join('')}
        ${flowSection(n)}
        ${shapeSection(n)}
        ${lineRows(n.color_line)}
        ${wide}
        ${jokerBadge(n.joker_risk)}
        ${reason}
    </div>`;
}

function miniJoker() {
    return '';   // 조커 확률은 고정이라 경고 표시를 하지 않는다
}

function miniPick(n) {
    if (!n?.pick) return '';
    const g = n.grade ? `<span class="pd-grade g-${n.grade} sm">${n.grade}</span>` : '';
    const iv = n.method === 'supervise' ? '<span class="mini-iv" title="연패라 분석기를 바꿨습니다">분석기교체</span>'
        : n.method === 'research' ? '<span class="mini-iv" title="연패라 다른 색을 골랐습니다">연패대응</span>'
        : n.method === 'intervene' ? '<span class="mini-iv" title="비슷한 연패 때의 기억을 씁니다">기억픽</span>'
        : n.method === 'streak_hot' ? '<span class="mini-iv" title="요즘 제일 잘 맞는 분석기를 씁니다">잘맞는기</span>' : '';
    const skip = n.skip ? '<span class="mini-skip" title="이번 판은 참여하지 않습니다">쉼</span>' : '';
    return `${colorChip(n.pick)}${skip}${g}${iv}${miniJoker(n)}`;
}

function statBox(caption, value, cls = '') {
    return `<div class="pd-stat ${cls}"><span class="caption">${caption}</span><strong>${value}</strong></div>`;
}

function statsHtml(f, live, skipped) {
    const cur = f.current.kind ? `pd-${f.current.kind}` : '';
    const skipValue = skipped?.total
        ? `${pct(skipped.rate)} <small>${skipped.wins}/${skipped.total} 쳤다면 · 최근 ${skipped.recent_n}회 ${pct(skipped.recent_rate)}</small>`
        : '-';
    return `<div class="pd-stats">
        ${statBox('참여 적중률', `${pct(f.rate)} <small>${f.wins}/${f.total}</small>`, 'key')}
        ${statBox(`최근 ${f.recent_n}회`, pct(f.recent_rate), 'key')}
        ${statBox('현재', streakText(f), `key ${cur}`)}
        ${statBox('최대 연승', `${f.max_win}연승`, 'pd-win')}
        ${statBox('최대 연패', `${f.max_lose}연패`, 'pd-lose')}
        ${statBox('실시간만', live.total ? `${pct(live.rate)} <small>${live.wins}/${live.total}</small>` : '-')}
        ${statBox('쉼 승률', skipValue, 'key')}
    </div>`;
}

function gradesHtml(m, n) {
    if (!m?.by_grade) return '';
    const now = n?.grade;
    const cards = m.by_grade.map((g) => `<div class="pd-gcard g-${g.grade} ${g.grade === now ? 'now' : ''}">
            <div class="pd-gcard-head"><span class="pd-grade g-${g.grade}">확신 ${g.grade}</span>${g.grade === now ? '<small>이번 회차</small>' : ''}</div>
            <div class="pd-gcard-rate">${pct(g.rate)} <small>${g.wins}/${g.total}</small></div>
            <div class="pd-gcard-rows">
                <span>최근 ${g.recent_n}회</span><b>${pct(g.recent_rate)}</b>
                <span>현재</span><b class="${g.current.kind ? `pd-${g.current.kind}` : ''}">${streakText(g)}</b>
                <span>최대</span><b><span class="pd-win">${g.max_win}승</span> / <span class="pd-lose">${g.max_lose}패</span></b>
            </div>
        </div>`).join('');
    return `<div class="caption">확신 등급별 적중률</div><div class="pd-grades">${cards}</div>`;
}

function calRateClass(rate) {
    if (rate == null) return '';
    if (rate < 0.5) return 'cal-low';
    if (rate >= 0.55) return 'cal-high';
    return '';
}

function calibrationHtml(cal) {
    if (!cal) return '';
    const rows = [];
    const push = (kind, name, pack) => {
        if (!pack || !pack.n) return;
        const cls = calRateClass(pack.rate);
        rows.push(`<tr class="${cls}"><td>${kind}</td><td>${name}</td><td>${pack.hits}/${pack.n}</td><td>${pct(pack.rate)}</td></tr>`);
    };
    for (const [g, pack] of Object.entries(cal.by_grade || {})) push('등급', g, pack);
    for (const [m, pack] of Object.entries(cal.by_method || {})) push('방식', m, pack);
    for (const [s, pack] of Object.entries(cal.by_source || {})) push('제안', s, pack);
    if (!rows.length) return '';
    return `<div class="caption">보정표 <small class="muted">최근 구간 적중 · 50% 미만 회색 · 55% 이상 굵게</small></div>
        <div class="cal-wrap"><table class="cal-table">
            <thead><tr><th>구분</th><th>이름</th><th>맞힌 수</th><th>비율</th></tr></thead>
            <tbody>${rows.join('')}</tbody>
        </table></div>`;
}

function recentHtml(recent) {
    return recent.map((r) => {
        const mark = r.skip ? '쉼' : r.hit == null ? '-' : r.hit ? 'O' : 'X';
        const cls = r.skip || r.hit == null ? 'skip' : r.hit ? 'win' : 'lose';
        return `<div class="pd-rec ${cls} ${r.sim ? 'sim' : ''}" title="${r.gameID}회차 · 예측 ${COLOR_TEXT[r.pick] || '-'} · 실제 ${COLOR_TEXT[r.actual]}${r.skip ? ` · 쉼 (쳤다면 ${r.hit ? '적중' : '실패'})` : ''}${r.sim ? ' · 재현' : ''}">
            <span class="pd-dot ${COLOR_CLASS[r.pick] || ''}"></span><b>${mark}</b><span class="pd-dot ${COLOR_CLASS[r.actual]}"></span>
        </div>`;
    }).join('');
}

function notesHtml(p) {
    const s = p.skipped;
    const skip = s?.total
        ? `쉰 회차 ${s.total}회 — 쳤다면 ${pct(s.rate)} (${s.wins}/${s.total}) · 전부 쳤다면 ${pct(p.all.rate)} (${p.all.wins}/${p.all.total}) · 쉰 회차 적중률이 참여 적중률보다 낮아야 쉬는 효과가 있음`
        : '아직 쉰 회차 없음';
    return `<details class="more"><summary>기준 설명</summary>
        <ul class="desc-list">
            <li>참여 적중률 = 쉰 회차 제외 · 조커는 패 · 실시간 예측 ${p.counts.live}회 + 서버가 꺼져 있던 회차 재현 ${p.counts.sim}회 (같은 방식, 그 회차 직전 기록만 사용)</li>
            <li>${skip}</li>
            <li>쉼은 1위와 2위 방식의 최근 점수 차이가 3%p 미만인 판끼리, 3%p 이상인 판끼리 이전 결과만 모아 판단한다. 그 묶음이 80판을 넘고 적중률이 47% 미만일 때만 쉬고, 다음 판에서 47% 이상이면 다시 참여한다. 연패 횟수, 확신 등급, 보류 비율로는 쉬지 않는다.</li>
            <li>확신 = 같은 방식·표차 묶음이 최근 300판에서 맞은 비율로 강/중/하 (55%↑ 강, 45%↓ 하, 표본 50판 미만이면 중) ·
                오늘 나온 특정 그림(끝난 줄 4개 이상)이 3번 이상이고 한쪽이 75% 이상이면 그 색을 씀 ·
                오늘 21211(왼쪽 = 최신)이 세 번째부터는 쏠림을 기다리지 않고 지금 색을 씀 ·
                퐁당 6줄이 방금 끝난 줄 하나로 긴 줄이 되면 그 줄 동안 지금 색을 씀 ·
                장단은 줄만 이어지는 덩어리에서는 첫 장부터 끊지 않고 지금 색을 씀 ·
                장단은 끊김 길이에 닿아도 꺾지 않고 지금 색을 씀 ·
                같은 그림이 지금 줄과 반대 색이면 꺾지 않고 지금 색을 씀 ·
                평소 끊김 길이는 최근 50판 끝난 줄(3장 이상만)로 잡고 최근 줄에 무게를 더해, 그 길이에 닿으면 꺾음 ·
                최근 끝난 칸의 줄·퐁당 개수는 화면에 보여 주고, 줄이 우세하고 지금 줄이 이미 길면 줄 유지가 지금 색을 씀 ·
                끝규칙은 15장 끝 같은색 2·3장일 때 말하고, 장단보다 뒤에 남김 ·
                끝 같은색이 긴 줄이면 몇 장에서 끊겼는지만 모아 두고 색은 아직 바꾸지 않음 · 등급별 적중률은 쉰 회차 포함</li>
            <li>나올 픽은 최근 50회를 가장 크게, 최근 100회를 그다음, 전체 기록은 작게 본다. 어제보다 오늘, 다른 시간대보다 지금 오전·오후를 더 크게 본다. 색 줄과 정/꺽 줄을 같이 보고, 정은 15회 전 색, 꺽은 그 반대 색이다.</li>
            <li>최근 결과: 위 점 = 예측, 아래 점 = 실제 · 흐린 칸 = 재현</li>
        </ul></details>`;
}

export function renderPrediction(state) {
    const p = state.prediction;
    if (!p) return;
    const labels = analyzerLabels(p);
    document.getElementById('pd-hero').innerHTML = heroPick(p.next);
    document.getElementById('pd-hero-info').innerHTML = heroInfo(p.next, labels, p.job);
    document.getElementById('mini-pick').innerHTML = miniPick(p.next);
    const streakEl = document.getElementById('mini-streak');
    const cur = p.final?.current;
    if (streakEl) {
        streakEl.textContent = cur?.kind ? streakText(p.final) : '';
        streakEl.className = `mini-streak${cur?.kind === 'win' ? ' win' : cur?.kind === 'lose' ? ' lose' : ''}`;
    }
    document.getElementById('pd-stats').innerHTML = `${statsHtml(p.final, p.live, p.skipped)}
        ${calibrationHtml(p.calibration)}
        <div class="caption">최근 결과 <small class="muted">왼쪽 = 최신</small></div>
        <div class="pd-recent">${recentHtml(p.recent)}</div>
        ${gradesHtml(p.methods, p.next)}
        ${notesHtml(p)}`;
}

// 상단바의 메인 픽 칩과 연승/연패만 그린다 (모바일 전용 페이지용, 없는 요소는 건너뜀).
export function renderMiniTop(state) {
    const p = state.prediction;
    if (!p) return;
    const pickEl = document.getElementById('mini-pick');
    if (pickEl) pickEl.innerHTML = miniPick(p.next);
    const streakEl = document.getElementById('mini-streak');
    const cur = p.final?.current;
    if (streakEl) {
        streakEl.textContent = cur?.kind ? streakText(p.final) : '';
        streakEl.className = `mini-streak${cur?.kind === 'win' ? ' win' : cur?.kind === 'lose' ? ' lose' : ''}`;
    }
}
