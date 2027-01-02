// 모바일 간단 보기(/m): 상단바 · 시간 막대 · 카드 그래프 · 정/꺽 그래프 · 예측기 4종 OX만.
import { apply, getState, subscribe } from './store.js';
import { connect } from './realtime.js';
import { initDesk } from './remote-desk.js';
import { startMoneyUnits } from './money-units.js';
import { startMiningWords } from './mining-words.js';
import { renderSettings, initSettings } from './settings-view.js';
import { renderConnection } from './views/connection-view.js';
import { renderRound, renderCountdown } from './views/round-view.js';
import { renderMatchStrip } from './views/match-strip-view.js';
import { renderColorStrip } from './views/color-strip-view.js';
import { renderOxList } from './views/ox-panels-view.js';
import { renderMiniTop } from './views/prediction-view.js';
import { openComboPopup } from './combo-popup.js';
import { initGraphPage } from './graph-page.js';


// 이 페이지는 화면 폭과 상관없이 고정바 실제 높이만큼 본문을 내린다
function fitTopbar() {
    const bar = document.querySelector('.topbar');
    if (bar) document.documentElement.style.setProperty('--topbar-h', `${bar.offsetHeight}px`);
}
const TOP_KEYS = ['daily1', 'daily2', 'daily3', 'daily4', 'daily5'];
// 아래 박스: 오늘의 조합 + 종합 + 두 그래프 연동 기록용 3개
// [고정] 분석 탭 OX판: 정상 종합·리시버가 항상 맨 위. 카드 꺾임 관련 줄(x_)은 넣지 않음
// [사용자 규칙] OX판의 정상 종합은 사망·규칙 상관없이 5개 다수결 OX(mix_plain). 고정바는 실배팅(top_normal) 그대로
const OX_KEYS = ['mix_plain', 'mix_recv', ...TOP_KEYS, 'daily_mix'];
let lastResultsRef = null;
let lastPredictionRef;

// 상단 고정바: 6종 지금 픽을 가로로 (아래 박스와 같은 순서)
const SHORT = { daily1: '오늘1', daily2: '오늘2', daily3: '오늘3', daily4: '오늘4', daily5: '오늘5' };
function chip(c) {
    if (c === 'OFF') return '<span class="pd-color none m-tp-c off">제외</span>';
    if (c === 'WAIT') return '<span class="pd-color none m-tp-c wait en">READY</span>';
    if (c === 'RED') return '<span class="pd-color v-red m-tp-c en">RED</span>';
    if (c === 'BLACK') return '<span class="pd-color v-black m-tp-c en">BLACK</span>';
    return '<span class="pd-color none m-tp-c en">REST</span>';
}
// 지금 연승/연패 (실제 베팅 기준: 쉼 건너뛰고 마지막 판부터 거꾸로)
function nowStreak(cells) {
    const bets = (cells || []).filter((x) => x === 'O' || x === 'X');
    if (!bets.length) return '<span class="m-tp-now">-</span>';
    const last = bets[bets.length - 1];
    let n = 0;
    for (let i = bets.length - 1; i >= 0 && bets[i] === last; i -= 1) n += 1;
    return last === 'O'
        ? `<span class="m-tp-now win">지금 ${n}연승</span>`
        : `<span class="m-tp-now lose">지금 ${n}연패</span>`;
}

// 흐름 표시(지난 흐름 설명용, 다음 판 예측 아님): 실제 건 판 최근 15판 기준
// 앞 8판 3승 이하(≤37%) → 뒤 7판 4승 이상(≥57%) = 회복
// 앞 8판 5승 이상(≥63%) → 뒤 7판 2승 이하(≤29%) = 급락
function flowTag(cells) {
    const b = (cells || []).filter((x) => x === 'O' || x === 'X').map((x) => (x === 'O' ? 1 : 0));
    if (b.length < 15) return '';
    const sum = (a) => a.reduce((s, v) => s + v, 0);
    const prev = sum(b.slice(-15, -7));
    const rec = sum(b.slice(-7));
    if (prev <= 3 && rec >= 4) return '<span class="m-tp-flow up">↗회복</span>';
    if (prev >= 5 && rec <= 2) return '<span class="m-tp-flow down">↘급락</span>';
    return '';
}

// 상단고정바 접기/펼치기 (이 브라우저에 기억)
function setTopCollapsed(on) {
    document.body.classList.toggle('m-top-collapsed', on);
    const btn = document.getElementById('m-top-toggle');
    if (btn) {
        btn.textContent = on ? '▼' : '▲';
        btn.setAttribute('aria-expanded', on ? 'false' : 'true');
    }
    try { localStorage.setItem('m-top-collapsed', on ? '1' : '0'); } catch (e) { /* 저장 안 돼도 동작 */ }
    fitTopbar();
}
function initTopToggle() {
    let on = false;
    try { on = localStorage.getItem('m-top-collapsed') === '1'; } catch (e) { on = false; }
    setTopCollapsed(on);
    document.getElementById('m-top-toggle')?.addEventListener('click', () => {
        setTopCollapsed(!document.body.classList.contains('m-top-collapsed'));
    });
}
// 접었을 때 보이는 6조합 종합 지금 픽
function renderMixMini(state, stale) {
    const el = document.getElementById('m-mix-mini');
    if (!el) return;
    const cur = state.prediction?.ox_panels?.current || {};
    el.innerHTML = `종합 ${chip(stale ? 'WAIT' : cur.daily_mix)}`;
}

function renderTopPicks(state, stale) {
    renderMixMini(state, stale);
    // [사용자 요청 2026-12-29] HL 실전 연결 중엔 색 신호는 "계산만" — 걸지 않는다는 걸 화면에서 바로 알 수 있게 흐리게 + 띠 표시
    const hl = state.prediction?.ox_panels?.hilo_live || {};
    document.body.classList.remove('hl-live'); document.body.classList.remove('hl-both');   // 색은 늘 모바일 START 가 정함 → 색 신호 흐리게 안 함
    // [사용자 요청 2026-12-29] 띠는 없애고, HL 실전이 돌고 있으면 상단 '연습' 아이콘이 깜빡임 (신호가 있으면 더 빠르게) · 자세한 건 연습 페이지에서
    const old = document.getElementById('m-hl-band'); if (old) old.remove();
    const icon = document.querySelector('.m-practice-link');
    if (icon) {
        const on = !!hl.desk && hl.active !== false && !hl.paused;
        icon.classList.toggle('hl-on', on);
        icon.classList.toggle('hl-sig', on && !!hl.pick);
        icon.classList.toggle('hl-both', on && !!hl.both);
        icon.title = on ? `HL 실전 중 · ${hl.desk}${hl.both ? ' · 동시 모드' : ''}${hl.pick ? ` · 지금 ${hl.pick} ${hl.prev || ''} ${hl.rate || ''}배 ${hl.amount != null ? hl.amount + 'C' : ''}` : ''}` : '연습 페이지';
    }
    const el = document.getElementById('m-top-picks');
    if (!el) return;
    const ox = state.prediction?.ox_panels || {};
    const cur = ox.current || {};
    el.innerHTML = TOP_KEYS.filter((k) => ox.history?.[k]).map((k) => {
        const cells = ox.history?.[k]?.cells || ox[k] || [];
        // 실제 건 판 최근 25판 승률 (쉼 칸은 빼고 셈) — 참고용
        const c25 = cells.filter((x) => x === 'O' || x === 'X').slice(-25);
        const r25 = c25.length ? c25.filter((x) => x === 'O').length / c25.length : null;
        const rate = r25 === null ? '-' : `<b class="${r25 > 0.5 ? 'good' : 'bad'}">${Math.round(r25 * 100)}%</b>`;
        // 규칙에 걸린 조합도 색은 그대로 보여 주고, 종합에는 안 들어간다는 표시만 작게
        const why = (ox.daily_excluded || {})[k];
        const pick = stale ? 'WAIT' : cur[k];
        // 상태 점: 초록 = 종합에 들어감 · 노랑 = 2연패 등으로 종합 빠짐 · 빨강 = 사망
        const dot = why === '사망' ? 'dead' : why ? 'off' : 'ok';
        const no = String((SHORT[k] || k).replace('오늘', '')).padStart(2, '0');
        // 최고 연패 = 고를 때 1000판 최대 연패 (이걸 넘으면 사망)
        const meta = (ox.daily_meta || []).find((m) => m.key === k) || {};
        const mx = meta.max_lose != null ? `<span class="m-tp-mx">MAX ${meta.max_lose}</span>` : '';
        const sub = why === '사망' ? '<span class="m-tp-dead">DEAD</span>'
            : why ? `<span class="m-tp-ex">${/연패 중$/.test(why) ? why.replace(' 중', '') : '종합X'}</span>` : `${rate} ${nowShort(cells)}`;
        return `<div class="m-tp m-tp-slim${why ? ' is-ex' : ''}${why === '사망' ? ' is-dead' : ''}" title="${why ? `종합 쉼: ${why}` : ''}">`
            + `<div class="m-tp-head"><span class="m-tp-l">${no}</span><i class="m-tp-dot ${dot}"></i>${mx}</div>`
            + `${chip(pick)}<div class="m-tp-sub">${sub}</div></div>`;
    }).join('');
}

// 지금 연승/연패 짧게 (쉼 건너뛰고 건 판 기준): '2패' / '1승'
function nowShort(cells) {
    const bets = (cells || []).filter((x) => x === 'O' || x === 'X');
    if (!bets.length) return '';
    const last = bets[bets.length - 1];
    let n = 0;
    for (let i = bets.length - 1; i >= 0 && bets[i] === last; i -= 1) n += 1;
    return last === 'O' ? `<b class="good">${n}승</b>` : `<b class="bad">${n}패</b>`;
}

// 시간 막대 밑: 최근 15장 (왼쪽 = 최신, 맨 오른쪽 = 다음 판 정/꺽 비교 카드)
function renderLast15(state) {
    const el = document.getElementById('m-last15');
    if (!el) return;
    const cards = (state.results || []).slice(0, 15);
    el.innerHTML = cards.map((c, i) => {
        const cls = c.joker ? 'j' : c.color === 'RED' ? 'r' : c.color === 'BLACK' ? 'b' : 'n';
        const txt = String(c.gameID ?? '').slice(-3);
        const cmp = i === 14 ? ' cmp' : '';
        return `<span class="m-l15 ${cls}${cmp}" title="${c.gameID}회차">${txt}</span>`;
    }).join('');
}

// 분위기 표시줄 (지난 흐름 설명용, 다음 판 예측 아님)
// 30판 승률이 100판보다 5%p 넘게 높으면 ↗, 낮으면 ↘, 아니면 →
function moodArrow(r30, r100) {
    if (r30 == null || r100 == null) return '<span class="mm-flat">-</span>';
    const d = r30 - r100;
    if (d >= 0.05) return '<span class="mm-up">↗</span>';
    if (d <= -0.05) return '<span class="mm-down">↘</span>';
    return '<span class="mm-flat">→</span>';
}
function pct(r) { return r == null ? '-' : `${Math.round(r * 100)}%`; }
function betRate(keys, ox, n) {
    let tot = 0; let hit = 0;
    keys.forEach((k) => {
        (ox.history?.[k]?.cells || []).slice(-n).forEach((x) => {
            if (x === 'O' || x === 'X') { tot += 1; if (x === 'O') hit += 1; }
        });
    });
    return tot ? hit / tot : null;
}
// 상단 시간 그래프 옆 아이콘: 전체(분석기)·조합 지금 승률 (최근 가중) — 연승/연패 표시 대신
function moodIcon(name, r, r100, th = 0.05) {
    const cls = r == null ? '' : r <= 0.45 ? 'bad' : r >= 0.55 ? 'good' : 'mid';
    const ar = r == null || r100 == null ? '' : r - r100 >= th ? '↗' : r - r100 <= -th ? '↘' : '';
    return `<span class="mmi ${cls}"><small>${name}</small>${pct(r)}${ar}</span>`;
}
// [2027-01-01 20:01 사용자 "아이들·마이 시그널 좌우 폭을 줄이고 그 오른쪽에 조합의 그래프를 — 올라가는 중인지 내려가는 중인지 떨고 있는 건지 파악을 더 쉽게"]
//   서버 mood.combo_hist = [[블록, 조합 %, 100블록 평균, 역방향이었나], …] (오래된 것 → 지금). 왼쪽이 예전, 오른쪽 끝 점이 지금.
//   세로는 20~80% 고정(날마다 같은 눈금이라 폭이 큰지 작은지 비교됨) · 점선 = 50% · 흐린 선 = 100블록 평균 · 아래 띠 = 그때 방향(보라 역방향 / 청록 정방향)
function comboTrend(v) {
    // 최근 8블록의 기울기(직선으로 맞춘 오르내림)로 본다: 8블록 사이 9%p 이상 오르면 오름, 내리면 내림.
    // 기울기가 없을 땐 그 8블록의 폭이 11%p 이하면 떨림(제자리), 더 크면 출렁(방향 없이 크게 흔들림).
    const w = v.slice(-8); const n = w.length; if (n < 4) return ['flat', '…'];
    const mx = (n - 1) / 2; const my = w.reduce((a, b) => a + b, 0) / n;
    let num = 0; let den = 0;
    w.forEach((y, i) => { num += (i - mx) * (y - my); den += (i - mx) * (i - mx); });
    const move = (den ? num / den : 0) * (n - 1);
    const rng = Math.max(...w) - Math.min(...w);
    if (move >= 0.09) return ['up', '↗오름'];
    if (move <= -0.09) return ['down', '↘내림'];
    if (rng <= 0.11) return ['flat', '≈떨림'];
    return ['mix', '～출렁'];
}
function renderComboGraph(el, state) {
    const md = state.prediction?.ox_panels?.mood || {};
    let h = (md.combo_hist || []).filter((x) => x && x[1] != null).map((x) => x.slice());
    // [2027-01-01 20:16 사용자 "그래프 시그널은 상단에 있는 조합 값이 나와야 하는 거야"] 맨 끝 점(지금)은 항상 상단 '조합 NN%' 와 같은 값(mood.combo_w)으로 맞춘다.
    //   기록은 블록마다 한 번 찍히므로 결과가 막 나온 직후엔 한 박자 늦을 수 있다 → 진행 중 블록이 이미 있으면 그 값을 바꾸고, 없으면 지금 값을 한 점 더 붙인다.
    const nowCw = md.combo_w; const nextG = Number(state.prediction?.next?.gameID) || 0;
    if (nowCw != null) {
        const last = h[h.length - 1];
        const recvNow = state.prediction?.ox_panels?.receiver?.on ? 1 : 0;
        if (last && nextG && Number(last[0]) >= nextG) { last[1] = nowCw; if (md.combo_100r != null) last[2] = md.combo_100r; last[3] = recvNow; if (md.ana_w != null) last[6] = md.ana_w; }
        else h.push([nextG || (last ? Number(last[0]) + 1 : 0), nowCw, md.combo_100r ?? (last ? last[2] : null), recvNow, 0, 0, md.ana_w ?? (last ? last[6] : null)]);
    }
    h = h.slice(-30);
    // [2027-01-01 21:31 사용자 "채굴기가 바뀌면 그래프에 어디서 교체가 됐는지 표시가 되어야"] 다섯째 칸(1) = 그 블록에서 채굴기 교체 → 주황 세로선
    // [2027-01-01 23:44 사용자 "그래프도 갖고 온 분석기의 과거 내역으로 바뀌어야 방향 잡기가 좋을 텐데"] 여섯째 칸(1) = 교체 전 블록을 '지금 분석기였다면 보였을 값'으로 다시 계산한 점
    //   → 교체선 왼쪽은 새 분석기의 과거(점선), 오른쪽은 교체 뒤 실제로 찍힌 값(실선). 숫자·OX 판과 같은 기준이 된다.
    let bEnd = -1; h.forEach((r, i) => { if (r[5]) bEnd = i; });
    if (bEnd >= 0 && bEnd < h.length - 1) h[bEnd + 1][4] = 1;   // 교체 직후(기록에 새 묶음이 아직 없을 때)에도 경계에 교체선
    const swAt = h.map((r, i) => (r[4] ? i : -1)).filter((i) => i > 0);
    const key = h.length ? `${h[h.length - 1][0]}:${h[h.length - 1][1]}:${h[h.length - 1][3]}:${h.length}:${h.length ? h[h.length - 1][6] : ''}:${swAt.join(',')}:${bEnd}:${bEnd >= 0 ? h[bEnd][1] : ''}` : 'none';
    if (el.dataset.k === key) return;
    el.dataset.k = key;
    if (h.length < 2) { el.className = 'm-combo-graph none'; el.innerHTML = '<small class="mcg-wait">조합 그래프<br>모으는 중</small>'; return; }
    const LO = 0.20; const HI = 0.80; const W = 100; const H = 60; const PAD = 5;
    const y = (r) => H - PAD - ((Math.min(HI, Math.max(LO, r)) - LO) / (HI - LO)) * (H - PAD * 2);
    const x = (i) => (h.length === 1 ? W : (i / (h.length - 1)) * W);
    const vals = h.map((r) => r[1]);
    const pt = (r, i) => `${x(i).toFixed(1)},${y(r[1]).toFixed(1)}`;
    const line = h.map((r, i) => (i >= bEnd ? pt(r, i) : '')).filter(Boolean).join(' ');                 // 교체 뒤(실제 기록) — 이어지게 교체 전 마지막 점부터
    const backLine = bEnd >= 1 ? h.map((r, i) => (i <= bEnd ? pt(r, i) : '')).filter(Boolean).join(' ') : '';   // 교체 전 = 새 분석기의 과거
    const avg = h.filter((r) => r[2] != null).length === h.length ? h.map((r, i) => `${x(i).toFixed(1)},${y(r[2]).toFixed(1)}`).join(' ') : '';
    // [2027-01-02 15:44 사용자 "그래프에 전체 퍼센트도 라인으로 넣어줘봐"] 분홍 가는 선 = 전체(채굴기 전부) % — 시그널 옆 '전체' 숫자와 같은 값. 값이 없는 블록은 건너뛰고 잇는다.
    const allLine = h.map((r, i) => (r[6] != null ? `${x(i).toFixed(1)},${y(r[6]).toFixed(1)}` : '')).filter(Boolean).join(' ');
    const [cls, word] = comboTrend(vals);
    const now = vals[vals.length - 1];
    const dirs = h.map((r) => `<i class="${r[3] ? 'r' : 'n'}"></i>`).join('');
    el.className = `m-combo-graph ${cls}`;
    el.innerHTML = `<b class="mcg-v">${Math.round(now * 100)}%</b><em class="mcg-s">${word}</em>`
        + `<svg viewBox="0 0 ${W} ${H}" preserveAspectRatio="none" aria-hidden="true">`
        + `<line class="mcg-mid" x1="0" x2="${W}" y1="${y(0.5).toFixed(1)}" y2="${y(0.5).toFixed(1)}"/>`
        + (avg ? `<polyline class="mcg-avg" points="${avg}"/>` : '')
        + (allLine.includes(' ') ? `<polyline class="mcg-all" points="${allLine}"/>` : '')
        + swAt.map((i) => `<line class="mcg-sw" x1="${x(i).toFixed(1)}" x2="${x(i).toFixed(1)}" y1="0" y2="${H}"/>`).join('')
        + (backLine ? `<polyline class="mcg-line mcg-back" points="${backLine}"/>` : '')
        + (line.includes(' ') ? `<polyline class="mcg-line" points="${line}"/>` : '') + `</svg>`
        + swAt.map((i) => `<u class="mcg-swm" style="left:calc((100% - 7px) * ${(x(i) / W).toFixed(3)})">교체</u>`).join('')
        + `<i class="mcg-dot" style="top:calc(12px + (100% - 18px) * ${(y(now) / H).toFixed(3)})"></i>`
        + `<div class="mcg-dir">${dirs}</div>`;
    el.title = `조합 % 최근 ${h.length}블록 (왼쪽 예전 → 오른쪽 지금) · 점선 50% · 흐린 선 100블록 평균 · 아래 띠: 보라 역방향 / 청록 정방향 · 주황 세로선: 채굴기 교체 (왼쪽 점선 = 새 분석기였다면 보였을 과거)${swAt.length ? ` (${swAt.length}번)` : ''}`;
}
function renderMoodMini(state) {
    const el = document.getElementById('m-mood-mini');
    if (!el) return;
    const md = state.prediction?.ox_panels?.mood || {};
    // [사용자 요청] 조합 화살표 = 실제 리시버 전환 기준(화살표 기준 %)과 똑같이
    const ap = (state.prediction?.ox_panels?.rules || []).find((r) => r.key === 'arrow_pct');
    const th = ap && ap.value ? ap.value / 100 : 0.05;
    el.innerHTML = moodIcon('전체', md.ana_w ?? null, md.ana_100r ?? null) + moodIcon('조합', md.combo_w ?? null, md.combo_100r ?? null, th);
}
// 기록 탭 맨 위: 분석기 교체 기록 (얼마나 썼는지 · 그동안 결과 · 사망)
function renderRepickLog(state) {
    const el = document.getElementById('m-repick');
    const lg = state.prediction?.ox_panels?.repick_log;
    if (!el || !lg) return;
    const rows = lg.rows || [];
    const avg = lg.avg || {};
    const mins = (m) => (m == null ? '-' : m >= 60 ? `${Math.floor(m / 60)}시간 ${Math.round(m % 60)}분` : `${Math.round(m)}분`);
    const hm = (t) => (t ? new Date(t * 1000 + 9 * 3600 * 1000).toISOString().slice(11, 16) : '-');
    const MODE_NAME = { normal: '정상', lose: '연패', pong: '퐁당' };
    const avgTxt = ['normal', 'lose', 'pong'].filter((k) => avg[k]).map((k) => {
        const a = avg[k];
        // 시안 배치: 정상/연패 평균을 카드 2개로
        return `<div class="rp-avg ${k}"><small>${MODE_NAME[k]} 조합 평균</small><b>${mins(a.minutes)} · ${Math.round(a.rounds)}판</b>`
            + `<em>${a.first_dead_rounds ? `첫 사망 ${Math.round(a.first_dead_rounds)}판째 · ` : ''}${a.n}번</em></div>`;
    }).join('');
    const body = rows.map((r) => {
        const s = (r.mode === 'lose' || r.mode === 'pong' ? r.recv : r.shown) || {};
        const rate = s.bets ? `${s.wins}승${s.bets - s.wins}패 · 최장 ${s.max_lose}연패` : '픽 없음';
        return `<tr class="${r.end_at ? '' : 'now'}"><td>${hm(r.start_at)}${r.end_at ? '' : ' <i>사용 중</i>'}</td>`
            + `<td><span class="rp-mode ${r.mode}">${MODE_NAME[r.mode] || '정상'}</span></td>`
            + `<td>${mins(r.minutes)}<small>${r.rounds || 0}판</small></td>`
            + `<td>${rate}</td><td>사망 ${r.dead_max || 0}${r.first_dead_round ? `<small>${r.first_dead_round}판째 첫 사망</small>` : ''}</td></tr>`;
    }).join('');
    el.innerHTML = '<h3><span class="h-en rp-en">REPICK LOG</span> 분석기 교체 기록 <small>교체할 때마다 자동 기록</small></h3>'
        + (avgTxt ? `<div class="rp-avgs">${avgTxt}</div>` : '')
        + (rows.length ? `<table class="rp-table"><thead><tr><th>시작</th><th>종류</th><th>쓴 시간</th><th>결과</th><th>사망</th></tr></thead><tbody>${body}</tbody></table>`
            : '<p class="muted">다음 교체부터 쌓여요</p>');
}
// 분석기가 바뀌면 팝업 (확인 누를 때까지). 처음 연 폰은 15분 안에 바뀐 것만 띄움
const REPICK_ACK = 'm-repick-ack';
function checkRepickPopup(state) {
    const ox = state.prediction?.ox_panels;
    const since = ox?.daily_since;
    if (!ox || !since) return;
    let ack = null;
    try { ack = localStorage.getItem(REPICK_ACK); } catch (e) { ack = null; }
    if (ack === String(since) || document.getElementById('m-repick-pop')) return;
    const row = (ox.repick_log?.rows || [])[0];
    const fresh = row && row.since === since && row.start_at && Date.now() / 1000 - row.start_at < 15 * 60;
    if (!ack && !fresh) {   // 처음 연 폰: 오래전 교체는 알리지 않고 기억만
        try { localStorage.setItem(REPICK_ACK, String(since)); } catch (e) { /* 무시 */ }
        return;
    }
    const lose = ox.daily_mode === 'lose' || ox.daily_mode === 'pong';
    const pongM = ox.daily_mode === 'pong';
    const labels = (ox.daily_meta || []).map((m, i) => `<li><b>${String(i + 1).padStart(2, '0')}</b>${m.label || ''}</li>`).join('');
    // [사용자 규칙] 분석기 종류마다 어떻게 설정하라고 팝업에 안내
    const mode = ox.daily_mode || 'normal';
    const wantRecv = mode !== 'normal';
    const recvOn = !!ox.receiver?.on;
    const SET = {
        normal: ['리시버 <b>OFF</b> (정상 종합대로 걸기)', '교체 직후 쉼 없음 · 바로 픽', '승률감지: 쓰면 ON (조합 45% 이하면 멈춤)'],
        lose: ['리시버 <b>ON</b> (연패 조합의 반대로 걸기)', '교체 직후 10번은 자동으로 쉼', '긴 퐁당(4장 번갈아)은 자동으로 쉼'],
        pong: ['리시버 <b>ON</b> (퐁당 조합의 반대로 걸기)', '퐁당(3장 번갈아)일 때만 픽 · 아니면 쉼', '교체 직후 쉼 없음'],
    }[mode] || [];
    const common = ['구간쉼: 쉬는 구간 자동으로 쉬려면 ON', "메뉴 설정 '이만큼 따면 멈춤' 150,000 확인"];
    const reco = ox.repick_reco && ox.repick_reco.kind === mode ? ox.repick_reco : null;
    const recoHtml = reco ? `<div class="m-pop-reco"><b>추천 이유: ${reco.why}</b>${(reco.reasons || []).map((r) => `<span>${r}</span>`).join('')}`
        + `${reco.chop ? '<em>⚠️ 지금은 쉬는 구간이에요. 바로 걸지 말고 잠깐 쉬세요</em>' : ''}</div>` : '';
    const setHtml = `<div class="m-pop-set"><p>이렇게 설정하세요</p><ul>${SET.concat(common).map((x) => `<li>${x}</li>`).join('')}</ul>`
        + `<p class="m-pop-recv ${recvOn === wantRecv ? 'ok' : 'bad'}">지금 리시버 ${recvOn ? 'ON' : 'OFF'} ${recvOn === wantRecv ? '✅ 맞음' : '⚠️ 바꿔야 함'}</p>`
        + (recvOn === wantRecv ? '' : `<button type="button" class="m-pop-fix">리시버 ${wantRecv ? 'ON' : 'OFF'}으로 맞추기</button>`)
        + '</div>';
    // [사용자 규칙] 옵션도 상황 보고 추천: 자동 교체면 이미 바꾼 것, 버튼 교체면 추천 + '이렇게 셋팅' 버튼
    const optRow = (c) => `<li><b>${c.label}</b> → ${c.text}<small>${c.why || ''}</small></li>`;
    const autoOpts = reco && reco.auto ? (reco.options || []) : null;
    const optHtml = autoOpts
        ? `<div class="m-pop-opt"><p>옵션 ${autoOpts.length ? '자동으로 바꿈' : '그대로 (바꿀 것 없음)'}</p>${autoOpts.length ? `<ul>${autoOpts.map(optRow).join('')}</ul>` : ''}</div>`
        : '<div class="m-pop-opt" data-opt-load><p>추천 옵션 계산 중…</p></div>';
    const pop = document.createElement('div');
    pop.id = 'm-repick-pop';
    pop.className = 'm-pop';
    pop.setAttribute('role', 'dialog');
    pop.setAttribute('aria-label', '분석기 교체 알림');
    pop.innerHTML = `<div class="m-pop-box ${pongM ? 'lose pong' : lose ? 'lose' : ''}">`
        + `<p class="m-pop-k">${pongM ? 'REPICK · 퐁당 조합' : lose ? 'REPICK · 연패 조합' : 'REPICK · 정상 조합'}</p>`
        + `<h4>${reco && reco.auto ? '분석기가 자동으로 바뀌었어요' : '분석기가 바뀌었어요'}</h4>`
        + `<p class="m-pop-s">${String(since).slice(-3)}회차부터 새 조합${pongM ? ' · 리시버 ON · 퐁당일 때만 픽' : lose ? ' · 리시버 ON으로 쓰세요' : ''}</p>`
        + recoHtml + setHtml + optHtml
        + `<details class="m-pop-list"><summary>새 조합 5개 보기</summary><ol>${labels}</ol></details>`
        + '<button type="button" class="m-pop-ok">확인</button></div>';
    const optBox = pop.querySelector('[data-opt-load]');
    if (optBox) {
        fetch('/api/option-reco', { cache: 'no-store' }).then((r) => r.json()).then((d) => {
            const ch = (d && d.changes) || [];
            if (!ch.length) { optBox.innerHTML = '<p>옵션은 지금 그대로 두면 돼요 ✅</p>'; return; }
            optBox.innerHTML = `<p>이렇게 바꾸는 걸 추천해요</p><ul>${ch.map(optRow).join('')}</ul>`
                + '<button type="button" class="m-pop-optset">이렇게 셋팅</button>';
            const btn = optBox.querySelector('.m-pop-optset');
            btn.addEventListener('click', async () => {
                btn.disabled = true; btn.textContent = '…';
                try {
                    const r = await fetch('/api/option-reco/apply', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: '{}' });
                    const j = await r.json();
                    btn.remove();
                    optBox.insertAdjacentHTML('beforeend', `<p class="ok">✅ ${(j.done || []).length}개 바꿨어요</p>`);
                    await pollPick();
                } catch (e) { btn.disabled = false; btn.textContent = '다시 눌러 주세요'; }
            });
        }).catch(() => { optBox.innerHTML = '<p>추천 옵션을 못 불러왔어요</p>'; });
    }
    const fix = pop.querySelector('.m-pop-fix');
    if (fix) fix.addEventListener('click', async () => {
        fix.disabled = true; fix.textContent = '…';
        try {
            await fetch('/api/receiver', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ on: wantRecv }) });
            await pollPick();
            const st = pop.querySelector('.m-pop-recv');
            if (st) { st.className = 'm-pop-recv ok'; st.textContent = `지금 리시버 ${wantRecv ? 'ON' : 'OFF'} ✅ 맞음`; }
            fix.remove();
        } catch (e) { fix.disabled = false; fix.textContent = '다시 눌러 주세요'; }
    });
    pop.querySelector('.m-pop-ok').addEventListener('click', () => {
        try { localStorage.setItem(REPICK_ACK, String(since)); } catch (e) { /* 무시 */ }
        pop.remove();
    });
    document.body.appendChild(pop);
    try { if (navigator.vibrate) navigator.vibrate([120, 60, 120]); } catch (e) { /* 무시 */ }
    // [사용자 규칙] 자동 교체면 5초 보여 주고 저절로 닫힘 (리시버도 서버가 이미 추천대로 맞춤)
    if (reco && reco.auto) {
        const okBtn = pop.querySelector('.m-pop-ok');
        let left = 5;
        const tick = () => {
            if (!pop.isConnected) return;
            if (left <= 0) {
                try { localStorage.setItem(REPICK_ACK, String(since)); } catch (e) { /* 무시 */ }
                pop.remove();
                return;
            }
            if (okBtn) okBtn.textContent = `확인 (${left}초 뒤 닫힘)`;
            left -= 1;
            setTimeout(tick, 1000);
        };
        tick();
    }
}
function renderMood(state) {
    checkRepickPopup(state);
    renderRepickLog(state);
    renderMoodMini(state);
    const el = document.getElementById('m-mood');
    if (!el) return;
    const ox = state.prediction?.ox_panels;
    if (!ox) { el.innerHTML = ''; return; }
    // 더 빨리 반응하게: 최근 20판을 100판과 비교 (5%p 넘게 차이 나면 화살표)
    const md = ox.mood || {};
    const a20 = md.ana_w ?? md.ana20?.rate ?? null; const a100 = md.ana_100r ?? md.ana100?.rate ?? null;
    // 오늘조합: 판당 1표 · 최근 20판 가중(서버 mood.combo_w). 예전 방식(조합마다 따로 셈)은 널뛰어서 바꿈
    const d20 = md.combo_w ?? null; const d100 = md.combo_100r ?? null;
    // 종합: 최근 10번 건 판
    const mixBets = (ox.history?.daily_mix?.cells || []).filter((x) => x === 'O' || x === 'X').slice(-10);
    const mw = mixBets.filter((x) => x === 'O').length; const ml = mixBets.length - mw;
    const mr = mixBets.length ? mw / mixBets.length : null;
    const mixCls = mr == null ? '' : mr <= 0.3 ? 'mm-down' : mr >= 0.6 ? 'mm-up' : '';
    // 판 흐름: 최근 20장(조커 뺌) — 퐁당과 긴 줄이 섞이면 '들쭉날쭉'
    const cols = (state.results || []).filter((c) => !c.joker && (c.color === 'RED' || c.color === 'BLACK')).slice(0, 20).map((c) => c.color);
    const runs = []; let cur = 1;
    for (let i = 1; i < cols.length; i += 1) { if (cols[i] === cols[i - 1]) cur += 1; else { runs.push(cur); cur = 1; } }
    if (cols.length) runs.push(cur);
    const pong = runs.length ? runs.filter((r) => r === 1).length / runs.length : 0;
    const longs = runs.filter((r) => r >= 4).length;
    let flow = '보통';
    if (longs >= 1 && pong >= 0.4) flow = '<b class="mm-warn">들쭉날쭉</b>';
    else if (pong >= 0.55) flow = '<b class="mm-warn">퐁당多</b>';
    else if (longs >= 2) flow = '<b class="mm-warn">긴줄多</b>';
    const down = d20 != null && d100 != null && d20 - d100 <= -0.05;
    const swap = (down && mr != null && mr <= 0.4) || (mr != null && mixBets.length >= 6 && mr <= 0.3);
    // 시안 배치: 4칸 타일 (분석기 · 오늘조합 · 종합 10번 · 판흐름)
    const tone = (r) => (r == null ? '' : r <= 0.45 ? 'bad' : r >= 0.55 ? 'good' : '');
    const flowWord = flow.replace(/<[^>]+>/g, '');
    const tile = (k, v, sub, cls) => `<div class="mm-tile ${cls || ''}"><small>${k}</small><b>${v}</b><em>${sub}</em></div>`;
    const swapHtml = !ox.receiver?.on && (ox.daily_retired || []).length >= 3
        ? `<span class="mm-swap mm-must">교체하세요 (사망 ${(ox.daily_retired || []).length}개)</span>`
        : (swap ? '<span class="mm-swap">교체 고려</span>' : '');
    el.innerHTML = '<div class="mm-tiles">'
        + tile('분석기', `${pct(a20)}${moodArrow(a20, a100)}`, `100판 ${pct(a100)}`, tone(a20))
        + tile('오늘조합', `${pct(d20)}${moodArrow(d20, d100)}`, `100판 ${pct(d100)}`, tone(d20))
        + tile('종합 10번', `${mw}-${ml}`, `지금 ${nowShort(ox.history?.daily_mix?.cells) || '-'}`, mixCls === 'mm-up' ? 'good' : mixCls === 'mm-down' ? 'bad' : '')
        + tile('판흐름', flowWord, `퐁당 ${Math.round(pong * 100)}% · 긴줄 ${longs}`, flowWord === '보통' ? '' : 'warn')
        + '</div>'
        + (swapHtml ? `<div class="mm-swaps">${swapHtml}</div>` : '');
}

// 리시버: 종합 칸 옆 켜기/끄기 버튼 + 상태
let recvBusy = false;
function mirrorTopBet() {
    const src = document.getElementById('desk-now-card');
    const dst = document.querySelector('#m-top-ox .m-top-bet');
    if (!src || !dst) return;
    const cls = `m-top-bet ${src.className.replace('desk-now-card', '').trim()}`;
    if (dst.className !== cls) dst.className = cls;
    if (dst.innerHTML !== src.innerHTML) dst.innerHTML = src.innerHTML;
}
// 메뉴 카드가 바뀌는 즉시 고정바에도 반영 (결과 표시가 빨리 뜨도록)
try {
    const _src = document.getElementById('desk-now-card');
    if (_src) new MutationObserver(mirrorTopBet).observe(_src, { attributes: true, childList: true, subtree: true, characterData: true });
} catch (e) { /* 무시 */ }
function renderRecv(state) {
    const box = document.getElementById('m-top-ox');
    const rv = state.prediction?.ox_panels?.receiver || {};
    if (!box) return;
    box.classList.toggle('recv-on', !!rv.on);
    // [사용자 요청] 지금 픽이 리시버 픽이면 지금 색(분홍·보라), 정상 픽이면 노란 테두리
    //   (모양 전환·연패 리시버 고정까지 반영된 '이번 판' 기준)
    const pr = state.prediction?.ox_panels?.pick_recv;
    const recvNow = pr !== undefined && pr !== null ? !!pr : !!rv.on;
    box.classList.toggle('pick-recv', recvNow);
    box.classList.toggle('pick-normal', !recvNow);
    const label = box.querySelector('.oxp-label');
    if (!label) return;
    let btn = label.querySelector('.m-recv-btn');
    if (!btn) {
        btn = document.createElement('button');
        btn.type = 'button';
        btn.className = 'm-recv-btn';
        btn.addEventListener('click', async () => {
            if (recvBusy) return;
            recvBusy = true;
            const on = !btn.classList.contains('on');
            btn.textContent = '…';
            try {
                await fetch('/api/receiver', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ on }) });
                await pollPick();
            } catch (e) { /* 다음 갱신 때 맞춰짐 */ }
            recvBusy = false;
        });
        label.prepend(btn);
    }
    // 연패·퐁당 분석기: 버튼 = 실제로 리시버가 걸리는지 (리시버 고정 포함). 누르면 고정까지 같이 꺼짐/켜짐
    const _md = state.prediction?.ox_panels?.daily_mode;
    const _lf = (state.prediction?.ox_panels?.rules || []).find((r) => r.key === 'r_lose_recv');
    const _fixed = (_md === 'lose' || _md === 'pong') && !!_lf?.on;
    const _rOn = _fixed || !!rv.on;
    btn.classList.toggle('on', _rOn);
    btn.textContent = _fixed ? '리시버 고정' : (rv.on ? '리시버 ON' : '리시버 OFF');
    // 자동 리시버 버튼: 평소엔 '자동' 켜기/끄기, 자동으로 픽 OFF 된 뒤엔 빨간 '교체완료'
    let ab = label.querySelector('.m-auto-btn');
    if (!ab) {
        ab = document.createElement('button');
        ab.type = 'button';
        ab.className = 'm-auto-btn';
        ab.addEventListener('click', async () => {
            if (recvBusy) return;
            recvBusy = true;
            const release = ab.classList.contains('release');
            const on = !ab.classList.contains('on');
            ab.textContent = '…';
            try {
                await fetch(release ? '/api/receiver/release' : '/api/receiver/auto', {
                    method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ on }),
                });
                await pollPick();
            } catch (e) { /* 다음 갱신 때 맞춰짐 */ }
            recvBusy = false;
        });
        btn.after(ab);
    }
    ab.classList.toggle('release', !!rv.pickoff);
    ab.classList.toggle('on', !rv.pickoff && !!rv.auto);
    ab.textContent = rv.pickoff ? '교체완료' : (rv.auto ? '자동 ON' : '자동 OFF');
    // 연패 조합 모드(리시버용)면 작은 표시
    let tag = label.querySelector('.m-mode-tag');
    const dmode = state.prediction?.ox_panels?.daily_mode;
    const loseMode = dmode === 'lose' || dmode === 'pong';
    if (loseMode && !tag) { tag = document.createElement('span'); tag.className = 'm-mode-tag'; ab.after(tag); }
    if (tag) tag.textContent = dmode === 'pong' ? '퐁당 조합' : '연패 조합';
    if (!loseMode && tag) tag.remove();
    // 승률감지 버튼 + 픽 칸 아래 지금 상황 한 줄
    let sb = label.querySelector('.m-sentry-btn');
    if (!sb) {
        sb = document.createElement('button');
        sb.type = 'button';
        sb.className = 'm-sentry-btn';
        sb.addEventListener('click', async () => {
            if (recvBusy) return;
            recvBusy = true;
            const on = !sb.classList.contains('on');
            sb.textContent = '…';
            try {
                await fetch('/api/sentry', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ on }) });
                await pollPick();
            } catch (e) { /* 다음 갱신 때 맞춰짐 */ }
            recvBusy = false;
        });
        label.appendChild(sb);
    }
    const se = state.prediction?.ox_panels?.sentry || {};
    sb.classList.toggle('on', !!se.on);
    sb.classList.toggle('stop', !!se.on && se.state === 'stop');
    sb.classList.toggle('finish', !!se.on && se.state === 'finish');
    sb.textContent = se.on ? '승률감지 ON' : '승률감지 OFF';
    renderRepickNow(state);
    renderRules(state);
    renderManual(state);
    // 메뉴>설정의 승률감지 기준 칸 (입력 중이면 안 덮어씀)
    [['sentry-recv', se.recv_stop ?? 55], ['sentry-norm', se.norm_stop ?? 45]].forEach(([id, v]) => {
        const el = document.getElementById(id);
        if (el && document.activeElement !== el && !el.dataset.sending) el.value = String(v);
    });
    // [사용자 요청] 고정바 오른쪽 버튼 = 조합 화살표 전환 켜기/끄기 (예전 조합전환 자리 · 조합전환은 설정에서)
    let fb = label.querySelector('.m-flip-btn');
    if (!fb) {
        fb = document.createElement('button');
        fb.type = 'button';
        fb.className = 'm-flip-btn';
        fb.addEventListener('click', async () => {
            if (recvBusy) return;
            recvBusy = true;
            const on = !fb.classList.contains('on');
            fb.textContent = '…';
            try {
                await fetch('/api/rules', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ rules: { r_arrow: on } }) });
                await pollPick();
            } catch (e) { /* 다음 갱신 때 맞춰짐 */ }
            recvBusy = false;
        });
        label.appendChild(fb);
    }
    const fr = (state.prediction?.ox_panels?.rules || []).find((r) => r.key === 'r_arrow');
    // [2027-01-02 15:16 사용자 "시그널 옆에 말고 화살표 ON 위에 만들면 되겠네"] 그래프의 회색 선(조합 100블록 평균) 값과, 조합이 그 선보다 몇 %p 위·아래인지.
    //   사용자가 보는 법: 조합이 회색 선 아래에서 놀면 역방향, 뚫고 올라가면 정방향, 3%p 안으로 붙어 있으면 방향이 안 보임 → 청록(위) / 보라(아래) / 회색(붙음). 표시만 하고 신호는 안 바꾼다.
    let gg = label.querySelector('.m-gray-gap');
    if (!gg) { gg = document.createElement('span'); gg.className = 'm-gray-gap'; label.appendChild(gg); }
    const _mdG = state.prediction?.ox_panels?.mood || {};
    if (_mdG.combo_w == null || _mdG.combo_100r == null) { gg.hidden = true; } else {
        const _gd = Math.round((_mdG.combo_w - _mdG.combo_100r) * 100);
        const _gh = `회색선 ${Math.round(_mdG.combo_100r * 100)}% <b>${_gd > 0 ? '+' : ''}${_gd}</b>`;
        gg.hidden = false;
        gg.className = 'm-gray-gap ' + (_gd >= 3 ? 'up' : _gd <= -3 ? 'dn' : 'mid');
        gg.title = `조합 ${Math.round(_mdG.combo_w * 100)}% − 회색 선 ${Math.round(_mdG.combo_100r * 100)}% = ${_gd > 0 ? '+' : ''}${_gd}%p` + (_gd >= 3 ? ' · 회색 선 위' : _gd <= -3 ? ' · 회색 선 아래' : ' · 회색 선에 붙음');
        if (gg.innerHTML !== _gh) gg.innerHTML = _gh;
    }
    const ap = (state.prediction?.ox_panels?.rules || []).find((r) => r.key === 'arrow_pct');
    fb.classList.toggle('on', !!fr?.on);
    // [사용자 요청] 연패·퐁당 분석기일 땐 화살표가 안 도니까 흐리게 + 안내 (리시버는 리시버 버튼으로)
    const _mdA = state.prediction?.ox_panels?.daily_mode;
    const _idle = _mdA === 'lose' || _mdA === 'pong';
    fb.classList.toggle('idle', _idle);
    // [2027-01-01 22:28 사용자 "상단 고정에 화살표 ON 몇 프로 이렇게만 나오게 해. 그래프가 잘 안 보여"]
    //   버튼 글자는 '화살표 ON 15%' 만(21:15 에 붙였던 '+규칙'·누가 방향을 잡았는지 한 줄은 버튼을 넓혀 옆의 조합 그래프를 좁혔음).
    //   누가 방향을 잡았는지는 버튼 설명(title)과 시그널 아래 이유 글에 그대로 남는다.
    const pyoOn = !!(state.prediction?.ox_panels?.rules || []).find((r) => r.key === 'r_pyo')?.on;
    const pyo = state.prediction?.ox_panels?.pyo;
    const _base = fr?.on ? `화살표 ON ${ap?.value ?? 8}%` : '화살표 OFF';
    const _who = (fr?.on && pyoOn && pyo && !_idle) ? (pyo.man || pyo.hold_left > 0 ? `손으로 바꿈 · ${pyo.hold_left || 0}블록 유지` : pyo.by_rule ? '표마왕 규칙이 방향을 잡음' : '화살표 방향 그대로') : '';
    const _html = _idle ? `${_base}<small>${_mdA === 'lose' ? '연패' : '퐁당'}엔 리시버 버튼</small>` : _base;
    if (fb.innerHTML !== _html) fb.innerHTML = _html;
    fb.title = _idle ? '연패·퐁당 분석기에서는 화살표가 리시버를 바꾸지 않아요. 왼쪽 리시버 버튼으로 바꾸세요'
        : (pyoOn && fr?.on ? `표마왕 규칙 켜짐${_who ? ' · ' + _who : ''} · ` : '') + '조합 %가 평소(100판)보다 기준% 넘게 ↘면 리시버 ON, ↗면 OFF (정상 분석기)';
    // 연패/퐁당 조합 표시는 FINAL PICK 글씨에 붙임 (오른쪽 칸은 버튼용)
    box.classList.toggle('mode-lose', state.prediction?.ox_panels?.daily_mode === 'lose');
    box.classList.toggle('mode-pong', state.prediction?.ox_panels?.daily_mode === 'pong');
    // 쉬는 구간 자동 쉼 버튼 (FINAL PICK 오른쪽)
    let cb = label.querySelector('.m-chop-btn');
    if (!cb) {
        cb = document.createElement('button');
        cb.type = 'button';
        cb.className = 'm-chop-btn';
        cb.addEventListener('click', async () => {
            if (recvBusy) return;
            recvBusy = true;
            const on = !cb.classList.contains('on');
            cb.textContent = '…';
            try {
                await fetch('/api/chop-rest', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ on }) });
                await pollPick();
            } catch (e) { /* 다음 갱신 때 맞춰짐 */ }
            recvBusy = false;
        });
        label.appendChild(cb);
    }
    const cr = state.prediction?.ox_panels?.chop_rest || {};
    cb.classList.toggle('on', !!cr.on);
    cb.classList.toggle('active', !!cr.on && !!cr.active);
    cb.textContent = cr.on ? (cr.active ? '쉬는 중' : '구간쉼 ON') : '구간쉼 OFF';
    // [2027-01-02 18:25 사용자 "그래프 버튼을 메인에 만들고 지금 내 규칙을 넣어서 진행을 해봐야겠는데"] 그래프 규칙 켜기/끄기 버튼 — 구간쉼 버튼 왼쪽, 같은 줄
    //   켜면 방향과 들어갈 자리를 조합 그래프의 세 선(조합·회색 선·전체)이 정한다(서버 옵션 r_graph). 화살표·표마왕 규칙은 그동안 쉰다.
    let r3 = label.querySelector('.m-row3');
    if (!r3) { r3 = document.createElement('span'); r3.className = 'm-row3'; label.appendChild(r3); }
    let gb = r3.querySelector('.m-graph-btn');
    if (!gb) {
        gb = document.createElement('button');
        gb.type = 'button';
        gb.className = 'm-graph-btn';
        gb.addEventListener('click', async () => {
            if (recvBusy) return;
            recvBusy = true;
            const on = !gb.classList.contains('on');
            gb.textContent = '…';
            try {
                await fetch('/api/rules', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ rules: { r_graph: on } }) });
                await pollPick();
            } catch (e) { /* 다음 갱신 때 맞춰짐 */ }
            recvBusy = false;
        });
        r3.appendChild(gb);
    }
    if (cb.parentElement !== r3) r3.appendChild(cb);      // 구간쉼 버튼을 같은 줄 묶음으로 옮김(그래프 버튼 오른쪽)
    const gOn = !!(state.prediction?.ox_panels?.rules || []).find((r) => r.key === 'r_graph')?.on;
    const gSt = state.prediction?.ox_panels?.graph;
    gb.classList.toggle('on', gOn);
    gb.classList.toggle('wait', gOn && !!gSt && !gSt.bet);
    const gTxt = gOn ? '그래프 ON' : '그래프 OFF';
    if (gb.textContent !== gTxt) gb.textContent = gTxt;
    gb.title = gOn ? (gSt ? (gSt.bet ? gSt.why : `안 들어감 · ${gSt.rest || ''}`) : '그래프 규칙 켜짐 (정상 분석기일 때만 작동)') : '그래프 규칙: 조합이 회색 선 위면 정방향·아래면 역방향, 선을 넘으면 확인 뒤 들어감';
    fb.classList.toggle('byg', gOn && !_idle);          // 그래프 규칙이 방향을 잡는 동안 화살표 버튼은 흐리게
    // 고정바: FINAL PICK 바로 옆에 현재 배팅(회차·색·금액)과 결과(WIN/FAIL) — 메뉴의 현재 배팅 카드를 그대로 비춤
    let tb = label.querySelector('.m-top-bet');
    if (!tb) { tb = document.createElement('div'); tb.className = 'm-top-bet'; label.appendChild(tb); }
    mirrorTopBet();
    // [2027-01-01 사용자] 시그널·MY SIGNAL 오른쪽에 조합 % 그래프 — 올라가는 중인지 내려가는 중인지 떨고 있는지
    let cg = label.querySelector('.m-combo-graph');
    if (!cg) {
        cg = document.createElement('div'); cg.className = 'm-combo-graph'; label.appendChild(cg);
        // [2027-01-01 21:57 사용자] 그래프를 누르면 더 긴 기록의 큰 그래프 팝업 (채굴기를 바꿀지 말지 보려고)
        cg.addEventListener('click', (ev) => { ev.stopPropagation(); openComboPopup(); });
    }
    renderComboGraph(cg, state);
    let why = label.querySelector('.m-pick-why');
    if (!why) { why = document.createElement('span'); why.className = 'm-pick-why'; label.appendChild(why); }
    const whyText = (state.prediction?.ox_panels?.pick_why || '').replace(/(^|[\s·(])쉼(?=$|[\s·)])/g, '$1REST');
    // [사용자 요청] 복사 분석기(감시용 · 배팅엔 안 씀): 같은 길이 줄·덩어리 반복이 보이면 한 줄로 알려 줌
    const cw = state.prediction?.ox_panels?.copy_watch || {};
    const cwText = cw.pick ? `🔁 복사 ${cw.kind === 'same' ? `${cw.L}장 줄×${cw.k}` : '덩어리×2'} · 감시픽 ${cw.pick}` : '';
    why.textContent = whyText && cwText ? `${whyText} · ${cwText}` : (whyText || cwText);
    why.classList.toggle('copy-only', !whyText && !!cwText);
    let note = label.querySelector('.m-recv-note');
    if (!note) { note = document.createElement('span'); note.className = 'm-recv-note'; label.appendChild(note); }
    const warm = 0;   // 교체 직후 쉼은 픽 칸 아래 설명(m-pick-why)에 나옴
    // 조합% 자동 전환이 켜져 있으면 그 기준을 보여 줌 (자동 버튼은 이때 꺼져 있음)
    const rl = state.prediction?.ox_panels?.rules || [];
    const rv_ = (k) => rl.find((r) => r.key === k);
    const flipOn = !!rv_('r_flip')?.on;
    const lm = state.prediction?.ox_panels?.line_mode || {};
    const fs = state.prediction?.ox_panels?.flip_shake;
    const shakeTxt = fs ? ` · 흔들림 ${fs.count}번/${fs.n}판${fs.left > 0 ? ` · REST ${fs.left}판 남음` : (fs.count >= fs.k ? ' ⚠️' : '')}` : '';
    const flipTxt = flipOn ? (lm.on ? `조합전환 · ${lm.why} → 정상` : `조합% 자동 전환 · ${rv_('flip_on')?.value ?? 45}%↓ ON · ${rv_('flip_off')?.value ?? 52}%↑ OFF`) + shakeTxt : '';
    note.textContent = rv.pickoff ? ''
        : flipTxt || (rv.stage === 'change' ? '변경 조건'
            : rv.on && rv.normal_recovering ? '정상 흐름 회복 중' : (!rv.on && rv.suggest_on ? '리시버 고려' : ''));
    note.className = `m-recv-note ${rv.pickoff ? 'bad' : warm > 0 ? 'warn' : rv.on ? 'good' : 'warn'}`;
}

// 종합 규칙 설명은 고정바가 아니라 본문(분석·메뉴 버튼 위)에 작게
function renderMixRule(state) {
    const el = document.getElementById('m-mix-rule');
    const ox = state.prediction?.ox_panels || {};
    // 리시버 ON 이면 정상 종합 규칙(2:1 쉼 등)이 아니라 리시버 규칙을 보여 준다
    if (ox.receiver?.on) {
        if (el) el.textContent = '리시버 규칙: 5개 조합 전부(사망·2연패 포함) 다수결의 반대 · 동점만 쉼 · 긴 퐁당(4장 번갈아)은 쉼';
        return;
    }
    const lab = ox.labels?.daily_mix;
    if (el) el.textContent = lab ? `종합 규칙: ${lab.replace(/^(\[[^\]]*\] )?오늘 \d+조합 종합 \(/, '').replace(/\)$/, '')}` : '';
}

// 예측이 이미 결과가 나온 회차를 가리키면(새 예측 도착 전) 낡은 픽
function isStale(state) {
    const g = Number(state.prediction?.next?.gameID);
    const latest = Number(state.latest_round);
    return !g || (Number.isFinite(latest) && g <= latest);
}

subscribe((state) => {
    renderRound(state);
    if (state.results !== lastResultsRef) {
        lastResultsRef = state.results;
        renderColorStrip(state);
        renderMatchStrip(state);
        renderLast15(state);
        renderOxList(state, 'ox-mobile', OX_KEYS, isStale(state));
        renderTopPicks(state, isStale(state));
        renderOxList(state, 'm-top-ox', ['daily_mix'], isStale(state), 'merged');   // 정상·리시버 한 줄 (리시버 칸 = 보라 테두리)
        { const rb = document.getElementById('m-top-recv'); if (rb) rb.innerHTML = ''; }
        renderRecv(state);
        renderMixRule(state);
        renderMood(state);
    }
    if (state.prediction !== lastPredictionRef) {
        lastPredictionRef = state.prediction;
        renderMiniTop(state);
        renderOxList(state, 'ox-mobile', OX_KEYS, isStale(state));
        renderTopPicks(state, isStale(state));
        renderOxList(state, 'm-top-ox', ['daily_mix'], isStale(state), 'merged');   // 정상·리시버 한 줄 (리시버 칸 = 보라 테두리)
        { const rb = document.getElementById('m-top-recv'); if (rb) rb.innerHTML = ''; }
        renderRecv(state);
        renderMixRule(state);
        renderMood(state);
    }
    fitTopbar();
});

renderConnection('connecting');
initTopToggle();
// 소켓 알림을 놓쳐도 픽이 화면에 늦게 뜨지 않게: 2초마다 서버에 지금 픽을 물어 다르면 바로 바꾼다
// [2026-12-29 사용자: 모바일 느림] 전엔 2초마다 전체 상태(~380KB)를 받았다 → 이제 1KB짜리 /api/pick-lite 로 회차·픽만 확인하고, 달라졌을 때만 전체를 받는다
let pollBusy = false;
async function pollPick() {
    if (pollBusy) return;
    pollBusy = true;
    try {
        const res = await fetch('/api/pick-lite', { cache: 'no-store' });
        if (!res.ok) return;
        const q = await res.json();
        const cur = getState().prediction;
        const sameRound = q.next_gid === cur?.next?.gameID;
        const samePick = JSON.stringify(q.current || {}) === JSON.stringify(cur?.ox_panels?.current || {});
        const sameResult = q.latest_round === getState().latest_round;
        if (sameRound && samePick && sameResult) return;
        const full = await fetch('/api/state?lite=1', { cache: 'no-store' });
        if (!full.ok) return;
        const d = await full.json();
        const p = d.prediction;
        if (p) apply({ prediction: p, server_time: d.server_time });
        if (d.results && d.latest_round !== getState().latest_round) apply({ results: d.results, flow: d.flow, latest_round: d.latest_round, next_round: d.next_round });
    } catch (e) { /* 다음 번에 다시 */ }
    finally { pollBusy = false; }
}
setInterval(pollPick, 2000);
// 메뉴 > 설정 > ANALYZER: 분석기 교체 버튼 (두 번 눌러야 교체) + 지금 분석기·최근 흐름
const REPICK_NAME = { normal: '정상', lose: '연패', pong: '퐁당', auto: '추천대로' };
let repickArm = null;
let repickArmTimer = null;
document.querySelectorAll('[data-repick]').forEach((b) => b.addEventListener('click', async () => {
    const kind = b.dataset.repick;
    const msg = document.getElementById('m-repick-msg');
    if (repickArm !== kind) {
        repickArm = kind;
        document.querySelectorAll('[data-repick]').forEach((x) => x.classList.toggle('arm', x === b));
        if (msg) msg.textContent = kind === 'auto' ? '최근 흐름 보고 골라서 바꿀까요? 한 번 더 누르면 교체돼요.'
            : `${REPICK_NAME[kind]} 분석기로 바꿀까요? 한 번 더 누르면 교체돼요.`;
        clearTimeout(repickArmTimer);
        repickArmTimer = setTimeout(() => {
            repickArm = null;
            document.querySelectorAll('[data-repick]').forEach((x) => x.classList.remove('arm'));
            if (msg) msg.textContent = "한 번 누르면 '한 번 더', 두 번 누르면 바로 교체돼요.";
        }, 4000);
        return;
    }
    repickArm = null;
    clearTimeout(repickArmTimer);
    document.querySelectorAll('[data-repick]').forEach((x) => { x.classList.remove('arm'); x.disabled = true; });
    if (msg) msg.textContent = `${REPICK_NAME[kind]} 분석기로 고르는 중… (몇 초 걸려요)`;
    try {
        const res = await (await fetch('/api/repick', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ kind }) })).json();
        await pollPick();
        const k = res?.kind || kind;
        if (msg) msg.textContent = `${REPICK_NAME[k]} 분석기로 바꿨어요. 팝업의 설정대로 맞춰 주세요.`;
    } catch (e) {
        if (msg) msg.textContent = '교체 실패. 잠시 뒤 다시 눌러 주세요.';
    }
    document.querySelectorAll('[data-repick]').forEach((x) => { x.disabled = false; });
    loadRepickFlow();
}));
async function loadRepickFlow() {
    const el = document.getElementById('m-repick-flow');
    if (!el) return;
    try {
        const d = await (await fetch('/api/flow-report', { cache: 'no-store' })).json();
        const pct = (s) => (s && s.rate != null ? `${Math.round(s.rate * 100)}%` : '-');
        const b = (d.blocks || []).slice(0, 2);
        // [사용자 기준] 승률보다 긴 연패(4연패+)가 얼마나 자주 나오는지가 먼저
        const line = b.map((x, i) => `${i === 0 ? '최근 1시간' : '1시간 전'} 4연패+ 정상 ${x.normal?.lose4 ?? 0}번 · 리시버 ${x.recv?.lose4 ?? 0}번`).join(' / ');
        const l30 = d.last30 || {};
        el.textContent = `최근 흐름: ${line || '-'} / 최근 30번 최장 연패 정상 ${l30.normal?.max_lose ?? '-'} · 리시버 ${l30.recv?.max_lose ?? '-'} (승률 ${pct(l30.normal)}·${pct(l30.recv)})`;
    } catch (e) { el.textContent = '최근 흐름: 불러오지 못함'; }
}
document.querySelector('[data-desk-tab="setup"]')?.addEventListener('click', loadRepickFlow);
document.querySelectorAll('.m-tabs [data-m="desk"]').forEach((b) => b.addEventListener('click', loadRepickFlow));
function renderRepickNow(state) {
    const el = document.getElementById('m-repick-now');
    const ox = state.prediction?.ox_panels;
    if (!el || !ox) return;
    const row = (ox.repick_log?.rows || [])[0];
    const hm = (t) => (t ? new Date(t * 1000 + 9 * 3600 * 1000).toISOString().slice(11, 16) : '-');
    const mins = row ? Math.round((Date.now() / 1000 - (row.start_at || 0)) / 60) : null;
    const dead = (ox.daily_retired || []).length;
    el.textContent = `지금 분석기: ${REPICK_NAME[ox.daily_mode] || '정상'} · ${row ? `${hm(row.start_at)}부터 ${mins}분째` : '-'} · 사망 ${dead}개 · 리시버 ${ox.receiver?.on ? 'ON' : 'OFF'}`;
}
// 수동 모드 (메뉴): 켜면 자동 배팅 안 함 · 이번 회차 RED/BLACK 을 눌러야 그 색으로 걸림
let manualBusy = false;
document.getElementById('manual-toggle')?.addEventListener('click', async (e) => {
    if (manualBusy) return;
    manualBusy = true;
    const on = !e.currentTarget.classList.contains('on');
    e.currentTarget.textContent = '…';
    try {
        await fetch('/api/manual', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ on, from: 'mobile-menu-button' }) });
        await pollPick();
    } catch (err) { /* 다음 갱신 때 맞춰짐 */ }
    manualBusy = false;
});
// [사용자 요청] 수동은 급할 때 쓰니까: 누르는 즉시 표시 · 다른 색을 바로 다시 눌러도 됨(마지막 누른 것이 적용)
//   서버는 가벼운 판만 바로 보내고 화면은 실시간 연결로 갱신 (응답을 기다리지 않음)
let manualSeq = 0;
let manualHoldUntil = 0;
document.querySelectorAll('[data-manual]').forEach((b) => b.addEventListener('click', () => {
    const color = b.dataset.manual || null;
    const seq = ++manualSeq;
    manualHoldUntil = Date.now() + 4000;   // 서버 반영 전 잠깐은 화면에 누른 색 유지
    document.querySelectorAll('[data-manual]').forEach((x) => x.classList.toggle('sel', !!color && x.dataset.manual === color));
    try { if (navigator.vibrate) navigator.vibrate(30); } catch (e) { /* 무시 */ }
    fetch('/api/manual', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ color }), keepalive: true })
        .then(() => { if (seq === manualSeq) manualHoldUntil = 0; })
        .catch(() => { if (seq === manualSeq) manualHoldUntil = 0; });
}));
function renderManual(state) {
    const m = state.prediction?.ox_panels?.manual || {};
    const tg = document.getElementById('manual-toggle');
    const pad = document.getElementById('manual-pad');
    // [사용자 요청] 수동 모드가 켜져 있으면 고정바 픽 칸이 주황으로 깜빡깜빡 (모르게 켜져 있는 일 없게)
    document.getElementById('m-top-ox')?.classList.toggle('pick-manual', !!m.on);
    document.body.classList.toggle('manual-on', !!m.on);
    if (!tg || !pad) return;
    if (!manualBusy) {
        tg.classList.toggle('on', !!m.on);
        tg.textContent = m.on ? 'MANUAL ON · 자동 배팅 안 함' : 'MANUAL OFF';
    }
    pad.hidden = !m.on;
    if (!m.on) return;
    const amt = document.getElementById('desk-next')?.innerText?.replace(/\s+/g, ' ').trim() || '-';
    const info = document.getElementById('manual-info');
    if (info) info.textContent = `${m.gid ? String(m.gid).slice(-3) : '-'}회 · ${m.color ? `${m.color} 선택됨` : '아직 안 고름'} · 금액: ${amt}`;
    if (!manualBusy && Date.now() > manualHoldUntil) document.querySelectorAll('[data-manual]').forEach((x) => x.classList.toggle('sel', !!m.color && x.dataset.manual === m.color));
}
// 손익 '환전': 팝업에 금액을 적으면 환전으로 기록 → 손익에서 빼지 않음
// [사용자 규칙 2026-12-22] 입금·환전 기록: 날짜·시간(기본 = 버튼 누른 지금, 바꿀 수 있음)을 적으면 그 시각이 든 판 손익에 반영
function nowLocal() {
    const d = new Date(Date.now() + 9 * 3600 * 1000);   // 한국 시간
    return d.toISOString().slice(0, 16);
}
function kstLocal(sec) {
    return new Date(Number(sec) * 1000 + 9 * 3600 * 1000).toISOString().slice(0, 16);
}
// [사용자 요청 2026-12-24] 50만·100만 바로 넣기 버튼 · 적은 기록 고치기/지우기 (edit = 장부 한 줄)
function openCashPop(kind, edit = null) {
    if (document.getElementById('m-cash-pop')) return;
    let out = kind === 'out';
    const pop = document.createElement('div');
    pop.id = 'm-cash-pop';
    pop.className = 'm-pop';
    const title = () => (edit ? `${out ? '환전' : '입금'} 기록 고치기` : `얼마 ${out ? '환전' : '입금'}했나요?`);
    pop.innerHTML = `<div class="m-pop-box cash ${out ? '' : 'dep'}"><p class="m-pop-k">${out ? 'CASH OUT · 환전' : 'DEPOSIT · 입금'}</p><h4 class="cash-title">${title()}</h4>`
        + (edit ? '<div class="cash-kind"><button type="button" data-k="in">입금</button><button type="button" data-k="out">환전</button></div>' : '')
        + '<label class="cash-amt">금액<input id="cash-amt" type="text" inputmode="numeric" placeholder="예: 300,000"></label>'
        + '<div class="cash-quick"><button type="button" data-q="500000">50만원</button><button type="button" data-q="1000000">100만원</button></div>'
        + `<label class="cash-amt">날짜·시간<input id="cash-at" type="datetime-local" value="${edit ? kstLocal(edit.at) : nowLocal()}" max="${nowLocal()}"></label>`
        + `<p class="m-pop-s">${out ? '그 시간에 하던 판 손익에서 <b>마이너스로 치지 않아요</b>.' : '그 시간에 하던 판 손익에서 <b>번 돈으로 치지 않아요</b>.'} 판 사이 시간이면 손익과 상관없이 장부에만 남아요.</p>`
        + '<p id="cash-msg" class="cash-msg"></p>'
        + `<div class="cash-btns">${edit ? '<button type="button" class="cash-del">지우기</button>' : ''}<button type="button" class="cash-cancel">취소</button><button type="button" class="cash-ok">${edit ? '고쳐서 저장' : `${out ? '환전' : '입금'} 기록`}</button></div></div>`;
    document.body.appendChild(pop);
    const inp = pop.querySelector('#cash-amt');
    const at = pop.querySelector('#cash-at');
    const box = pop.querySelector('.m-pop-box');
    const okBtn = pop.querySelector('.cash-ok');
    const fmt = (n) => Math.floor(Number(n) || 0).toLocaleString('ko-KR');
    if (edit) inp.value = fmt(edit.amount);
    import('./money-input.js').then((m) => m.moneyInput(inp)).catch(() => {});
    pop.querySelectorAll('[data-q]').forEach((b) => b.addEventListener('click', () => { inp.value = fmt(b.dataset.q); inp.dispatchEvent(new Event('input', { bubbles: true })); }));
    const paintKind = () => {
        box.classList.toggle('dep', !out);
        pop.querySelector('.cash-title').textContent = title();
        pop.querySelectorAll('[data-k]').forEach((b) => b.classList.toggle('on', (b.dataset.k === 'out') === out));
    };
    pop.querySelectorAll('[data-k]').forEach((b) => b.addEventListener('click', () => { out = b.dataset.k === 'out'; paintKind(); }));
    paintKind();
    const done = (text) => {
        pop.querySelector('#cash-msg').textContent = text;
        try { window.dispatchEvent(new Event('cash-changed')); } catch (err) { /* 무시 */ }
        setTimeout(() => pop.remove(), 1600);
    };
    pop.querySelector('.cash-cancel').addEventListener('click', () => pop.remove());
    const del = pop.querySelector('.cash-del');
    if (del) {
        del.addEventListener('click', async () => {
            if (del.dataset.arm !== '1') { del.dataset.arm = '1'; del.textContent = '한 번 더 누르면 지움'; return; }
            del.disabled = true;
            try {
                const d = await (await fetch(`/api/cash-ledger/${encodeURIComponent(edit.id)}`, { method: 'DELETE' })).json();
                if (d.ok === false) { pop.querySelector('#cash-msg').textContent = d.error || '지우기 실패'; del.disabled = false; return; }
                done('기록을 지우고 판 손익에서도 되돌렸어요 ✅');
            } catch (err) { pop.querySelector('#cash-msg').textContent = '지우기 실패. 다시 눌러 주세요'; del.disabled = false; }
        });
    }
    okBtn.addEventListener('click', async () => {
        const name = out ? '환전' : '입금';
        const amount = Math.floor(Number(String(inp.value).replace(/[^\d]/g, '')) || 0);
        const msg = pop.querySelector('#cash-msg');
        if (!amount) { msg.textContent = '금액을 적어 주세요'; return; }
        okBtn.disabled = true; okBtn.textContent = '저장 중…';
        try {
            const url = edit ? `/api/cash-ledger/${encodeURIComponent(edit.id)}` : (out ? '/api/cashout' : '/api/deposit');
            const body = edit ? { kind: out ? 'out' : 'in', amount, at: at.value || '' } : { amount, at: at.value || '' };
            const d = await (await fetch(url, { method: edit ? 'PUT' : 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body) })).json();
            if (!d.ok) { msg.textContent = d.error || '저장 실패'; okBtn.disabled = false; okBtn.textContent = edit ? '고쳐서 저장' : `${name} 기록`; return; }
            done(edit ? `${name} ${amount.toLocaleString('ko-KR')}원으로 고쳤어요 ✅` : `${name} ${amount.toLocaleString('ko-KR')}원 기록 · ${d.text || ''} ✅`);
        } catch (err) { msg.textContent = '저장 실패. 다시 눌러 주세요'; okBtn.disabled = false; okBtn.textContent = edit ? '고쳐서 저장' : `${name} 기록`; }
    });
}
window.addEventListener('cash-edit', (e) => { const r = e.detail; if (r && r.id) openCashPop(r.kind, r); });
document.getElementById('cashout-open')?.addEventListener('click', () => openCashPop('out'));
document.getElementById('deposit-open')?.addEventListener('click', () => openCashPop('in'));
// 고정바 바로가기: 메뉴의 START/STOP NOW · STOP ON WIN · RESET 을 그대로 누름 (글자·숨김·켜짐 상태도 따라감)
document.querySelectorAll('.m-ctrl [data-proxy]').forEach((b) => {
    const src = document.getElementById(b.dataset.proxy);
    if (!src) return;
    const sync = () => {
        b.textContent = src.textContent;
        b.hidden = src.hidden;
        b.disabled = src.disabled;
        b.classList.toggle('on', src.classList.contains('on'));
        b.dataset.state = /STOP NOW|PAUSE/.test(src.textContent) ? 'run' : '';
    };
    sync();
    try { new MutationObserver(sync).observe(src, { attributes: true, childList: true, characterData: true, subtree: true }); } catch (e) { /* 무시 */ }
    b.addEventListener('click', () => {
        if (b.dataset.proxy === 'desk-reset') {
            // 초기화는 메뉴에서 저장 여부를 물어보므로 메뉴로 넘어가서 누름
            document.querySelector('.m-tabs [data-m="desk"]')?.click();
        }
        src.click();
    });
});
// 메뉴 > 규칙: 설정 화면 (settings-view.js)
function renderRules(state) { renderSettings(state); }
async function postRules(body) {
    try {
        await fetch('/api/rules', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body) });
    } catch (e) { /* 다음 갱신 때 맞춰짐 */ }
    await pollPick();
}
initSettings({ pollPick: () => pollPick() });
// [2027-01-02 19:21 사용자 "만들어줘"] 그래프 화면: 메인에서 오른쪽으로 밀면 나오는 한 화면(그래프·회색선과의 차이·OX·방향·정지 버튼)
initGraphPage({ pollPick: () => pollPick() });
// 조합% 자동 전환 기준 분석: 시작하기 전에 눌러서 최근 1000판으로 제일 긴 연패가 적었던 기준 보기
document.getElementById('flip-tune-run')?.addEventListener('click', async () => {
    const out = document.getElementById('flip-tune-out');
    const btn = document.getElementById('flip-tune-run');
    if (!out || !btn) return;
    btn.disabled = true;
    out.textContent = '분석 중… (몇 초)';
    try {
        const d = await (await fetch('/api/flip-tune', { cache: 'no-store' })).json();
        if (!d.ok) { out.textContent = d.why || '분석 실패'; btn.disabled = false; return; }
        const row = (name, s, cls = '') => `<tr class="${cls}"><td>${name}</td><td>${s.l4}</td><td>${s.l5}</td><td>${s.l6}</td><td>${s.max}</td></tr>`;
        const b = d.best; const c = d.current;
        const same = b.on === c.on && b.off === c.off;
        out.innerHTML = `<p class="ft-head">최근 ${d.rounds}판 기준 · 100번 걸 때 몇 번꼴 (적을수록 좋음)</p>`
            + '<table class="ft-tab"><tr><th></th><th>4연패+</th><th>5연패+</th><th>6연패+</th><th>최장</th></tr>'
            + row(`추천 ${b.on}%↓ON ${b.off}%↑OFF`, b, 'best')
            + (d.top || []).slice(1).map((t) => row(`${t.on}% / ${t.off}%`, t)).join('')
            + row(`지금 ${c.on}% / ${c.off}%`, c, 'cur')
            + row('리시버 안 켬', d.always_normal)
            + row('리시버 계속', d.always_recv)
            + '</table>'
            + (same ? '<p class="ft-ok">지금 기준이 제일 좋았어요 ✅</p>'
                : `<button type="button" id="flip-tune-apply" data-on="${b.on}" data-off="${b.off}">추천 기준(${b.on}% / ${b.off}%)으로 바꾸기</button>`)
            + '<p class="ft-note">지난 흐름 기준이에요. 직전 데이터에 너무 맞춘 값은 다음엔 덜 맞을 수 있어요.</p>';
        document.getElementById('flip-tune-apply')?.addEventListener('click', async (e) => {
            const t = e.currentTarget; t.disabled = true; t.textContent = '바꾸는 중…';
            await postRules({ rules: { flip_on: Number(t.dataset.on), flip_off: Number(t.dataset.off) } });
            t.textContent = '바꿨어요 ✅';
        });
    } catch (e) { out.textContent = '분석 실패. 잠시 뒤 다시 눌러 주세요.'; }
    btn.disabled = false;
});
// 승률감지 기준(%) 바꾸기: 칸을 바꾸면 바로 서버에 저장
[['sentry-recv', 'recv_stop'], ['sentry-norm', 'norm_stop']].forEach(([id, key]) => {
    const el = document.getElementById(id);
    if (!el) return;
    el.addEventListener('change', async () => {
        const n = Math.max(30, Math.min(70, Math.round(Number(el.value) || 0)));
        if (!n) return;
        el.value = String(n);
        el.dataset.sending = '1';
        try {
            await fetch('/api/sentry', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ [key]: n }) });
            await pollPick();
        } catch (e) { /* 다음 갱신 때 맞춰짐 */ }
        delete el.dataset.sending;
    });
});
// 기록 탭 하위 탭 (교체 기록 / 배팅 로그) — 고른 것을 이 브라우저에 기억
function setLogTab(name) {
    document.querySelectorAll('[data-log-tab]').forEach((b) => b.classList.toggle('on', b.dataset.logTab === name));
    document.querySelectorAll('[data-log-pane]').forEach((p) => { p.hidden = p.dataset.logPane !== name; });
    try { localStorage.setItem('m-log-tab', name); } catch (e) { /* 무시 */ }
    practiceWatch(name === 'practice');
}
document.querySelectorAll('[data-log-tab]').forEach((b) => b.addEventListener('click', () => setLogTab(b.dataset.logTab)));
// [사용자 요청 2026-12-28] 연습 모드 탭: /api/practice 를 30초마다 (탭이 보일 때만)
let practiceTimer = null;
const practiceHtml = window.practiceHtml;   // static/js/practice.js (연습 페이지와 공용)
async function loadPractice() {
    const el = document.getElementById('m-practice');
    if (!el) return;
    try {
        const r = await fetch(`/api/practice${window.prOxOpen && window.prOxOpen.has('__live') ? '?lv=all' : ''}`, { cache: 'no-store' });   // OX 전체를 열어 둔 동안은 실전 기록 300판까지
        el.innerHTML = practiceHtml(await r.json());
    } catch (e) { el.textContent = '연습 기록을 못 읽었어요'; }
}
document.getElementById('m-practice')?.addEventListener('change', async (ev) => {
    // [사용자 요청 2026-12-29] 실전 카드 연패 한도 드롭다운
    const s = ev.target.closest('#lv-cap'); if (!s) return;
    const r = await fetch('/api/practice/live/cap', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ cap: s.value }) }); const j = await r.json().catch(() => ({}));
    window.lvToast && lvToast(j.ok ? `연패 한도 ${j.cap}단계 ✓` : '저장 실패', j.ok ? 'ok' : 'err'); loadPractice();
});
document.getElementById('m-practice')?.addEventListener('click', async (ev) => {
    const b = ev.target.closest('button'); if (!b) return;
    const post = (url, body) => fetch(url, { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body || {}) });
    if (b.dataset.prOx) { window.prOxAll(b.dataset.prOx, b); return; }
    if (b.dataset.lvOx) { window.prOxOpen.has('__live') ? window.prOxOpen.delete('__live') : window.prOxOpen.add('__live'); loadPractice(); return; }
    if (b.dataset.prRun) { await post(`/api/practice/${encodeURIComponent(b.dataset.prRun)}/run`, { on: b.dataset.on === '1' }); }
    else if (b.dataset.prReset) { if (!confirm(`'${b.dataset.prReset}' 연습을 처음(시작 금액)부터 다시 할까요?`)) return; await post(`/api/practice/${encodeURIComponent(b.dataset.prReset)}/reset`); }
    else if (b.dataset.prDel) { if (!confirm(`'${b.dataset.prDel}' 연습 데스크를 지울까요?`)) return; await fetch(`/api/practice/${encodeURIComponent(b.dataset.prDel)}`, { method: 'DELETE' }); }
    else if (b.id === 'pr-reset-all') { if (!confirm('연습 데스크 전부를 100C·0단계부터 다시 할까요? (오늘 기록도 지워져요)')) return; await post('/api/practice/reset-all'); }
    else if (b.id === 'pr-run-all') { await post('/api/practice/run-all', { on: b.dataset.on === '1' }); }
    else if (b.id === 'lv-goal-save') {
        b.classList.add('busy');
        const r = await post('/api/practice/live/goal', { target: document.getElementById('lv-target')?.value || 0, limit: document.getElementById('lv-limit')?.value || 0 }); const j = await r.json().catch(() => ({}));
        window.lvToast && lvToast(j.ok ? `저장됨 ✓ 목표 ${j.target || '없음'}${j.target ? 'C' : ''} · 한도 ${j.limit || '없음'}${j.limit ? 'C' : ''}` : '저장 실패', j.ok ? 'ok' : 'err');
    }
    else if (b.id === 'lv-book') {
        if (!confirm('지금 HL 세션 수익을 장부에 저장하고 0부터 다시 셀까요? (기록·연결은 그대로)')) return;
        const r = await post('/api/practice/live/book'); const j = await r.json().catch(() => ({}));
        window.lvToast && lvToast(j.ok ? (j.saved ? `저장됨 ✓ ${(j.saved.pl / 10000).toFixed(2)}C · ${j.saved.bets}건` : '건 판이 없어 저장할 게 없어요') : '저장 실패', j.ok ? 'ok' : 'err');
    }
    else if (b.id === 'lv-reset') {
        if (!confirm('실전 금액·기록을 0부터 다시 셀까요? (봇 보유금은 그대로)')) return;
        const r = await post('/api/practice/live/reset'); const j = await r.json().catch(() => ({}));
        window.lvToast && lvToast(j.ok ? '리셋됨 ✓ 0부터 다시 셉니다' : '리셋 실패', j.ok ? 'ok' : 'err');
    }
    else if (b.id === 'pr-live-apply') {
        const name = document.getElementById('pr-live-desk')?.value || '';
        const r = await post('/api/practice/live', { name, both: true }); const j = await r.json().catch(() => ({}));
        window.lvToast && lvToast(j.ok ? (name ? `연결됨 ✓ ${name} — HL은 이 카드, 색은 모바일 START` : '연결 끊음 ✓') : (j.error || '연결 실패'), j.ok ? 'ok' : 'err');
    }
    else if (b.dataset.hlAct) {
        // [사용자 요청 2026-12-29] 실전 카드 버튼은 HL만 (봇 전체는 모바일 봇 칸)
        const act = b.dataset.hlAct; b.classList.add('busy'); const was = b.textContent; b.textContent = '전달 중…';
        try { navigator.vibrate && navigator.vibrate(30); } catch (e) { /* 진동 없음 */ }
        const r = await post('/api/practice/live/ctl', { action: act }); const j = await r.json().catch(() => ({}));
        if (!j.ok) { b.classList.remove('busy'); b.textContent = was; window.lvToast && lvToast('전달 실패', 'err'); return; }
        const msg = { pause: j.bot ? '정지 ✓ (봇도 멈춤)' : 'HL 바로 정지 ✓ (색은 그대로)', resume: j.bot ? '재개 ✓ (봇도 켬)' : 'HL 재개 ✓', winStop_on: j.paused ? '회수 없음 → 바로 정지 ✓' : '회수 끝나면 정지 ✓ (대기 중)', winStop_off: '회수 끝나면 정지 해제 ✓' }[act];
        window.lvToast && lvToast(msg, 'ok');
    }
    else if (b.dataset.deskAct) {
        // [사용자 요청 2026-12-29] 누르면 바로 반응: 버튼 눌림 표시 + 진동 → 서버에 전달 → 1.5초 뒤 서버 상태를 다시 읽어 실제로 됐는지 보여 줌
        const act = b.dataset.deskAct, on = b.dataset.on === '1';
        b.classList.add('busy'); const was = b.textContent; b.textContent = act === 'winStop' ? (on ? '켜는 중…' : '끄는 중…') : '전달 중…';
        try { navigator.vibrate && navigator.vibrate(30); } catch (e) { /* 진동 없는 기기 */ }
        const r = await post('/api/desk/action', { action: act, stopAfterWin: on }); const j = await r.json().catch(() => ({}));
        if (!j.ok) { b.classList.remove('busy'); b.textContent = was; window.lvToast && lvToast('봇에 전달 못 했어요', 'err'); return; }
        await new Promise((res) => setTimeout(res, 1500));
        try {
            const st = await (await fetch('/api/practice', { cache: 'no-store' })).json(); const mm = (st.live && st.live.money) || {};
            const okNow = act === 'winStop' ? !!mm.stopAfterWin === on : act === 'pause' ? !mm.running : !!mm.running;
            const label = { pause: '바로 정지', resume: '재개', begin: '시작', winStop: on ? '성공 뒤 정지 켜짐' : '성공 뒤 정지 꺼짐' }[act];
            window.lvToast && lvToast(okNow ? `${label} ✓ 봇이 받았어요` : `${label} 전달했는데 봇 상태가 아직 안 바뀜 — 잠시 뒤 확인`, okNow ? 'ok' : 'warn');
        } catch (e) { /* 다음 갱신에서 보임 */ }
    }
    else if (b.id === 'pr-add') {
        const sel = document.getElementById('pr-preset');
        const preset = sel ? sel.value : 'server';
        const label = sel ? (sel.options[sel.selectedIndex].text.split(' — ')[0]) : '연습';
        const name = prompt('데스크 이름', label.replace(/\s+/g, '').slice(0, 12)); if (!name) return;
        const r = await post('/api/practice', { name, start: 100, plan: 'home', preset }); const j = await r.json();
        if (!j.ok) alert(j.error || '못 만들었어요');
    }
    loadPractice();
});
function practiceWatch(on) {
    clearInterval(practiceTimer); practiceTimer = null;
    if (on) { loadPractice(); practiceTimer = setInterval(loadPractice, 8000); }   // [2026-12-29 사용자] 실전 카드 갱신 8초
}
// 메뉴의 '로그 보기' 버튼으로 오면 배팅 로그를 연다
document.querySelectorAll('.log-open').forEach((b) => b.addEventListener('click', () => setLogTab('bets')));
try { const lt = localStorage.getItem('m-log-tab'); setLogTab(lt === 'bets' || lt === 'practice' ? lt : 'repick'); } catch (e) { setLogTab('repick'); }
const socket = connect({ onConnectionChange: renderConnection, lite: true });
initDesk(socket);
setInterval(() => renderCountdown(getState()), 100);
window.addEventListener('resize', fitTopbar);

async function holdScreen() {
    if (!navigator.wakeLock || document.visibilityState !== 'visible') return;
    try { await navigator.wakeLock.request('screen'); } catch (e) { /* 브라우저가 막을 수 있다 */ }
}

function wakePage() {
    holdScreen();
    if (socket.connected) socket.disconnect();
    socket.connect();
}

document.addEventListener('visibilitychange', () => {
    if (document.visibilityState === 'visible') wakePage();
});
window.addEventListener('pageshow', (event) => {
    if (event.persisted) wakePage();
});
holdScreen();

// 금액은 화면에서만 'C'(코인) 단위로 (10,000원 = 1C)
startMoneyUnits(document.body);
startMiningWords(document.body);
