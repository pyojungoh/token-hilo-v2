// 이번 픽 근거(종합 픽 계산 · AI 모델 · Cursor AI · 전체 투표) + 방식별 성적 표 (서버 계산).
import { analyzerLabels, colorChip, pct } from './pred-common.js';

const TIEBREAK_TEXT = { recent_rate: '동점 → 최근 승률 높은 쪽', last_color: '동점 → 직전 카드 색' };

function usedHtml(a, labels) {
    if (!a) return '';
    if (a.fallback) return '<p class="muted small">지금 상황에서 승률이 기준 이상인 분석기가 없어 다수결 픽을 그대로 씁니다</p>';
    const items = a.used.map((u) => `<span class="pd-used ${u.inverted ? 'inv' : ''}">${labels[u.name] || u.name}${u.inverted ? ' <b>역픽</b>' : ''} ${colorChip(u.color)}
        <small>${u.inverted ? `틀림 ${pct(u.p)}` : pct(u.p)} · 가중 ${u.weight.toFixed(2)}</small></span>`).join('');
    const pair = a.pair ? `<span class="pd-used pair">교집합 ${labels[a.pair.a]} ∩ ${labels[a.pair.b]} ${colorChip(a.pair.color)}
        <small>${pct(a.pair.p)} (${a.pair.n}회) · +${a.pair.bonus.toFixed(2)}</small></span>` : '';
    return `<div class="pd-used-list">${items}${pair}</div>`;
}

function mlHtml(n, labels) {
    const m = n.ml;
    if (!m) return '';
    if (!m.pick) return `<p class="muted small">학습 기록 ${m.n}회 — 더 쌓이면 픽을 냅니다</p>`;
    const keep = m.pick === n.last_color;
    const featName = (f) => {
        const [kind, key] = f.name.split(':');
        if (kind === 'vote') return `${labels[key] || key} ${f.value > 0 ? '(직전 색)' : '(반대 색)'}`;
        return `상황: ${n.state === key && n.state_label ? n.state_label : key}`;
    };
    const tops = m.top.map((f) => {
        const toward = f.weight * f.value > 0 ? '이어짐 쪽' : '바뀜 쪽';
        return `<span class="pd-used">${featName(f)} <small>${toward} ${Math.abs(f.weight * f.value).toFixed(2)}</small></span>`;
    }).join('');
    return `<p class="small">${colorChip(m.pick)} 직전 색 ${keep ? '이어짐' : '바뀜'} · 이어질 확률 ${pct(m.p_same)} · 직전 ${m.n}회로 학습</p>
        <div class="pd-used-list">${tops}</div>`;
}

function llmHtml(n, s, labels) {
    if (!s) return '';
    const sup = n.supervisor;
    const who = (sup?.analyzers || []).map((name) => labels[name] || name).join(', ') || '없음';
    let body;
    if (sup?.changed) body = `${colorChip(sup.pick)} <small class="muted">${who} · ${sup.reason || ''}</small>`;
    else if (sup) body = `<small class="muted">${sup.reason} (${who})</small>`;
    else if (s.busy) body = '<small class="muted">자리마다 분석기를 다시 앉히는 중…</small>';
    else body = `<small class="muted">${s.note || '자리마다 분석기를 앉혀 연주합니다.'}</small>`;
    const err = s.last_error ? ` · <span class="pd-lose">${s.last_error}</span>` : '';
    const off = s.enabled ? '' : ` · 질문 꺼짐 (${s.reason}). 승률 표로 고르는 교체는 그대로입니다`;
    return `<p class="small">${body} <small class="muted">(오늘 질문 ${s.used_today}회 · 제한 없음${off}${err})</small></p>`;
}

function block(title, body) {
    return body ? `<div class="dt-block"><h3>${title}</h3>${body}</div>` : '';
}

function detailHtml(n, labels, llmStatus) {
    if (!n) return '<p class="muted">기록이 더 쌓이면 예측을 시작합니다</p>';
    const votes = n.votes.map((v) => `<div class="pd-vote">
        <span class="pd-vote-name">${labels[v.name] || v.name}</span>${colorChip(v.color)}
        <span class="muted small">${v.why || ''}</span></div>`).join('');
    const tally = n.tally ? `레드 ${n.tally.RED} : 블랙 ${n.tally.BLACK}` : '';
    return `${block(`종합 픽 ${colorChip(n.adaptive?.pick)} — 사용한 유리한 분석기`, usedHtml(n.adaptive, labels))}
        ${block('AI 모델', mlHtml(n, labels))}
        ${block('감독', llmHtml(n, llmStatus, labels))}
        ${block('비교용 다수결', `<p class="small">${colorChip(n.majority)} ${tally}${n.tiebreak ? ` · ${TIEBREAK_TEXT[n.tiebreak]}` : ''}</p>`)}
        <details class="more"><summary>분석기 전체 투표 보기 (${n.votes.length}개)</summary><div class="pd-votes">${votes}</div></details>`;
}

function methodsHtml(m, n) {
    if (!m) return '';
    const scores = n?.final?.scores || {};
    const current = n?.final?.method;
    const row = (name, s, key) => {
        const sc = key ? scores[key] : null;
        return `<tr class="${key && key === current ? 'pd-cur' : ''}"><th>${name}</th><td>${pct(s.rate)}</td><td>${s.wins}/${s.total}</td>
        <td>${pct(s.recent_rate)}</td><td class="pd-lose">${s.max_lose}</td>
        <td>${sc ? `${pct(sc.p)} <small class="muted">${sc.lose_streak ? `${sc.lose_streak}연패` : ''}</small>` : ''}</td></tr>`;
    };
    const sw = m.switch;
    return `<div class="scroll-x"><table class="pd-methods">
        <thead><tr><th>방식</th><th>적중률</th><th>적중/판단</th><th>최근 ${sw.recent_n}회</th><th>최대 연패</th><th>전환 점수</th></tr></thead>
        <tbody>${row(`<b>자동 전환</b> <small class="muted">(${sw.changes}번 전환)</small>`, sw)}
        ${m.candidates.map((c) => row(`└ ${c.label}${c.selectable ? '' : ' <small class="muted">(비교용)</small>'}`, c, c.method)).join('')}
        ${m.situation ? row('└ 상황 픽 <small class="muted">(비교용)</small>', m.situation) : ''}</tbody></table></div>
        <p class="desc">자동 전환: 지금 방식이 ${sw.rule.lose_streak}연패하거나 다른 방식이 최근 성적에서 ${Math.round(sw.rule.margin * 100)}%p 이상 앞서면
            그 방식으로 바꿈 (전환 점수 = 최근 ${sw.rule.recent}회, 최근일수록 크게) · 각 회차 직전 기록만으로 계산 · 굵은 줄 = 지금 쓰는 방식</p>
        <p class="desc">상황 분석은 퐁당에서 줄 높이 국면과 색 줄→정/꺽 영향이 같은 색일 때, 줄 3개 이상이면 흐름 로테이션(없으면 덩어리 모양), 줄 2개째면 정/꺽 줄 이어짐에 표를 낸다. 그 외에는 보류한다. 종합 픽은 다른 분석기와 같이, 그 상황의 최근 성적이 53% 이상일 때만 이 표에 가중치를 준다. 위 상황 픽 줄은 그 규칙을 매 판 적용한 비교다.</p>`;
}

export function renderPredictionDetail(state) {
    const p = state.prediction;
    if (!p) return;
    document.getElementById('pd-detail').innerHTML = detailHtml(p.next, analyzerLabels(p), p.llm_status);
    document.getElementById('pd-methods').innerHTML = methodsHtml(p.methods, p.next);
}
