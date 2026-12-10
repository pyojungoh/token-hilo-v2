// 연패 복기 · AI 개입 (서버 계산). 연패 구간마다 틀린 회차 모양·유형, AI 원인 분석, 검증 규칙. 맨 위 = 최신.
import { colorChip, esc, pct } from './pred-common.js';

const DIR = { same: '이어짐', flip: '꺾임' };
const PICK = { same: '유지', flip: '꺾음' };
const METHOD = {
    intervene: 'AI개입', research: '연패대응', ride: '줄타기', tail: '끝규칙', recent: '최근패턴', day: '하루패턴', orchestra: '지휘',
    adaptive: '종합', adaptive_rev: '종합 반대', best_single: '최고분석기', follow: '줄따라',
    flip: '퐁당따라', ml: 'AI모델', majority: '다수결', llm: 'Cursor AI',
};

function rate(s) {
    return s?.total ? `${pct(s.rate)} <small>${s.wins}/${s.total}</small>` : '-';
}

function winrateHtml(wr) {
    if (!wr || !wr.windows) return '';
    const w = wr.windows;
    const cell = (n) => (w[n] && w[n].rate != null)
        ? `<div class="pd-stat"><span class="caption">최근 ${n}판</span><strong>${pct(w[n].rate)}</strong>`
            + ` <small class="muted">${Math.round(w[n].lo * 100)}~${Math.round(w[n].hi * 100)}</small></div>`
        : '';
    const badge = wr.verdict === 'bad' ? '<b class="pd-lose">진짜 저하</b>'
        : wr.verdict === 'warming' ? '<span class="muted">데이터 모으는 중</span>'
        : '<b class="pd-win">정상</b>';
    const logs = (wr.log || []).slice(0, 6).map((e) => {
        const t = new Date((e.at || 0) * 1000);
        const hh = `${String(t.getHours()).padStart(2, '0')}:${String(t.getMinutes()).padStart(2, '0')}`;
        const act = e.action ? `<br><small class="muted">↳ ${esc(e.action)}</small>` : '';
        return `<li><small class="muted">${hh}</small> ${esc(e.msg || '')}${act}</li>`;
    }).join('');
    return `<div class="rv-ai wr-health">
        <div class="rv-head"><b>승률 건강검진</b> ${badge}</div>
        <div class="pd-stats">${cell(50)}${cell(100)}${cell(300)}</div>
        <p class="desc">50판은 ±14%p라 그 자체로는 판단하지 않음. 큰 창(300판) 상한선이 48.5% 밑일 때만 '진짜 저하'로 보고 원인(어느 방식·구간이 까먹나)을 일지에 남긴다.</p>
        ${logs ? `<div class="caption">작업 일지 <small class="muted">(상태 바뀔 때만)</small></div><ul class="rs-hyps">${logs}</ul>` : ''}
    </div>`;
}

function statsHtml(iv, review, next) {
    const responding = next?.method === 'research' || next?.method === 'intervene';
    const now = responding
        ? `<span class="rv-on">지금 대응 중 (${next.lose_streak || next.intervene?.streak || ''}연패)</span>`
        : '<span class="muted">지금은 대응 안 함</span>';
    const st = review?.status;
    const ai = !st ? '' : st.enabled
        ? `AI 원인 분석 ${st.busy ? `<b>분석 중 (${st.busy}~ 구간)</b>` : '대기'} · 오늘 ${st.used_today}/${st.daily_max}회`
        : `AI 원인 분석 꺼짐 (${st.reason})`;
    return `<div class="rv-head">${now}<span class="muted small">${ai}</span></div>
        <div class="pd-stats rv-stats">
            <div class="pd-stat key"><span class="caption">연패 중 흐름 기억 픽</span><strong>${rate(iv?.memory)}</strong></div>
            <div class="pd-stat"><span class="caption">같은 회차 자동 전환 픽</span><strong>${rate(iv?.switch)}</strong></div>
            <div class="pd-stat"><span class="caption">실제 개입한 회차</span><strong>${rate(iv?.live)}</strong></div>
        </div>
        <p class="desc">메인 픽이 4연패 이상인 회차에서 두 픽을 비교 (각 회차 직전 기록만으로 계산) · 흐름 기억 픽 = 같은 모양(상황 + 최근 정꺽 2개) 다음에
            실제로 이어졌는지/꺾였는지 많은 쪽, 연패 구간에서 저장한 모양은 2배로 반영, 표본이 15회 미만이면 흐름대로(줄이면 유지, 아니면 꺾임)</p>`;
}

function roundsHtml(rounds) {
    const rows = rounds.map((x) => `<tr>
        <td>${x.gameID}</td><td>${x.label}</td>
        <td class="mono">${x.shape ? x.shape.prev_runs.join(' ') : '-'}</td>
        <td class="mono">${x.shape ? x.shape.match_last.replace(/J/g, '정').replace(/K/g, '꺽') : '-'}</td>
        <td>${colorChip(x.pick)} <small class="muted">${PICK[x.pick_dir] || ''}</small></td>
        <td>${colorChip(x.actual)} <small class="muted">${DIR[x.act_dir] || ''}</small></td>
        <td class="small">${METHOD[x.method] || x.method || '-'}</td></tr>`).join('');
    return `<div class="scroll-x"><table class="ll-table rv-table">
        <thead><tr><th>회차</th><th>모양</th><th>끝난 구간(최신 먼저)</th><th>최근 정꺽</th><th>예측</th><th>실제</th><th>방식</th></tr></thead>
        <tbody>${rows}</tbody></table></div>`;
}

function hypHtml(h) {
    if (h.error) return `<li class="pd-lose">형식 오류 — ${esc(h.error)}</li>`;
    const t = h.result.train;
    const v = h.result.test;
    const tag = h.adopted ? '<b class="pd-win">채택</b>' : '<span class="muted">탈락</span>';
    return `<li>${tag} ${h.desc} <small class="muted">· 학습 ${pct(t.rate)} (${t.n}) · 검증 ${pct(v.rate)} (${v.n}) · ${h.result.verdict}</small></li>`;
}

function aiHtml(ai, busy) {
    if (busy) return '<p class="muted small">AI 가 원인 분석 중…</p>';
    if (!ai) return '<p class="muted small">AI 분석 대기 중</p>';
    if (ai.status !== 'ok') return `<p class="pd-lose small">AI 분석 실패: ${esc(ai.error || ai.status)}</p>`;
    const hyps = (ai.hypotheses || []).map(hypHtml).join('');
    const prompt = ai.prompt ? `<details class="more"><summary>AI 에게 보낸 질문 보기</summary><pre class="ll-pre">${esc(ai.prompt)}</pre></details>` : '';
    return `<div class="rv-ai">
        <p><b>왜 틀렸나</b> ${esc(ai.why)}</p>
        <p><b>교훈</b> ${esc(ai.lesson)}</p>
        ${hyps ? `<div class="caption">검증한 규칙</div><ul class="rs-hyps">${hyps}</ul>` : ''}
        <p class="muted small">${ai.length_at}연패 시점 분석 · ${ai.took}초</p>${prompt}</div>`;
}

function incidentHtml(inc, i, busy) {
    const kinds = inc.kinds.map((k) => `<span class="rv-kind">${k.kind} <b>${k.n}</b></span>`).join('');
    return `<details class="rv-inc${inc.ongoing ? ' ongoing' : ''}" ${i === 0 ? 'open' : ''}>
        <summary><b>${inc.length}연패</b> <span class="muted">${inc.from}~${inc.to}회차</span>${inc.ongoing ? ' <span class="rv-on">진행 중</span>' : ''}</summary>
        <div class="rv-kinds">${kinds}</div>
        ${aiHtml(inc.ai, busy === inc.id)}
        <details class="more"><summary>저장된 카드 모양 ${inc.rounds.length}회차 보기</summary>${roundsHtml(inc.rounds)}</details>
    </details>`;
}

export function renderLossReview(state) {
    const p = state.prediction;
    const el = document.getElementById('loss-review');
    if (!p) return;
    const r = p.review;
    const list = r?.incidents?.length
        ? r.incidents.map((inc, i) => incidentHtml(inc, i, r.status?.busy)).join('')
        : '<p class="muted">아직 5연패 이상 구간 없음</p>';
    el.innerHTML = `${winrateHtml(p.winrate)}${statsHtml(p.intervene, r, p.next)}
        <div class="caption">연패 구간 ${r?.total ?? 0}개 <small class="muted">(최근 ${r?.incidents?.length ?? 0}개 표시)</small></div>${list}`;
    const hint = document.getElementById('loss-review-hint');
    if (hint) hint.textContent = p.next?.method === 'intervene' ? `개입 중 · ${p.next.intervene.streak}연패` : `${r?.total ?? 0}개 구간 저장`;
}
