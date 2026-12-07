// 분석기 교집합 (서버 계산): 두 분석기가 같은 색을 냈을 때 승률.
const pct = (r) => (r == null ? '-' : `${(r * 100).toFixed(1)}%`);

export function renderAgreement(state) {
    const el = document.getElementById('agreement');
    const ag = state.prediction?.agreement;
    if (!ag) {
        el.innerHTML = '<p class="muted">예측 불러오는 중</p>';
        return;
    }
    if (!ag.pairs.length) {
        el.innerHTML = `<p class="muted">같은 색을 ${ag.min_samples}번 이상 낸 조합이 아직 없음</p>`;
        return;
    }
    const rows = ag.pairs.map((x, i) => `<tr>
        <td>${i + 1}</td><th>${x.a_label} <span class="muted">+</span> ${x.b_label}</th>
        <td class="as-rate ${x.rate >= 0.55 ? 'good' : x.rate < 0.45 ? 'bad' : ''}"><b>${pct(x.rate)}</b> <span class="muted">${x.wins}/${x.total}</span></td>
        <td class="muted">${pct(x.a_rate)} / ${pct(x.b_rate)}</td>
        <td class="${x.lift > 0 ? 'pd-win' : 'pd-lose'}">${x.lift > 0 ? '+' : ''}${(x.lift * 100).toFixed(1)}%p</td>
    </tr>`).join('');
    el.innerHTML = `<div class="ph-wrap"><table class="as-table">
        <thead><tr><th>순위</th><th>조합</th><th>같은 색일 때 승률</th><th>각자 승률</th><th>더 나은 쪽 대비</th></tr></thead>
        <tbody>${rows}</tbody></table></div>`;
}
