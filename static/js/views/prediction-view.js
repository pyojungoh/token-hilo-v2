// 다음 회차 메인 픽(맨 위 히어로) + 메인 픽 성적 요약 (서버 계산). 최근 결과는 왼쪽 = 최신.
import { COLOR_CLASS, COLOR_TEXT, analyzerLabels, colorChip, pct, streakText } from './pred-common.js';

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
    const top = c.top == null ? '' : `<b>상위 ${Math.max(1, Math.round(c.top * 100))}%</b> · `;
    return `${top}종합 점수 이 색 쪽 ${pct(s.conf)} · 같은 색 방식 ${s.cands}/6 · 유리한 분석기 ${s.used}개`;
}

function heroPick(n) {
    if (!n) return '<p class="muted">기록이 더 쌓이면 예측을 시작합니다</p>';
    const grade = n.grade ? `<span class="pd-grade g-${n.grade}">확신 ${n.grade}</span>` : '';
    return `<span class="caption">메인 픽${n.skip ? ' · 참고용' : ''}</span>
        <div class="hero-pick-row ${n.skip ? 'skipped' : ''}">${colorChip(n.pick, true)}${grade}</div>`;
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

function heroInfo(n, labels, job) {
    if (!n) return '';
    const ml = n.method_labels || {};
    const f = n.final;
    const best = f?.method === 'best_single' && n.best_single ? ` (${labels[n.best_single] || n.best_single})` : '';
    const recentLine = n.recency?.why ? `최근 가중 <b>${n.recency.why}</b>` : '';
    const method = n.method === 'orchestra'
        ? `방식 <b>지휘</b> · ${n.orchestra?.why || ''}`
        : n.method === 'exact'
        ? `방식 <b>같은 그림${n.grade === '초강' ? ' · 초강' : ''}</b> · ${n.exact?.why || ''}`
        : n.method === 'picture_note'
        ? `방식 <b>내가 적은 그림</b> · ${n.picture_note?.why || ''}`
        : n.method === 'streak_hot'
        ? `방식 <b>연패 핫분석기</b> · ${n.streak_hot?.why || ''}`
        : n.method === 'day'
        ? `방식 <b>하루 패턴 · 초강</b>`
        : n.method === 'recent'
        ? `방식 <b>최근 패턴</b>`
        : n.method === 'picture'
        ? `방식 <b>그림</b>`
        : n.method === 'run'
        ? `방식 <b>연속줄</b>`
        : n.method === 'rhythm'
        ? `방식 <b>오늘 패턴</b>`
        : n.method === 'similar'
        ? `방식 <b>색바뀜</b> · ${n.similar?.why || ''}`
        : n.method === 'flow'
        ? `방식 <b>흐름</b> · ${n.flow_watch?.why || ''}`
        : n.method === 'flow_exit'
        ? `방식 <b>흐름 전환</b> · ${n.flow_exit?.why || ''}`
        : n.method === 'wave'
        ? `방식 <b>장단</b> · ${n.wave?.why || ''}`
        : n.method === 'ride'
        ? `방식 <b>줄타기</b>`
        : n.method === 'tail'
        ? `방식 <b>끝규칙</b> · ${n.tail?.reason || ''}`
        : n.method === 'research'
        ? `방식 <b>연패 대응</b>`
        : n.method === 'switch'
        ? `방식 <b>${ml[f?.method] || '-'}${best}</b> · ${f?.reason || ''}`
        : n.method === 'supervise'
        ? `방식 <b>감독</b> · 자동 전환이었다면 ${ml[f?.method] || '-'}${best} ${COLOR_TEXT[f?.pick] || ''}`
        : n.method === 'intervene'
        ? `방식 <b>AI 개입 (흐름 기억)</b> · 자동 전환이었다면 ${ml[f?.method] || '-'}${best} ${COLOR_TEXT[f?.pick] || ''}`
        : (f ? `방식 <b>${ml[f.method] || '-'}${best}</b> · ${f.reason}` : '');
    const pic = (n.votes || []).find((v) => v.name === 'picture_color' && v.color);
    const picLine = pic ? `<b>그림 반복</b> ${pic.why} → ${COLOR_TEXT[pic.color]}` : '';
    const order = job?.name ? `이번 명령 <b>${job.name}</b>${job.why ? ` · ${job.why}` : ''}` : '';
    const streak = n.lose_streak || 0;
    const aiLine = streak >= 3
        ? (n.supervisor_asked
            ? `<b>${streak}연패 · AI 개입</b> 이번 연패에서 자리를 다시 앉히는 중입니다`
            : `<b>${streak}연패 · AI 개입 전</b> 이번 판에 자리를 다시 묻습니다`)
        : '';
    const sensed = n.regime?.name && n.regime.name !== '보통'
        ? `<b>실시간 감지</b> ${n.regime.why}`
        : '';
    const rhythm = n.rhythm?.why ? `<b>오늘 패턴</b> ${n.rhythm.why}` : '';
    const sit = n.situation;
    const sitLine = sit?.pick
        ? `<b>상황 픽</b> ${COLOR_TEXT[sit.pick] || '-'} · ${sit.why} · ${sit.same ? '이번 판은 메인 픽과 같은 색' : '이번 판은 이 색으로 바꿈'}`
        : '';
    const flow = n.flow_watch?.why ? `<b>15장 흐름</b> ${n.flow_watch.why}` : '';
    const wave = n.wave?.why ? `<b>줄 패턴</b> ${n.wave.why}` : '';
    const tailLong = n.tail?.long?.why && n.method !== 'tail'
        ? `<b>끝 긴줄 기록</b> ${n.tail.long.why}`
        : '';
    const lines = [gradeNote(n), method, wave, flow, tailLong, sitLine, order, aiLine, rhythm, sensed, recentLine, picLine, n.state_label ? `지금 상황: ${n.state_label}` : '']
        .filter(Boolean).map((t) => `<li>${t}</li>`).join('');
    return `${interveneHtml(n)}${skipHtml(n.skip_info)}<ul class="hero-notes">${lines}</ul>`;
}

function miniPick(n) {
    if (!n?.pick) return '';
    const g = n.grade ? `<span class="pd-grade g-${n.grade} sm">${n.grade}</span>` : '';
    const iv = n.method === 'supervise' ? '<span class="mini-iv">감독</span>'
        : n.method === 'research' ? '<span class="mini-iv">연패대응</span>'
        : n.method === 'intervene' ? '<span class="mini-iv">AI개입</span>' : '';
    return n.skip ? '<span class="mini-skip">쉼</span>' : `${colorChip(n.pick)}${g}${iv}`;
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
            <li>참여 적중률 = 쉰 회차 제외 · 실시간 예측 ${p.counts.live}회 + 서버가 꺼져 있던 회차 재현 ${p.counts.sim}회 (같은 방식, 그 회차 직전 기록만 사용) · 조커 회차 제외</li>
            <li>${skip}</li>
            <li>쉼은 1위와 2위 방식의 최근 점수 차이가 3%p 미만인 판끼리, 3%p 이상인 판끼리 이전 결과만 모아 판단한다. 그 묶음이 80판을 넘고 적중률이 47% 미만일 때만 쉬고, 다음 판에서 47% 이상이면 다시 참여한다. 연패 횟수, 확신 등급, 보류 비율로는 쉬지 않는다.</li>
            <li>확신 점수 = 세 신호(종합 점수 중 메인 픽 쪽 몫 · 메인 픽과 같은 색을 낸 방식 수 · 유리한 분석기 수)를 직전 300회 안에서 각각 순위로 바꿔 평균 ·
                직전 기록 중 상위 10% 이내면 강, 35% 이내면 중, 나머지 약 (과거 30회 미만이면 약) ·
                오늘 하루 같은 끝이 길게 반복되고 최근 50회도 그 색이면 초강 ·
                오늘 나온 특정 그림(끝난 줄 4개 이상)이 3번 이상이고 한쪽이 75% 이상이면 그 색을 초강으로 씀 ·
                오늘 21211(왼쪽 = 최신)이 세 번째부터는 쏠림을 기다리지 않고 지금 색을 씀 (초강 아님) ·
                퐁당 6줄이 방금 끝난 줄 하나로 긴 줄이 되면 그 줄 동안 지금 색을 씀 ·
                장단은 줄만 이어지는 덩어리에서는 첫 장부터 끊지 않고 지금 색을 씀 ·
                평소 끊김 길이는 그날 끝난 줄로 다시 잡음 ·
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
        <div class="caption">최근 결과 <small class="muted">왼쪽 = 최신</small></div>
        <div class="pd-recent">${recentHtml(p.recent)}</div>
        ${gradesHtml(p.methods, p.next)}
        ${notesHtml(p)}`;
}
