// 카드그래프 밑 OX 패널 + '지금 픽' 칩 + 1000판 기록 팝업.
// 모바일 상단: '꼴찌 픽(15회≤30%)' 한 줄을 접기 토글로 제공(renderTopCold).
// 기존 .br-cells/.br-cell, .an-popup-overlay/.anp-* 디자인 재사용. 왼쪽 = 최신.
const PANELS = [
    { key: 'pred', label: '예측픽' },
    { key: 'leader_streak', label: '1순위 (연승)' },
    { key: 'leader_rate', label: '1순위 (승률)' },
    { key: 'agree_streak', label: '예측 = 1순위(연승)' },
    { key: 'agree_rate', label: '예측 = 1순위(승률)' },
    { key: 'cold', label: '꼴찌 픽 (15회≤39%)' },
    { key: 'cold_all', label: '꼴찌 픽 (전체)' },
    { key: 'vote4', label: '5픽 중 4+ 같은 색' },
    { key: 'combo_a', label: '예측+1위연승+꼴찌≤39 일치' },
    { key: 'combo_b', label: '예측+1위연승+꼴찌전체 일치' },
    { key: 'combo_c', label: '예측+흐름로테이션(정꺽)+줄높이모양 일치' },
    { key: 'combo_d', label: '정꺽 줄이어짐+상황분석 일치' },
    { key: 'merge4', label: '4종 합침 (다수결)' },
    { key: 'merge3', label: '4종 중 3개+ 겹칠 때' },
    { key: 'merge6', label: '6종 종합 (25판 50%↓ 제외)' },
];
const LABEL = Object.fromEntries(PANELS.map((p) => [p.key, p.label]));

let histCache = null; // 최근 payload의 history 보관 (팝업용)
let labelCache = {}; // 서버가 주는 이름 (오늘의 조합처럼 날마다 바뀌는 것)
const nameOf = (k) => LABEL[k] || labelCache[k] || k;
let topColdOpen = true; // 모바일 상단 꼴찌줄 펼침 상태

function cellsHtml(cells, gids = null, betSet = null, recvSet = null, extra = null) {
    // gids 가 있으면 O/X 대신 회차 번호 뒤 3자리 (색으로 맞음/틀림 구분)
    // betSet 이 있으면: 실제로 배팅이 들어간 판은 진하게, 픽만 있고 안 건 판은 흐리게(nobet)
    const num = (i) => (gids && gids[i] != null ? String(gids[i]).slice(-3) : null);
    const nb = (i) => (betSet && gids && gids[i] != null && !betSet.has(gids[i]) ? ' nobet' : '')
        + (recvSet && gids && recvSet.has(gids[i]) ? ' recv' : '')
        + (extra && extra[i] ? ` ${extra[i]}` : '');
    return cells
        .map((c, i) => [c, num(i), nb(i)])
        .reverse()
        .map(([c, n, x]) => {
            if (c === 'O') return `<span class="br-cell win${n ? ' num' : ''}${x}">${n || 'O'}</span>`;
            if (c === 'X') return `<span class="br-cell lose${n ? ' num' : ''}${x}">${n || 'X'}</span>`;
            if (c === 'J' && n) return `<span class="br-cell joker num">${n}</span>`;
            if (c === 'J') return '<span class="br-cell joker">J</span>';
            if (c === 'S') return '<span class="br-cell rest">REST</span>';
            return '<span class="br-cell blank"></span>';
        })
        .join('');
}

function rateLabel(cells) {
    const played = cells.filter((c) => c === 'O' || c === 'X');
    if (!played.length) return '<span class="muted">기록 없음</span>';
    const w = played.filter((c) => c === 'O').length;
    return `<b class="pd-win">${w}승</b> <b class="pd-lose">${played.length - w}패</b> ${Math.round((w / played.length) * 100)}%`;
}

function pickChip(c) {
    if (c === 'RED') return '<span class="oxp-pick red">R</span>';
    if (c === 'BLACK') return '<span class="oxp-pick black">B</span>';
    if (c === 'MISMATCH') return '<span class="oxp-pick none">불일치</span>';
    return '<span class="oxp-pick wait">-</span>';
}

let bigGid = '';   // 지금 픽이 걸린 회차 뒤 3자리
let bigOff = false; // 자동 리시버가 픽을 끈 상태
function bigPick(c) {
    const g = bigGid ? `<small class="oxp-gid">${bigGid}</small>` : '';
    if (bigOff) return `<span class="pd-color none oxp-big off">픽 OFF${g}</span>`;
    if (c === 'WAIT') return `<span class="pd-color none oxp-big wait en">READY${g}</span>`;
    if (c === 'RED') return `<span class="pd-color v-red oxp-big en">RED${g}</span>`;
    if (c === 'BLACK') return `<span class="pd-color v-black oxp-big en">BLACK${g}</span>`;
    return `<span class="pd-color none oxp-big en">REST${g}</span>`;
}

function rowHtml(key, p, cur, big = false) {
    const cells = p[key] || [];
    const btn = histCache && histCache[key]
        ? `<button class="oxp-more" type="button" data-key="${key}">1000판</button>`
        : '';
    const head = big
        ? `${bigPick(cur[key])}<span class="oxp-name">${nameOf(key)}</span> <small>${rateLabel(cells)}</small>${btn}`
        : `${nameOf(key)} ${pickChip(cur[key])} <small>${rateLabel(cells)}</small>${btn}`;
    return (
        '<div class="oxp-row">' +
        `<div class="oxp-label">${head}</div>` +
        `<div class="br-cells">${cellsHtml(cells, p.cell_gids && p.cell_gids[key], key === 'daily_mix' && p.bet_gids ? new Set(p.bet_gids) : null, key === 'daily_mix' && p.recv_gids ? new Set(p.recv_gids) : null, p.cell_extra && p.cell_extra[key])}</div>` +
        '</div>'
    );
}

function bindMore(el) {
    if (el.dataset.bound) return;
    el.dataset.bound = '1';
    el.addEventListener('click', (e) => {
        const b = e.target.closest('.oxp-more');
        if (b) showHistoryPopup(b.dataset.key);
    });
}

function showHistoryPopup(key) {
    const h = histCache && histCache[key];
    if (!h) return;
    const s = h.stats || {};
    const total = s.total ?? 0;
    const played = s.played ?? 0;
    const hasBlank = played < total;
    const win = s.win || {};
    const lose = s.lose || {};
    const rate = played ? `${Math.round((s.wins / played) * 100)}%` : '-';

    const old = document.getElementById('oxp-popup');
    if (old) old.remove();
    const ov = document.createElement('div');
    ov.id = 'oxp-popup';
    ov.className = 'an-popup-overlay';
    const close = () => ov.remove();
    const runRow = (label, r) =>
        `<div class="anp-row"><span>${label}</span><b>최대 ${r.max ?? 0} · 3+ ${r.ge3 ?? 0} · 4+ ${r.ge4 ?? 0} · 5+ ${r.ge5 ?? 0}</b></div>`;
    const totalLine = hasBlank
        ? `총 ${total}판 중 기록 <b>${played}</b>판 · <b class="pd-win">${s.wins ?? 0}승</b> <b class="pd-lose">${s.losses ?? 0}패</b>`
        : `최근 <b>${played}</b>판 · <b class="pd-win">${s.wins ?? 0}승</b> <b class="pd-lose">${s.losses ?? 0}패</b>`;
    const note = hasBlank
        ? '<p class="muted small" style="margin:8px 0 2px">빈칸(조건 미충족)은 연승·연패를 끊는 기준으로 셈 · ← 최신</p>'
        : '<p class="muted small" style="margin:8px 0 2px">← 최신</p>';

    ov.innerHTML = `
        <div class="anp-card" role="dialog" aria-modal="true">
            <div class="anp-head">
                <h3 class="anp-title">${nameOf(key)} · 최근 1000판</h3>
                <button class="anp-close" type="button" aria-label="닫기">✕</button>
            </div>
            <div class="anp-big">승률 <b>${rate}</b></div>
            <div class="anp-row"><span>${totalLine}</span></div>
            ${runRow('연승 (화면)', win)}
            ${runRow('연패 (화면)', lose)}
            ${s.bet_win ? runRow('연승 (실제 베팅)', s.bet_win) : ''}
            ${s.bet_lose ? runRow('연패 (실제 베팅)', s.bet_lose) : ''}
            ${note}
            <div class="br-cells">${cellsHtml(h.cells || [])}</div>
        </div>`;
    ov.addEventListener('click', (e) => { if (e.target === ov) close(); });
    ov.querySelector('.anp-close').addEventListener('click', close);
    const esc = (e) => { if (e.key === 'Escape') { close(); document.removeEventListener('keydown', esc); } };
    document.addEventListener('keydown', esc);
    document.body.appendChild(ov);
}

export function renderOxPanels(state) {
    const el = document.getElementById('ox-panels');
    if (!el) return;
    const p = state.prediction && state.prediction.ox_panels;
    if (!p) {
        el.innerHTML = '';
        return;
    }
    histCache = p.history || null;
    const cur = p.current || {};
    el.innerHTML =
        '<div class="oxp-title">최근 50판 O/X <small>왼쪽 = 최신 · 칩 = 지금 픽</small></div>' +
        PANELS.map(({ key }) => rowHtml(key, p, cur)).join('');
    bindMore(el);
}

export function renderTopCold(state) {
    const el = document.getElementById('top-agree');
    if (!el) return;
    const p = state.prediction && state.prediction.ox_panels;
    if (!p) {
        el.innerHTML = '';
        return;
    }
    histCache = p.history || histCache;
    labelCache = p.labels || labelCache;
    const cur = p.current || {};
    el.innerHTML =
        '<div class="ta-head"><span class="ta-title">상단 OX</span>' +
        `<button class="ta-toggle" type="button">${topColdOpen ? '접기 ▲' : '펼치기 ▼'}</button></div>` +
        `<div class="ta-body${topColdOpen ? '' : ' hidden'}">${rowHtml('cold', p, cur)}${rowHtml('cold_all', p, cur)}</div>`;
    bindMore(el);
    const t = el.querySelector('.ta-toggle');
    if (t) {
        t.addEventListener('click', () => {
            topColdOpen = !topColdOpen;
            const b = el.querySelector('.ta-body');
            if (b) b.classList.toggle('hidden', !topColdOpen);
            t.textContent = topColdOpen ? '접기 ▲' : '펼치기 ▼';
        });
    }
}

// 지정한 줄만 원하는 상자에 그린다 (모바일 전용 페이지용).
export function renderOxList(state, elId, keys, stale = false, betsOnly = false) {
    const el = document.getElementById(elId);
    if (!el) return;
    const p = state.prediction && state.prediction.ox_panels;
    if (!p) {
        el.innerHTML = '<p class="muted">예측 불러오는 중</p>';
        return;
    }
    histCache = p.history || histCache;
    labelCache = p.labels || labelCache;
    // 결과가 나왔는데 새 예측이 아직이면 이전 픽을 지우고 '대기'로 둔다
    const cur = stale ? Object.fromEntries(keys.map((k) => [k, 'WAIT'])) : (p.current || {});
    // betsOnly: 종합 픽이 없던 판(빈칸)은 아예 빼고, 픽이 있었던 판만 이어서 보여 준다
    // betsOnly: 실제로 배팅이 들어간 판만 (배팅 기록 기준)
    // betsOnly === 'recv': 리시버로 종합 칸에 실제 떴던 판만
    // betsOnly === 'merged': 정상·리시버를 한 줄로 (리시버로 떴던 칸은 얇은 보라 테두리)
    let mergedRecv = [];
    let src = null;
    let extra = null;
    if (betsOnly === 'merged' && p.top_board) {
        // 정상으로 건 판 = 노란 테두리(bn) · 리시버로 건 판 = 보라 테두리(brv) · 픽만 뜨고 안 건 판 = 테두리 없음(nb)
        const tb = p.top_board;
        src = { cells: tb.cells, gids: tb.gids };
        extra = boardClasses(tb);
    } else if (betsOnly === 'merged' && p.top_normal) {
        const nm = p.top_normal, rc = p.top_recv || { cells: [], gids: [] };
        const rmap = new Map((rc.gids || []).map((g, i) => [g, rc.cells[i]]));
        const cells = nm.cells.map((c, i) => {
            const r = rmap.get(nm.gids[i]);
            if (r === 'O' || r === 'X') { mergedRecv.push(nm.gids[i]); return r; }
            return c;
        });
        src = { cells, gids: nm.gids };
    } else if (betsOnly) {
        src = betsOnly === 'recv' ? (p.top_recv || { cells: [], gids: [] }) : (p.top_normal || p.real_bets);
    }
    const k0 = keys[0];
    const view = src
        ? { ...p, [k0]: src.cells, cell_gids: { ...(p.cell_gids || {}), [k0]: src.gids }, bet_gids: null, recv_gids: mergedRecv,
            cell_extra: extra ? { [k0]: extra } : null }
        : p;
    const ng = state.prediction && state.prediction.next && state.prediction.next.gameID;
    bigGid = ng ? String(ng).slice(-3) : '';
    bigOff = !!(p.receiver && p.receiver.pickoff) && keys[0] === 'daily_mix';
    el.innerHTML = keys.map((k) => rowHtml(k, view, cur, true)).join('');
    bigGid = '';
    bigOff = false;
    bindMore(el);
    if (betsOnly === 'merged' && !el.dataset.boardBound) {
        el.dataset.boardBound = '1';
        el.addEventListener('click', (e) => { if (e.target.closest('.br-cells')) showTopBoardPopup(); });
    }
}

// 칸 종류: kn 정상 / kr 리시버 (안 건 판도 표시) + bt 실제 배팅 / nbt 안 건 판 · kv 마틴 쉼 중 가상으로 센 판(흐린 점선)
function boardClasses(tb) {
    return tb.cells.map((c, i) => (c === 'O' || c === 'X')
        ? (tb.kind[i] === 'v' ? 'kv nbt' : tb.kind[i] === 'g' ? 'kg nbt' : `${tb.kind[i] === 'r' ? 'kr' : 'kn'} ${tb.bet[i] ? 'bt' : 'nbt'}${tb.jk && tb.jk[i] ? ' jk' : ''}`) : '');   // jk = 걸었는데 조커가 나와 실패한 칸
}

// [사용자 요청] 상단 OX 를 누르면 최근 1000판 기록 (정상·리시버 합침, 실제 배팅 여부까지)
function boardStats(cells) {
    let w = 0, l = 0, run = 0, mx = 0, ge4 = 0, ge5 = 0;
    const end = () => { if (run >= 4) ge4 += 1; if (run >= 5) ge5 += 1; run = 0; };
    cells.forEach((c) => {
        if (c === 'O') { w += 1; end(); }
        else if (c === 'X') { l += 1; run += 1; mx = Math.max(mx, run); }
    });
    end();
    const n = w + l;
    return { w, l, n, rate: n ? Math.round((w / n) * 1000) / 10 : null, mx, ge4, ge5 };
}

export async function showTopBoardPopup() {
    const old = document.getElementById('oxp-popup');
    if (old) old.remove();
    const ov = document.createElement('div');
    ov.id = 'oxp-popup';
    ov.className = 'an-popup-overlay';
    const close = () => ov.remove();
    ov.innerHTML = '<div class="anp-card top-board-card" role="dialog" aria-modal="true"><div class="anp-head"><h3 class="anp-title">상단 OX · 최근 1000판</h3><button class="anp-close" type="button" aria-label="닫기">✕</button></div><p class="muted">불러오는 중…</p></div>';
    ov.addEventListener('click', (e) => { if (e.target === ov) close(); });
    ov.querySelector('.anp-close').addEventListener('click', close);
    document.body.appendChild(ov);
    let tb = null;
    try {
        const r = await fetch('/api/top-board?n=1000', { cache: 'no-store' });
        tb = (await r.json()).board;
    } catch (e) { tb = null; }
    const card = ov.querySelector('.anp-card');
    if (!tb || !card) { if (card) card.querySelector('p').textContent = '기록을 불러오지 못했어요'; return; }
    const pick = (f) => tb.cells.map((c, i) => (f(i) ? c : ''));
    const all = boardStats(pick((i) => tb.kind[i] !== 'v' && tb.kind[i] !== 'g'));   // 쉼으로 안 건 흐린 칸(g)은 성적에 안 넣음
    const vir = boardStats(pick((i) => tb.kind[i] === 'v'));
    const bet = boardStats(pick((i) => tb.bet[i]));
    const bn = boardStats(pick((i) => tb.bet[i] && tb.kind[i] === 'n'));
    const br = boardStats(pick((i) => tb.bet[i] && tb.kind[i] === 'r'));
    const row = (label, s) => `<div class="anp-row"><span>${label}</span><b>${s.n}번 · <span class="pd-win">${s.w}승</span> <span class="pd-lose">${s.l}패</span> ${s.rate ?? '-'}% · 최장 ${s.mx}연패 · 4+ ${s.ge4} · 5+ ${s.ge5}</b></div>`;
    const extra = boardClasses(tb);
    card.innerHTML = `
        <div class="anp-head"><h3 class="anp-title">상단 OX · 최근 ${tb.cells.length}판</h3><button class="anp-close" type="button" aria-label="닫기">✕</button></div>
        ${row('실제 배팅 전체', bet)}
        ${row('　정상으로 건 판', bn)}
        ${row('　리시버로 건 판', br)}
        ${row('픽이 뜬 판 전체', all)}
        ${vir.n ? row('마틴 쉼 중 가상', vir) : ''}
        <p class="muted small tb-legend"><span class="br-cell win kn bt">O</span> 정상 배팅 <span class="br-cell win kr bt">O</span> 리시버 배팅 <span class="br-cell win kn nbt">O</span> 정상 안 걸음 <span class="br-cell win kr nbt">O</span> 리시버 안 걸음 <span class="br-cell win kv nbt">O</span> 마틴 쉼 가상 · ← 최신</p>
        <div class="br-cells tb-cells">${cellsHtml(tb.cells, tb.gids, null, null, extra)}</div>`;
    card.querySelector('.anp-close').addEventListener('click', close);
}
