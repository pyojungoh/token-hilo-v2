/* [사용자 요청 2026-12-22] 손익 기록 한 판을 누르면: 시작부터 초기화까지 배팅별 누적 손익 그래프 팝업.
   어디까지 올랐다(최고점) 떨어졌다(최저점) 다시 올랐는지, 마틴이 끝까지 가서 죽은 곳(사망)이 어디인지 한눈에.
   한 줄 그래프라 범례 없음 · 손가락/마우스를 대면 그 배팅의 시각·누적 손익·금액·승패가 뜸. */

const W = 360;
const H = 210;
const PAD = { l: 44, r: 12, t: 26, b: 26 };
const LINE = '#00e5ff';      // 누적 손익 선
const GOOD = '#2bff88';      // 최고점
const BAD = '#ff2d55';       // 최저점 · 사망
const GRID = '#2a2e45';
const INK = '#c3c8e6';
const INK2 = '#8a90b0';

// 금액은 앱 표기 그대로 C (1C = 1만 원)
const cN = (n) => {
    const v = Math.abs(n) / 10000;
    const t = v >= 10 ? v.toFixed(1) : v >= 1 ? v.toFixed(2) : v.toFixed(2);
    return t.replace(/\.?0+$/, '') || '0';
};
const won = (n) => `${n > 0 ? '+' : n < 0 ? '−' : ''}${cN(n)}C`;
const amt = (n) => `${cN(n)}C`;
const man = (n) => `${n > 0 ? '+' : n < 0 ? '−' : ''}${(Math.abs(n) / 10000).toFixed(Math.abs(n) >= 100000 ? 0 : 1).replace(/\.0$/, '')}C`;
const hm = (t) => new Date(t + 9 * 3600 * 1000).toISOString().slice(11, 16);

/** 배팅 목록 → 사망(마틴이 이기지 못하고 처음 금액으로 돌아간 곳) 위치 */
export function findBusts(pts) {
    if (!pts.length) return [];
    const base = Math.min(...pts.map((p) => p.amount).filter((a) => a > 0));
    const out = [];
    for (let i = 0; i < pts.length - 1; i += 1) {
        const p = pts[i];
        const nx = pts[i + 1];
        if (!p.win && p.amount > base && nx.amount <= base) out.push(i);
    }
    // 판이 마틴 맨 끝 금액에서 지고 끝났으면 그것도 사망
    const last = pts[pts.length - 1];
    const top = Math.max(...pts.map((p) => p.amount));
    if (!last.win && last.amount === top && last.amount > base) out.push(pts.length - 1);
    return out;
}

/** 요약 숫자 */
export function summarize(pts) {
    let peak = 0;
    let peakI = -1;
    let low = 0;
    let lowI = -1;
    let dd = 0;
    let ddFrom = -1;
    let ddTo = -1;
    let runPeak = 0;
    let runPeakI = -1;
    let lose = 0;
    let maxLose = 0;
    pts.forEach((p, i) => {
        if (p.profit > peak) { peak = p.profit; peakI = i; }
        if (p.profit < low) { low = p.profit; lowI = i; }
        if (p.profit > runPeak) { runPeak = p.profit; runPeakI = i; }
        if (runPeak - p.profit > dd) { dd = runPeak - p.profit; ddFrom = runPeakI; ddTo = i; }
        lose = p.win ? 0 : lose + 1;
        maxLose = Math.max(maxLose, lose);
    });
    const wins = pts.filter((p) => p.win).length;
    return { peak, peakI, low, lowI, dd, ddFrom, ddTo, wins, losses: pts.length - wins, maxLose,
        final: pts.length ? pts[pts.length - 1].profit : 0 };
}

function chartSvg(pts, s, busts) {
    const n = pts.length;
    const vals = pts.map((p) => p.profit).concat([0]);
    let lo = Math.min(...vals);
    let hi = Math.max(...vals);
    const span = Math.max(hi - lo, 10000);
    lo -= span * 0.08;
    hi += span * 0.12;
    const x = (i) => PAD.l + (n <= 1 ? 0 : (i / (n - 1)) * (W - PAD.l - PAD.r));
    const y = (v) => PAD.t + (1 - (v - lo) / (hi - lo)) * (H - PAD.t - PAD.b);
    const ticks = [];
    const step = Math.pow(10, Math.floor(Math.log10(span / 3)));
    const unit = [1, 2, 5, 10].map((m) => m * step).find((u) => span / u <= 5) || step * 10;
    for (let v = Math.ceil(lo / unit) * unit; v <= hi; v += unit) ticks.push(v);
    const grid = ticks.map((v) => `<line x1="${PAD.l}" x2="${W - PAD.r}" y1="${y(v)}" y2="${y(v)}" stroke="${GRID}" stroke-width="1"/>`
        + `<text x="${PAD.l - 6}" y="${y(v) + 3}" text-anchor="end" font-size="9" fill="${INK2}">${man(v)}</text>`).join('');
    const zero = `<line x1="${PAD.l}" x2="${W - PAD.r}" y1="${y(0)}" y2="${y(0)}" stroke="${INK2}" stroke-width="1" stroke-dasharray="3 3"/>`;
    const path = pts.map((p, i) => `${i ? 'L' : 'M'}${x(i).toFixed(1)},${y(p.profit).toFixed(1)}`).join('');
    const line = n > 1 ? `<path d="${path}" fill="none" stroke="${LINE}" stroke-width="2" stroke-linejoin="round" stroke-linecap="round"/>` : '';
    // 최고점 → 최저 하락 구간 옅게
    const ddBand = s.ddFrom >= 0 && s.ddTo > s.ddFrom
        ? `<rect x="${x(s.ddFrom)}" y="${PAD.t}" width="${Math.max(1, x(s.ddTo) - x(s.ddFrom))}" height="${H - PAD.t - PAD.b}" fill="${BAD}" opacity="0.08"/>` : '';
    const dot = (i, color, label, above) => {
        if (i < 0) return '';
        const cx = x(i);
        const cy = y(pts[i].profit);
        const ty = above ? cy - 9 : cy + 16;
        const anchor = cx < PAD.l + 50 ? 'start' : cx > W - PAD.r - 50 ? 'end' : 'middle';
        return `<circle cx="${cx}" cy="${cy}" r="4.5" fill="${color}" stroke="#0b0d14" stroke-width="2"/>`
            + `<text x="${cx}" y="${ty}" text-anchor="${anchor}" font-size="10" font-weight="700" fill="${INK}">${label}</text>`;
    };
    const bustMarks = busts.map((i) => {
        const cx = x(i);
        const cy = y(pts[i].profit);
        return `<g stroke="${BAD}" stroke-width="2.5" stroke-linecap="round"><line x1="${cx - 5}" y1="${cy - 5}" x2="${cx + 5}" y2="${cy + 5}"/><line x1="${cx - 5}" y1="${cy + 5}" x2="${cx + 5}" y2="${cy - 5}"/></g>`;
    }).join('');
    const xl = n ? `<text x="${PAD.l}" y="${H - 8}" font-size="9" fill="${INK2}">${hm(pts[0].t)}</text>`
        + `<text x="${W - PAD.r}" y="${H - 8}" text-anchor="end" font-size="9" fill="${INK2}">${hm(pts[n - 1].t)}</text>` : '';
    return `<svg class="sc-svg" viewBox="0 0 ${W} ${H}" role="img" aria-label="배팅별 누적 손익 그래프">${grid}${zero}${ddBand}${line}${bustMarks}`
        + `${dot(s.peakI, GOOD, `최고 ${man(s.peak)}`, true)}${dot(s.lowI, BAD, `최저 ${man(s.low)}`, false)}${xl}`
        + `<line class="sc-cross" x1="0" x2="0" y1="${PAD.t}" y2="${H - PAD.b}" stroke="${INK}" stroke-width="1" opacity="0"/>`
        + `<circle class="sc-hot" r="5" fill="${LINE}" stroke="#0b0d14" stroke-width="2" opacity="0"/>`
        + `<rect class="sc-hit" x="${PAD.l}" y="0" width="${W - PAD.l - PAD.r}" height="${H}" fill="transparent"/></svg>`;
}

function bind(box, pts) {
    const svg = box.querySelector('.sc-svg');
    const tip = box.querySelector('.sc-tip');
    const cross = svg.querySelector('.sc-cross');
    const hot = svg.querySelector('.sc-hot');
    const n = pts.length;
    if (!n) return;
    const vals = pts.map((p) => p.profit).concat([0]);
    let lo = Math.min(...vals);
    let hi = Math.max(...vals);
    const span = Math.max(hi - lo, 10000);
    lo -= span * 0.08;
    hi += span * 0.12;
    const show = (clientX) => {
        const r = svg.getBoundingClientRect();
        const vx = ((clientX - r.left) / r.width) * W;
        const i = Math.max(0, Math.min(n - 1, Math.round(((vx - PAD.l) / (W - PAD.l - PAD.r)) * (n - 1))));
        const p = pts[i];
        const cx = PAD.l + (n <= 1 ? 0 : (i / (n - 1)) * (W - PAD.l - PAD.r));
        const cy = PAD.t + (1 - (p.profit - lo) / (hi - lo)) * (H - PAD.t - PAD.b);
        cross.setAttribute('x1', cx); cross.setAttribute('x2', cx); cross.setAttribute('opacity', '0.5');
        hot.setAttribute('cx', cx); hot.setAttribute('cy', cy); hot.setAttribute('opacity', '1');
        tip.hidden = false;
        tip.innerHTML = `<b>${hm(p.t)}</b> · ${i + 1}번째 배팅<br>누적 <b class="${p.profit >= 0 ? 'plus' : 'minus'}">${won(p.profit)}</b><br>`
            + `${amt(p.amount)} ${p.color === 'RED' ? '빨강' : '검정'} → <b class="${p.win ? 'plus' : 'minus'}">${p.win ? '승' : '패'}</b>${p.win ? '' : ` · 마틴 ${p.step}연패`}`;
        const left = (cx / W) * r.width;
        tip.style.left = `${Math.max(4, Math.min(r.width - 170, left - 85))}px`;
    };
    const hide = () => { tip.hidden = true; cross.setAttribute('opacity', '0'); hot.setAttribute('opacity', '0'); };
    const hit = svg.querySelector('.sc-hit');
    hit.addEventListener('pointermove', (e) => show(e.clientX));
    hit.addEventListener('pointerdown', (e) => show(e.clientX));
    hit.addEventListener('pointerleave', hide);
}

/** [사용자 요청 2026-12-23] 손익 메뉴의 수익 숫자(오늘·이번 달·전체·날짜)를 눌러도 그래프:
 *  여러 판을 이어서 배팅마다 누적 수익(delta 합)으로 그린다. */
export function openRangeChart(title, startMs, endMs) {
    return openSessionChart({ startedAt: startMs, endedAt: endMs, open: !endMs }, 0, { title, cumulative: true });
}

export async function openSessionChart(row, no, opt = {}) {
    const old = document.getElementById('sc-pop');
    if (old) old.remove();
    const pop = document.createElement('div');
    pop.id = 'sc-pop';
    pop.className = 'm-pop';
    pop.innerHTML = `<div class="m-pop-box sc-box"><div class="sc-head"><p class="m-pop-k">${opt.title ? opt.title : `SESSION #${no}`} · 손익 흐름</p>`
        + '<button type="button" class="sc-close" aria-label="닫기">✕</button></div><p class="sc-load">불러오는 중…</p></div>';
    document.body.appendChild(pop);
    const close = () => pop.remove();
    pop.addEventListener('click', (e) => { if (e.target === pop) close(); });
    pop.querySelector('.sc-close').addEventListener('click', close);
    const box = pop.querySelector('.sc-box');
    const start = Math.floor(Number(row.startedAt) || 0);
    const end = row.open ? 0 : Math.floor(Number(row.endedAt) || 0);
    let d = null;
    try {
        d = await (await fetch(`/api/session-curve?start=${start}&end=${end}`, { cache: 'no-store' })).json();
    } catch (e) { d = null; }
    const load = box.querySelector('.sc-load');
    if (!d || !d.ok) { load.textContent = (d && d.error) || '불러오지 못했어요'; return; }
    const pts = d.points || [];
    if (opt.cumulative) {   // 여러 판: 판마다 0부터 다시 세는 profit 대신 배팅 결과(delta)를 이어서 더함
        let cum = 0;
        pts.forEach((p) => { cum += Number(p.delta) || 0; p.profit = cum; });
    }
    if (pts.length < 2) { load.textContent = opt.cumulative ? '이 기간에는 그릴 배팅 기록이 없어요' : '이 판에는 그릴 배팅 기록이 없어요'; return; }
    load.remove();
    const s = summarize(pts);
    const busts = findBusts(pts);
    const cell = (k, v, cls = '') => `<div class="sc-cell"><small>${k}</small><b class="${cls}">${v}</b></div>`;
    const stats = '<div class="sc-stats">'
        + cell('최종', `${won(s.final)}`, s.final >= 0 ? 'plus' : 'minus')
        + cell('최고점', `${won(s.peak)}${s.peakI >= 0 ? ` · ${hm(pts[s.peakI].t)}` : ''}`, 'plus')
        + cell('최저점', `${won(s.low)}${s.lowI >= 0 ? ` · ${hm(pts[s.lowI].t)}` : ''}`, 'minus')
        + cell('최고점에서 가장 많이 빠짐', `${won(-s.dd)}${s.ddFrom >= 0 ? ` · ${hm(pts[s.ddFrom].t)}→${hm(pts[s.ddTo].t)}` : ''}`, 'minus')
        + cell('배팅', `${pts.length}번 · ${s.wins}승 ${s.losses}패 · 최장 ${s.maxLose}연패`)
        + cell('사망 (마틴 끝까지)', busts.length ? `${busts.length}번` : '없음', busts.length ? 'minus' : '')
        + '</div>';
    const bustList = busts.length
        ? `<ul class="sc-busts">${busts.map((i) => `<li>✕ ${hm(pts[i].t)} · ${amt(pts[i].amount)} 단계에서 짐 · 누적 ${won(pts[i].profit)}</li>`).join('')}</ul>` : '';
    box.insertAdjacentHTML('beforeend', `${stats}<div class="sc-chart">${chartSvg(pts, s, busts)}<div class="sc-tip" hidden></div></div>`
        + `<p class="sc-note">선 = 배팅할 때마다 ${opt.cumulative ? '그 기간 누적 수익(여러 판 이어서)' : '그 판 누적 손익'} · ✕ = 사망 · 빨간 띠 = 최고점에서 가장 많이 빠진 구간 · 입금·환전 반영 전</p>${bustList}`);
    bind(box, pts);
}
