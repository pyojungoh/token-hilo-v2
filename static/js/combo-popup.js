// [2027-01-01 21:57 사용자 "모바일에서 그래프 누르면 좀 더 많은 기록의 그래프를 팝업으로 볼 수 있게 — 그래야 내가 분석기를 바꿀지 말지 선택을 할 테니까"]
// 조합 % 큰 그래프 팝업: 최근 100/300/600/1200블록 · 채굴기 교체 자리 · 방향 띠 · 신호 성공/실패 눈금 · 채굴기 묶음별 성적
import { subscribe } from './store.js';

const esc = (s) => String(s).replace(/&/g, '&amp;').replace(/"/g, '&quot;').replace(/</g, '&lt;');
const hm = (t) => { if (!t) return ''; const d = new Date((t > 1e11 ? t : t * 1000)); return `${String(d.getHours()).padStart(2, '0')}:${String(d.getMinutes()).padStart(2, '0')}`; };
let want = 300;

function draw(card, data) {
    const pts = (data.points || []).filter((p) => p[2] != null);
    const body = card.querySelector('.cgp-body');
    if (pts.length < 5) { body.innerHTML = '<p class="muted">아직 기록이 모자라요</p>'; return; }
    const W = 1000; const H = 260; const TOP = 6; const BAND = 8; const TICK = 10; const PB = H - BAND - TICK - 6;   // 그래프 바닥
    const vals = pts.map((p) => p[2]);
    const rv = vals.concat(pts.map((p) => p[7]).filter((v) => v != null));   // 세로 범위는 전체 % 선까지 들어오게
    const lo = Math.min(0.28, Math.min(...rv) - 0.03); const hi = Math.max(0.72, Math.max(...rv) + 0.03);
    // [2027-01-02 16:23 사용자 "그래프 오른쪽 끝이 왼쪽으로 좀 나와야 — 숫자랑 겹쳐져서 안 보여. 숫자들도 5단위로 더 많이"]
    //   그래프는 왼쪽 93%까지만 그리고 오른쪽 7%는 눈금 숫자 자리. 눈금은 보이는 범위 안의 5% 단위 전부(가로 흐린 줄과 함께).
    const DW = W * 0.93;
    const x = (i) => (pts.length === 1 ? DW : (i / (pts.length - 1)) * DW);
    const y = (v) => TOP + (1 - (Math.min(hi, Math.max(lo, v)) - lo) / (hi - lo)) * (PB - TOP);
    const bw = DW / pts.length;
    const grid = []; for (let g = Math.ceil(lo * 20 - 1e-9) * 5; g <= hi * 100 + 1e-9; g += 5) grid.push(g / 100);
    const line = pts.map((p, i) => `${x(i).toFixed(1)},${y(p[2]).toFixed(1)}`).join(' ');
    const avg = pts.filter((p) => p[3] != null).length === pts.length ? pts.map((p, i) => `${x(i).toFixed(1)},${y(p[3]).toFixed(1)}`).join(' ') : '';
    const all = pts.map((p, i) => (p[7] != null ? `${x(i).toFixed(1)},${y(p[7]).toFixed(1)}` : '')).filter(Boolean).join(' ');   // [2027-01-02 15:44 사용자] 전체(채굴기 전부) % 선
    const sw = pts.map((p, i) => (p[5] ? i : -1)).filter((i) => i > 0);
    // [2027-01-01 23:44 사용자 "그래프도 갖고 온 분석기의 과거 내역으로"] 마지막 교체 전 구간에 '지금 분석기였다면 보였을 조합 %'를 노란 점선으로 겹친다(기록 선은 그대로)
    const gi = new Map(pts.map((p, i) => [p[0], i]));
    const bk = (data.back || []).filter((b) => gi.has(b[0]) && b[1] != null);
    const lastSw = sw.length ? sw[sw.length - 1] : -1;
    const backLine = bk.length >= 2 ? bk.map((b) => `${x(gi.get(b[0])).toFixed(1)},${y(b[1]).toFixed(1)}`).concat(lastSw > 0 ? [`${x(lastSw).toFixed(1)},${y(pts[lastSw][2]).toFixed(1)}`] : []).join(' ') : '';
    // 방향 띠·성공/실패 눈금은 같은 값이 이어지는 구간을 한 칸으로 묶어 그림
    let band = ''; let s0 = 0;
    for (let i = 1; i <= pts.length; i += 1) {
        if (i === pts.length || pts[i][4] !== pts[s0][4]) {
            band += `<rect class="${pts[s0][4] ? 'cgp-r' : 'cgp-n'}" x="${(s0 * bw).toFixed(1)}" y="${H - BAND}" width="${((i - s0) * bw).toFixed(1)}" height="${BAND}"/>`;
            s0 = i;
        }
    }
    const ticks = pts.map((p, i) => (p[6] == null ? '' : `<rect class="${p[6] ? 'cgp-w' : 'cgp-l'}" x="${(i * bw).toFixed(1)}" y="${H - BAND - TICK - 2}" width="${Math.max(bw * 0.8, 1.2).toFixed(1)}" height="${TICK}"/>`)).join('');
    const yPct = (v) => `${(((y(v)) / H) * 100).toFixed(2)}%`;
    const last = pts[pts.length - 1];
    const segs = (data.segs || []).slice().reverse();
    const segRow = (g) => {
        const rate = g.n ? Math.round((g.w / g.n) * 100) : null;
        return `<div class="cgp-seg ${g.now ? 'now' : ''}"><b>${g.cut ? '~' : ''}${hm(g.from)}${g.now ? ' ~ 지금' : ''}</b><span>${g.blocks}블록${g.mode !== 'normal' ? ` · ${g.mode === 'lose' ? '연패형' : '교차형'}` : ''}</span>`
            + `<span>신호 ${g.n}번 · 성공 ${g.w}${rate == null ? '' : ` (${rate}%)`}</span><span class="${g.mx >= 5 ? 'bad' : ''}">가장 긴 연속 실패 ${g.mx}${g.l5 ? ` · 5연속+ ${g.l5}번` : ''}</span></div>`;
    };
    body.innerHTML = `
        <div class="cgp-now">지금 조합 <b>${Math.round(last[2] * 100)}%</b>${last[3] != null ? ` · 100블록 평균 ${Math.round(last[3] * 100)}%` : ''}${last[7] != null ? ` · 전체 ${Math.round(last[7] * 100)}%` : ''} · ${last[4] ? '<i class="cgp-dot r"></i>역방향' : '<i class="cgp-dot n"></i>정방향'} · ${pts.length}블록 (${hm(pts[0][1])} ~ ${hm(last[1])})</div>
        <div class="cgp-plot">
            <svg viewBox="0 0 ${W} ${H}" preserveAspectRatio="none" aria-hidden="true">
                <rect class="cgp-mid" x="0" width="${DW}" y="${y(0.55).toFixed(1)}" height="${(y(0.45) - y(0.55)).toFixed(1)}"/>
                ${grid.filter((v) => v !== 0.5).map((v) => `<line class="cgp-grid" x1="0" x2="${DW}" y1="${y(v).toFixed(1)}" y2="${y(v).toFixed(1)}"/>`).join('')}
                <line class="cgp-50" x1="0" x2="${DW}" y1="${y(0.5).toFixed(1)}" y2="${y(0.5).toFixed(1)}"/>
                ${sw.map((i) => `<line class="cgp-sw" x1="${x(i).toFixed(1)}" x2="${x(i).toFixed(1)}" y1="0" y2="${H}"/>`).join('')}
                ${avg ? `<polyline class="cgp-avg" points="${avg}"/>` : ''}
                ${all.includes(' ') ? `<polyline class="cgp-all" points="${all}"/>` : ''}
                <polyline class="cgp-line" points="${line}"/>
                ${backLine ? `<polyline class="cgp-back" points="${backLine}"/>` : ''}
                ${ticks}${band}
            </svg>
            ${grid.map((v) => `<em class="cgp-y${v === 0.5 ? ' mid' : ''}" style="top:${yPct(v)}">${Math.round(v * 100)}</em>`).join('')}
            ${sw.map((i) => `<u class="cgp-swt" style="left:${((x(i) / W) * 100).toFixed(1)}%">교체 ${hm(pts[i][1])}</u>`).join('')}
            <i class="cgp-cur" style="top:${yPct(last[2])};left:${((DW / W) * 100).toFixed(1)}%"></i>
        </div>
        <div class="cgp-x"><span>${hm(pts[0][1])}</span><span>${hm(pts[Math.floor(pts.length / 2)][1])}</span><span>${hm(last[1])}</span></div>
        <div class="cgp-legend">굵은 선 조합 %(그때 화면 값) · ${backLine ? '<u class="bk">노란 점선</u> 지금 분석기였다면 보였을 값(교체 전) · ' : ''}흐린 선 100블록 평균 · <u class="al">분홍 선</u> 전체 % · 가운데 띠 45~55% · <u class="sw">주황 점선</u> 채굴기 교체 · 아래 눈금 <i class="w"></i>성공 <i class="l"></i>실패(실제로 나간 신호) · 맨 아래 띠 <i class="r"></i>역방향 <i class="n"></i>정방향</div>
        <div class="cgp-segs"><h4>채굴기별 성적 (최신이 위)</h4>${segs.map(segRow).join('')}</div>`;
}

// [2027-01-02 19:06 사용자 "그래프가 실시간으로 바뀌게 해줘. 계속 껐다 켰다 너무 힘들어"] 열어 둔 동안 새 블록(또는 조합 % 변화)이 올 때마다 조용히 다시 그린다.
//   quiet = 화면을 비우지 않고 새 그림으로 바꿔치기(깜빡임 없음). 받아 오는 중에 또 부르면 건너뛰고, 실패하면 지금 그림을 그대로 둔다.
let busy = false;
async function load(card, quiet = false) {
    card.querySelectorAll('.cgp-range button').forEach((b) => b.classList.toggle('on', Number(b.dataset.n) === want));
    const body = card.querySelector('.cgp-body');
    if (busy && quiet) return;
    busy = true;
    if (!quiet) body.innerHTML = '<p class="muted">불러오는 중…</p>';
    try {
        const n0 = want;
        const r = await fetch(`/api/combo-hist?n=${n0}`, { cache: 'no-store' });
        const j = await r.json();
        if (n0 === want && card.isConnected) draw(card, j);
    } catch (e) { if (!quiet) body.innerHTML = '<p class="muted">기록을 불러오지 못했어요</p>'; }
    busy = false;
}

export function openComboPopup() {
    const old = document.getElementById('cg-popup');
    if (old) old.remove();
    const ov = document.createElement('div');
    ov.id = 'cg-popup';
    ov.className = 'an-popup-overlay';
    // 새 블록이 오거나 조합 %가 바뀌면 다시 그림(가게 상태를 받아 보는 쪽에서 알려 줌) — 닫으면 그만둠
    let key = null; let last = 0;
    const sig = (st) => `${st?.prediction?.next?.gameID || ''}:${st?.prediction?.ox_panels?.mood?.combo_w ?? ''}:${st?.prediction?.ox_panels?.receiver?.on ? 1 : 0}`;
    const unsub = subscribe((st) => {
        const k = sig(st);
        if (key === null) { key = k; return; }
        if (k === key || Date.now() - last < 3000) return;      // 같은 블록이면 안 부름 · 아무리 자주 와도 3초에 한 번
        key = k; last = Date.now();
        const card = ov.querySelector('.cgp-card');
        if (card) load(card, true);
    });
    const close = () => { unsub(); ov.remove(); };
    ov.innerHTML = `<div class="anp-card cgp-card" role="dialog" aria-modal="true"><div class="anp-head"><h3 class="anp-title">조합 % 흐름</h3><button class="anp-close" type="button" aria-label="닫기">✕</button></div>
        <div class="cgp-range">${[100, 300, 600, 1200].map((n) => `<button type="button" data-n="${n}">${n}블록</button>`).join('')}</div><div class="cgp-body"></div></div>`;
    ov.addEventListener('click', (e) => {
        if (e.target === ov) { close(); return; }
        const b = e.target.closest('.cgp-range button');
        if (b) { want = Number(b.dataset.n) || 300; load(ov.querySelector('.cgp-card')); }
    });
    ov.querySelector('.anp-close').addEventListener('click', close);
    document.body.appendChild(ov);
    load(ov.querySelector('.cgp-card'));
}
