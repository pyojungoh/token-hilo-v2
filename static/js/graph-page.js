// [2027-01-02 19:16~19:21 사용자 "모바일에서 화면을 오른쪽으로 밀면 지금 조합 % 흐름 페이지가 나오고, 거기서 정지·마틴 후 정지·리셋 버튼 있게 해주고,
//   현재 회색선과 몇 프로 차이 나는지, 내가 그래프 상태에서 보기 좋은 상태. 거기에 OX 판도 있어야 하고 · 방향 수동으로 바꿀 수 있는 버튼 · 그래프도 좌우 스크롤로 많이 볼 수 있게 … 만들어줘"]
// 그래프 화면: 메인에서 오른쪽으로 밀면 왼쪽에서 들어오는 한 화면. 스크롤 없이 위에서 아래로
//   ① 조합 − 회색선 차이(크게) · 지금 상태 · 세 선 값  ② 좌우로 미는 그래프(최근 1200블록 · 50/100/200/400블록 폭)  ③ OX 24칸
//   ④ 다음 채굴 · 연속 실패 · 이번 판 수익  ⑤ 그래프 ON/OFF · 정방향으로 · 역방향으로  ⑥ 정지 · 성공 뒤 정지 · 초기화(메뉴의 같은 버튼을 그대로 누름)
// 신호·금액을 계산하지 않는다 — 서버 값과 메뉴 화면의 글자를 그대로 비춘다. 그래프 자료는 큰 그래프와 같은 /api/combo-hist.
import { getState, subscribe } from './store.js';

const MAXN = 1200;
const ZOOMS = [50, 100, 200, 400];
let root = null; let isOpen = false; let pts = []; let zoom = 100; let follow = true; let busy = false; let lastLoad = 0; let dataKey = null; let fresh = false;
let hintSeen = false;
let pollPick = async () => {};
const pct = (v) => (v == null ? '-' : `${Math.round(v * 100)}`);
const hm = (t) => { if (!t) return ''; const d = new Date((t > 1e11 ? t : t * 1000)); return `${String(d.getHours()).padStart(2, '0')}:${String(d.getMinutes()).padStart(2, '0')}`; };
const esc = (s) => String(s ?? '').replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/"/g, '&quot;');
const ox = (st) => st?.prediction?.ox_panels || {};

function build() {
    root = document.createElement('section');
    root.id = 'graph-page'; root.className = 'gp'; root.setAttribute('aria-label', '그래프 화면'); root.hidden = true;
    root.innerHTML = `
        <div class="gp-head" role="status"><button type="button" class="gp-back" aria-label="메인으로">‹</button><span class="gp-bot idle">대기</span><span class="gp-bet none">미체결 주문 없음</span></div>
        <div class="gp-card gp-diff">
            <div class="gp-diff-top"><div><small>SRCH 지수 − MA100</small><b class="gp-big">-</b></div><div class="gp-diff-r"><span class="gp-chip">-</span><small class="gp-pink"></small></div></div>
            <div class="gp-vals"><span class="c"><small>━ 지수</small><b data-v="cw">-</b></span><span class="g"><small>━ MA100</small><b data-v="c1">-</b></span><span class="p"><small>━ 기준선</small><b data-v="aw">-</b></span></div>
            <p class="gp-why"></p>
        </div>
        <div class="gp-card gp-graph">
            <div class="gp-zoom">${ZOOMS.map((z) => `<button type="button" data-z="${z}">${z}봉</button>`).join('')}</div>
            <div class="gp-plot"><div class="gp-scroll"></div><div class="gp-y" aria-hidden="true"></div><span class="gp-hint">‹ 밀어서 지난 차트</span></div>
            <div class="gp-pos"><span class="gp-t0"></span><div class="gp-bar"><i></i></div><span class="gp-t1"></span><button type="button" class="gp-now">지금 ›</button></div>
        </div>
        <div class="gp-card gp-ox"><div class="gp-ox-h"><span>체결 · 노랑=LONG 보라=SHORT · 흐림=관망</span><span class="gp-ox-s"></span></div><div class="gp-cells"></div></div>
        <div class="gp-info"><span><small>잔고</small><b data-i="money">-</b></span><span><small>다음 주문</small><b data-i="next">-</b></span><span><small>연속 손절</small><b data-i="run">-</b></span><span><small>실현 손익</small><b data-i="book">-</b></span></div>
        <div class="gp-dir"><button type="button" class="gp-gbtn">AUTO OFF</button><button type="button" class="gp-n">LONG</button><button type="button" class="gp-r">SHORT</button></div>
        <div class="gp-ctrl"><button type="button" data-gp="desk-run">START</button><button type="button" data-gp="desk-win-stop">STOP ON WIN</button><button type="button" data-gp="desk-reset">RESET</button></div>`;
    document.body.appendChild(root);
    ['desk-money', 'desk-book', 'desk-next'].forEach((id) => {
        const el = document.getElementById(id);
        try { if (el) new MutationObserver(() => { if (isOpen) paint(getState()); }).observe(el, { childList: true, characterData: true, subtree: true }); } catch (e) { /* 무시 */ }
    });
    ['desk-bet', 'desk-now-card'].forEach((id) => {
        const el = document.getElementById(id);
        try { if (el) new MutationObserver(paintBot).observe(el, { attributes: true, childList: true, characterData: true, subtree: true }); } catch (e) { /* 무시 */ }
    });
    root.querySelector('.gp-back').addEventListener('click', close);
    root.querySelector('.gp-zoom').addEventListener('click', (e) => {
        const b = e.target.closest('button[data-z]'); if (!b) return;
        zoom = Number(b.dataset.z) || 100;
        try { localStorage.setItem('gpZoom', String(zoom)); } catch (err) { /* 저장 못 해도 화면은 바뀜 */ }
        follow = true; draw();
    });
    const sc = root.querySelector('.gp-scroll');
    sc.addEventListener('scroll', () => { follow = sc.scrollLeft + sc.clientWidth >= sc.scrollWidth - 12; if (follow) fresh = false; paintPos(); }, { passive: true });
    root.querySelector('.gp-now').addEventListener('click', () => { follow = true; fresh = false; sc.scrollLeft = sc.scrollWidth; paintPos(); });
    // 방향을 손으로: 메인의 리시버 버튼과 같은 요청(/api/receiver) — 이미 그 방향이면 아무것도 안 보냄
    const setDir = async (on) => {
        if (busy || !!ox(getState()).receiver?.on === on) return;
        busy = true;
        try { await fetch('/api/receiver', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ on }) }); await pollPick(); } catch (e) { /* 다음 갱신 때 맞춰짐 */ }
        busy = false;
    };
    root.querySelector('.gp-n').addEventListener('click', () => setDir(false));
    root.querySelector('.gp-r').addEventListener('click', () => setDir(true));
    root.querySelector('.gp-gbtn').addEventListener('click', async (e) => {
        if (busy) return;
        busy = true;
        const on = !e.currentTarget.classList.contains('on');
        try { await fetch('/api/rules', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ rules: { r_graph: on } }) }); await pollPick(); } catch (err) { /* 다음 갱신 때 맞춰짐 */ }
        busy = false;
    });
    // 정지·성공 뒤 정지·초기화: 메뉴의 같은 버튼을 그대로 누른다(글자·켜짐 상태도 그 버튼을 따라감). 초기화는 메뉴에서 저장 여부를 묻기 때문에 메뉴로 넘어가서 누름.
    root.querySelectorAll('.gp-ctrl [data-gp]').forEach((b) => {
        const src = document.getElementById(b.dataset.gp);
        if (!src) { b.hidden = true; return; }
        const sync = () => {
            b.textContent = src.textContent.replace('STOP ON WIN', '익절 후 STOP'); b.hidden = src.hidden; b.disabled = src.disabled;
            b.classList.toggle('on', src.classList.contains('on'));
            b.dataset.state = /STOP NOW|PAUSE/.test(src.textContent) ? 'run' : '';
        };
        sync();
        try { new MutationObserver(sync).observe(src, { attributes: true, childList: true, characterData: true, subtree: true }); } catch (e) { /* 무시 */ }
        b.addEventListener('click', () => {
            if (b.dataset.gp === 'desk-reset') { close(); document.querySelector('.m-tabs [data-m="desk"]')?.click(); }
            else {
                // 누른 즉시 알 수 있게: 테두리 번쩍 + 상태 칸에 '보내는 중'(봇이 받아 상태가 바뀌면 사라짐)
                const stopping = b.dataset.gp === 'desk-run' && b.dataset.state === 'run';
                pend = { kind: b.dataset.gp === 'desk-win-stop' ? 'win' : stopping ? 'stop' : 'start', at: Date.now() };
                fx(stopping || b.dataset.gp === 'desk-win-stop' ? 'stop' : 'go');
                paintBot(); setTimeout(paintBot, 8200);
            }
            src.click();
        });
    });
}

// [2027-01-02 19:26 사용자 "지금 멈춰 있는지 배팅됐는지 아닌지 어떻게 알아?"] 맨 위 한 줄: 봇 상태(채굴 중·멈춤·성공 뒤 멈춤) + 이번 블록에 걸렸는지·방금 결과
//   메뉴 화면의 상태 칸(#desk-bet)과 현재 채굴 카드(#desk-now-card)를 그대로 읽어 말로 옮긴다 — 그 칸들이 바뀌는 즉시 따라 바뀜.
const COLOR = { RED: 'R', BLACK: 'B' };   // 주식 차트 모양: 색 이름 대신 종목 글자
// [2027-01-02 20:18 사용자 "결과가 너무 늦게 나오는 것 같고, 결과 대기 이렇게만 나와 있고, 맞았는지 틀렸는지 얘기도 없고, 스톱을 하면 스톱을 한 이펙트가 있어야 되는데 이펙트도 없고"]
//   ① 결과는 메뉴 카드의 4초짜리 표시를 기다리지 않고, 받은 카드 결과(state.results)로 직접 판정해 바로 띄운다. 다음 채굴이 걸릴 때까지 '#블록 성공/실패'를 계속 남긴다.
//   ② 결과가 나오는 순간 화면 테두리가 초록/빨강으로 번쩍인다. ③ 정지·성공 뒤 정지를 누르면 누른 즉시 테두리가 번쩍이고 '멈춤 보내는 중'이 뜬다(봇이 받으면 '멈춤').
let curBet = null;      // 지금 걸려 있는 채굴 {gid, col, amt}
let lastRes = null;     // 마지막 결과 {gid, win, jk, amt, at}
let pend = null;        // 방금 누른 버튼 {kind: 'stop'|'start'|'win', at}
let botKind = 'idle';
function fx(kind) {
    if (!root) return;
    root.classList.remove('fx-win', 'fx-fail', 'fx-stop', 'fx-go');
    void root.offsetWidth;                       // 같은 효과를 연달아 다시 틀 수 있게
    root.classList.add(`fx-${kind}`);
    setTimeout(() => root && root.classList.remove(`fx-${kind}`), 1300);
}
function setResult(res) {
    if (lastRes && lastRes.gid === res.gid) return;
    lastRes = { ...res, at: Date.now() };
    if (isOpen) fx(res.win ? 'win' : 'fail');
    setTimeout(paintBot, 5200);                  // 번쩍임 표시(새 결과)가 가라앉는 때
}
function readCard() {
    const card = document.getElementById('desk-now-card');
    if (!card) return;
    const c = card.classList; const g = (card.querySelector('.dnc-round b')?.textContent || '').trim(); const amt = (card.querySelector('.dnc-amt b')?.textContent || '').trim();
    if (c.contains('flash')) {
        if (g && g !== '-') setResult({ gid: g, win: c.contains('win'), jk: !!card.querySelector('.dnc-result small'), amt });
        curBet = null;
    } else if (c.contains('red') || c.contains('black')) {
        if (!lastRes || lastRes.gid !== g) curBet = { gid: g, col: c.contains('red') ? 'RED' : 'BLACK', amt };
        else curBet = null;                      // 결과가 이미 나온 블록(봇이 아직 카드를 안 지움)
    } else curBet = null;
}
function checkResults(st) {
    if (!curBet || !st?.results) return;
    const card = st.results.find((x) => String(x.gameID).slice(-3) === curBet.gid);
    if (!card || !(card.joker || card.color === 'RED' || card.color === 'BLACK')) return;
    const b = curBet; curBet = null;
    setResult({ gid: b.gid, win: !card.joker && card.color === b.col, jk: !!card.joker, amt: b.amt });
    paintBot();
}
function paintBot() {
    if (!root) return;
    readCard();
    const st = document.getElementById('desk-bet');
    const bot = root.querySelector('.gp-bot'); const bet = root.querySelector('.gp-bet');
    const kind = ['win', 'run', 'pause', 'idle'].find((k) => st?.classList.contains(k)) || 'idle';
    if (kind !== botKind) {
        if (botKind !== 'idle' || kind === 'pause') { if (kind === 'pause') fx('stop'); else if (kind === 'run' && botKind === 'pause') fx('go'); }
        botKind = kind; pend = null;
    }
    if (pend && Date.now() - pend.at > 8000) pend = null;
    bot.className = `gp-bot ${kind}${pend ? ' pend' : ''}`;
    bot.textContent = pend ? { stop: '정지 전송 중…', start: '시작 전송 중…', win: '전송 중…' }[pend.kind]
        : { run: 'AUTO 매매 중', win: 'AUTO · 익절 후 정지', pause: '정지', idle: '대기' }[kind];
    if (curBet) {
        bet.className = `gp-bet on ${curBet.col === 'RED' ? 'red' : 'black'}`;
        bet.innerHTML = `#${esc(curBet.gid)} <b>${COLOR[curBet.col]}</b> ${esc(curBet.amt)} 주문 · 체결 대기`;
    } else if (lastRes) {
        const freshRes = Date.now() - lastRes.at < 5000;
        bet.className = `gp-bet ${lastRes.win ? 'win' : 'fail'}${freshRes ? ' fresh' : ''}`;
        bet.innerHTML = `#${esc(lastRes.gid)} <b>${lastRes.win ? '익절' : '손절'}</b>${lastRes.jk ? ' (STALE)' : ''}${lastRes.amt && lastRes.amt !== '-' ? ` · ${esc(lastRes.amt)}` : ''}`;
    } else {
        bet.className = 'gp-bet none';
        bet.textContent = kind === 'pause' || kind === 'idle' ? '미체결 주문 없음' : '이번 봉은 아직 주문 없음';
    }
}

function open() {
    if (!root) build();
    if (isOpen) return;
    isOpen = true; follow = true; fresh = false;
    root.hidden = false;
    document.body.classList.add('gp-open');
    requestAnimationFrame(() => root.classList.add('show'));
    paint(getState());
    paintBot();
    load();
}
function close() {
    if (!isOpen) return;
    isOpen = false;
    root.classList.remove('show');
    document.body.classList.remove('gp-open');
    setTimeout(() => { if (!isOpen) root.hidden = true; }, 220);
}

async function load() {
    if (busyLoad) return;
    busyLoad = true; lastLoad = Date.now();
    try {
        const r = await fetch(`/api/combo-hist?n=${MAXN}`, { cache: 'no-store' });
        const j = await r.json();
        const next = (j.points || []).filter((p) => p[2] != null);
        const grew = pts.length && next.length && next[next.length - 1][0] !== pts[pts.length - 1][0];
        pts = next;
        if (grew && !follow) fresh = true;
        if (isOpen) draw();
    } catch (e) { /* 지금 그림 그대로 */ }
    busyLoad = false;
}
let busyLoad = false;

function draw() {
    const sc = root.querySelector('.gp-scroll'); const yb = root.querySelector('.gp-y');
    root.querySelectorAll('.gp-zoom button').forEach((b) => b.classList.toggle('on', Number(b.dataset.z) === zoom));
    if (pts.length < 5) { sc.innerHTML = '<p class="gp-wait">기록을 모으는 중</p>'; yb.innerHTML = ''; return; }
    const VW = sc.clientWidth || 300; const H = sc.clientHeight || 240;
    const ppb = VW / zoom; const n = pts.length; const W = Math.max(VW, Math.round(n * ppb));
    // 보던 자리 기억(최신을 따라가는 중이 아니면 왼쪽 끝 블록을 그대로 둠)
    const keepGid = (!follow && sc.dataset.ppb) ? (pts0Gid(sc)) : null;
    const BAND = 6; const TICK = 8; const PB = H - BAND - TICK - 6; const TOP = 6;
    const all = pts.flatMap((p) => [p[2], p[3], p[7]]).filter((v) => v != null);
    const lo = Math.min(0.25, Math.floor((Math.min(...all) - 0.01) * 20) / 20); const hi = Math.max(0.75, Math.ceil((Math.max(...all) + 0.01) * 20) / 20);
    const x = (i) => (i + 0.5) * (W / n);
    const y = (v) => TOP + (1 - (Math.min(hi, Math.max(lo, v)) - lo) / (hi - lo)) * (PB - TOP);
    const line = (k) => pts.map((p, i) => (p[k] != null ? `${x(i).toFixed(1)},${y(p[k]).toFixed(1)}` : '')).filter(Boolean).join(' ');
    const grid = []; for (let g = Math.round(lo * 100) + 5; g < Math.round(hi * 100); g += 5) grid.push(g / 100);
    const bw = W / n;
    let band = ''; let s0 = 0;
    for (let i = 1; i <= n; i += 1) {
        if (i === n || pts[i][4] !== pts[s0][4]) { band += `<rect class="${pts[s0][4] ? 'r' : 'n'}" x="${(s0 * bw).toFixed(1)}" y="${H - BAND}" width="${((i - s0) * bw).toFixed(1)}" height="${BAND}"/>`; s0 = i; }
    }
    const tw = Math.max(1.2, Math.min(6, bw * 0.8));
    const ticks = pts.map((p, i) => (p[6] == null ? '' : `<rect class="${p[6] ? 'w' : 'l'}" x="${(x(i) - tw / 2).toFixed(1)}" y="${H - BAND - TICK - 2}" width="${tw.toFixed(1)}" height="${TICK}"/>`)).join('');
    const sw = pts.map((p, i) => (p[5] && i > 0 ? i : -1)).filter((i) => i > 0);
    const last = pts[n - 1];
    sc.innerHTML = `<svg viewBox="0 0 ${W} ${H}" width="${W}" height="${H}" role="img" aria-label="지수·MA100·기준선 차트">
        <rect class="mid" x="0" width="${W}" y="${y(0.55).toFixed(1)}" height="${(y(0.45) - y(0.55)).toFixed(1)}"/>
        ${grid.filter((v) => Math.abs(v - 0.5) > 0.001).map((v) => `<line class="grid" x1="0" x2="${W}" y1="${y(v).toFixed(1)}" y2="${y(v).toFixed(1)}"/>`).join('')}
        <line class="half" x1="0" x2="${W}" y1="${y(0.5).toFixed(1)}" y2="${y(0.5).toFixed(1)}"/>
        ${sw.map((i) => `<line class="sw" x1="${(i * bw).toFixed(1)}" x2="${(i * bw).toFixed(1)}" y1="0" y2="${H}"/><text class="swt" x="${(i * bw + 3).toFixed(1)}" y="11">교체 ${hm(pts[i][1])}</text>`).join('')}
        <polyline class="avg" points="${line(3)}"/><polyline class="all" points="${line(7)}"/><polyline class="cw" points="${line(2)}"/>
        <circle class="cur" cx="${x(n - 1).toFixed(1)}" cy="${y(last[2]).toFixed(1)}" r="4.5"/>
        <g class="ticks">${ticks}</g><g class="band">${band}</g></svg>`;
    const step = (PB - TOP) / ((hi - lo) * 100) * 10 >= 26 ? 5 : 10;      // 눈금 글자가 겹치지 않게: 촘촘하면 10 단위
    yb.innerHTML = grid.concat([lo, hi]).filter((v) => Math.round(v * 100) % step === 0 && v > lo && v < hi).map((v) => `<em class="${Math.abs(v - 0.5) < 0.001 ? 'mid' : ''}" style="top:${y(v).toFixed(1)}px">${Math.round(v * 100)}</em>`).join('');
    sc.dataset.ppb = String(W / n); sc.dataset.g0 = String(pts[0][0]);
    if (follow || keepGid == null) sc.scrollLeft = sc.scrollWidth;
    else { const k = pts.findIndex((p) => p[0] >= keepGid); sc.scrollLeft = Math.max(0, (k < 0 ? 0 : k) * (W / n)); }
    paintPos();
}
function pts0Gid(sc) {
    const ppb = Number(sc.dataset.ppb) || 1; const i = Math.max(0, Math.min(pts.length - 1, Math.round(sc.scrollLeft / ppb)));
    return pts[i] ? pts[i][0] : null;
}
function paintPos() {
    const sc = root.querySelector('.gp-scroll'); const bar = root.querySelector('.gp-bar i');
    const W = sc.scrollWidth || 1; const n = pts.length;
    bar.style.width = `${Math.max(6, (sc.clientWidth / W) * 100).toFixed(1)}%`;
    bar.style.left = `${Math.min(94, (sc.scrollLeft / W) * 100).toFixed(1)}%`;
    if (n) {
        const ppb = W / n; const a = Math.max(0, Math.min(n - 1, Math.floor(sc.scrollLeft / ppb))); const b = Math.max(0, Math.min(n - 1, Math.ceil((sc.scrollLeft + sc.clientWidth) / ppb) - 1));
        root.querySelector('.gp-t0').textContent = hm(pts[a][1]); root.querySelector('.gp-t1').textContent = hm(pts[b][1]);
    }
    const nb = root.querySelector('.gp-now'); nb.classList.toggle('away', !follow); nb.classList.toggle('new', !follow && fresh);
    // 안내 글은 한 번 밀어 보면 다시 안 띄운다(그래프를 가리지 않게)
    const away = sc.scrollLeft < sc.scrollWidth - sc.clientWidth - 12;
    if (away && !hintSeen) { hintSeen = true; try { localStorage.setItem('gpHintSeen', '1'); } catch (e) { /* 이번 화면에서만 */ } }
    root.querySelector('.gp-hint').hidden = hintSeen || sc.scrollWidth <= sc.clientWidth + 2;
}

// [2027-01-02 20:30 사용자 "그래프 화면이 너무 도박하는 것 같다 · 남들이 봤을 때 전혀 안 그래 보이게" → "주식 차트 같은 느낌"] 이 화면의 글자만 주식 말로 바꾼다(계산·버튼 동작은 그대로)
const WORDS = [['조합이', '지수가'], ['조합은', '지수는'], ['조합을', '지수를'], ['그래프 규칙', 'AUTO'], ['역방향', 'SHORT'], ['정방향', 'LONG'], ['회색선', 'MA100'], ['전체 선', '기준선'], ['전체선', '기준선'], ['조합', '지수'], ['꼬임', '횡보'], ['쉼', '관망'], ['채굴', '주문'], ['블록', '봉'], ['부스트', '분할'], ['성공', '익절'], ['실패', '손절'], ['RUBY', 'R'], ['ONYX', 'B'], ['신호', '시그널']];
const stockWords = (t) => WORDS.reduce((x, [a, b]) => x.split(a).join(b), String(t || ''));
const KIND = { wait: '확인 중', tangle: '횡보 · 관망', band: '50선 횡보 · 관망', zero: '차이 0 · 관망', jk: 'STALE 뒤 · 관망', none: '계산 대기', man: '수동 전환' };
function paint(st) {
    const o = ox(st); const md = o.mood || {};
    const cw = md.combo_w; const c1 = md.combo_100r; const aw = md.ana_w;
    const big = root.querySelector('.gp-big'); const chip = root.querySelector('.gp-chip');
    const df = (cw == null || c1 == null) ? null : Math.round((cw - c1) * 1000) / 10;
    big.innerHTML = df == null ? '-' : `${df > 0 ? '+' : df < 0 ? '−' : ''}${Math.abs(df).toFixed(1)}<i>%p</i>`;
    big.className = `gp-big ${df == null ? '' : df > 0 ? 'up' : df < 0 ? 'dn' : 'mid'}`;
    const gp = (cw == null || aw == null) ? null : Math.round((cw - aw) * 1000) / 10;
    root.querySelector('.gp-pink').innerHTML = gp == null ? '' : `기준선과는 <b>${gp > 0 ? '+' : ''}${gp.toFixed(1)}</b>`;
    root.querySelector('[data-v="cw"]').textContent = pct(cw); root.querySelector('[data-v="c1"]').textContent = pct(c1); root.querySelector('[data-v="aw"]').textContent = pct(aw);
    const recv = !!o.receiver?.on; const g = o.graph;
    const gOn = !!(o.rules || []).find((r) => r.key === 'r_graph')?.on;
    const dir = recv ? 'SHORT' : 'LONG';
    chip.textContent = g ? `${g.recv ? 'SHORT' : 'LONG'} · ${g.bet ? (g.kind === 'man' ? '수동 전환' : '진입') : (KIND[g.kind] || '관망')}` : `${dir}${gOn ? '' : ' · AUTO 꺼짐'}`;
    chip.className = `gp-chip ${(g ? g.recv : recv) ? 'r' : 'n'}${g && !g.bet ? ' wait' : ''}`;
    root.querySelector('.gp-why').textContent = stockWords(o.pick_why || '');
    const gb = root.querySelector('.gp-gbtn'); gb.classList.toggle('on', gOn); gb.textContent = gOn ? 'AUTO ON' : 'AUTO OFF';
    root.querySelector('.gp-n').classList.toggle('on', !recv); root.querySelector('.gp-r').classList.toggle('on', recv);
    // OX: 상단 OX 와 같은 자료(top_board) — 최근 24칸, 왼쪽이 최신
    const tb = o.top_board || {}; const cells = tb.cells || []; const kind = tb.kind || []; const bet = tb.bet || []; const gids = tb.gids || []; const jk = tb.jk || [];
    const idx = []; for (let i = cells.length - 1; i >= 0 && idx.length < 50; i -= 1) idx.push(i);   // [20:47 사용자 "정사각 · 한 줄에 25개씩 두 줄로 50개"]
    root.querySelector('.gp-cells').innerHTML = idx.map((i) => {
        const c = cells[i]; const k = kind[i];
        const d = (tb.dir || [])[i] || (k === 'r' ? 'r' : k === 'n' ? 'n' : '');   // 쉰 칸도 그때 방향(보라 = 역, 노랑 = 정) 테두리를 흐리게 보여 준다
        const dc = d === 'r' ? ' kr' : d === 'n' ? ' kn' : '';
        const cls = (c === 'O' || c === 'X') ? `${c === 'O' ? 'o' : 'x'} ${k === 'v' || k === 'g' ? 'gh' : (bet[i] ? '' : 'nb')}${dc}${jk[i] ? ' jk' : ''}` : 'e';
        return `<i class="${cls}" title="${esc(String(gids[i] ?? '').slice(-3))}">${c === 'O' ? '○' : c === 'X' ? '✕' : ''}</i>`;   // 정사각 작은 칸: ○/✕ 만(블록 번호는 자리가 없어 뺌)
    }).join('');
    let w = 0; let l = 0; let run = 0; let runDone = false;
    for (let i = cells.length - 1; i >= 0; i -= 1) {
        if (!bet[i] || (kind[i] !== 'n' && kind[i] !== 'r')) continue;
        if (cells[i] === 'O') { w += 1; runDone = true; } else if (cells[i] === 'X') { l += 1; if (!runDone) run += 1; }
    }
    root.querySelector('.gp-ox-s').innerHTML = `<b class="w">${w}익절</b> <b class="l">${l}손절</b>`;
    const rEl = root.querySelector('[data-i="run"]'); rEl.textContent = String(run); rEl.className = run >= 4 ? 'bad' : '';
    // 다음 채굴·이번 판 수익: 메뉴 화면의 글자를 그대로(금액은 여기서 계산하지 않음)
    const nx = document.getElementById('desk-next'); const bk = document.getElementById('desk-book');
    root.querySelector('[data-i="next"]').textContent = (nx?.textContent || '-').trim() || '-';
    // [2027-01-02 20:40 사용자 "지금 보유 금액은 왜 안 나오는 거야?"] 메뉴의 보유 칸(#desk-money)을 그대로 비춘다
    root.querySelector('[data-i="money"]').textContent = (document.getElementById('desk-money')?.textContent || '-').trim() || '-';
    const bt = (bk?.textContent || '-').trim() || '-'; const bEl = root.querySelector('[data-i="book"]');
    bEl.textContent = bt; bEl.className = /^[-−]/.test(bt) ? 'minus' : /^\+/.test(bt) ? 'plus' : '';
}

// 메인에서 오른쪽으로 밀면 열고, 그래프 화면에서 왼쪽으로 밀면 닫는다. 좌우로 미는 칸(그래프 등) 위에서 시작한 손짓은 그 칸의 것이라 건드리지 않는다.
function scrollsX(el) {
    for (let e = el; e && e !== document.body; e = e.parentElement) {
        if (e.scrollWidth > e.clientWidth + 4) { const ov = getComputedStyle(e).overflowX; if (ov === 'auto' || ov === 'scroll') return true; }
    }
    return false;
}
function bindSwipe() {
    let t0 = null;
    document.addEventListener('touchstart', (e) => {
        if (e.touches.length !== 1) { t0 = null; return; }
        const t = e.touches[0]; const el = e.target;
        if (t.clientX < 28 || el.closest?.('input, textarea, select, .an-popup-overlay, [role="dialog"]') || scrollsX(el)) { t0 = null; return; }   // 화면 맨 왼쪽 끝은 브라우저의 뒤로 가기 손짓
        t0 = { x: t.clientX, y: t.clientY, at: Date.now(), inPage: !!el.closest?.('#graph-page') };
    }, { passive: true });
    document.addEventListener('touchend', (e) => {
        if (!t0) return;
        const t = e.changedTouches[0]; const dx = t.clientX - t0.x; const dy = t.clientY - t0.y; const dt = Date.now() - t0.at; const was = t0; t0 = null;
        if (dt > 700 || Math.abs(dy) > 60 || Math.abs(dx) < 80 || Math.abs(dx) < Math.abs(dy) * 2) return;
        if (!isOpen && !was.inPage && dx > 0) open();
        else if (isOpen && was.inPage && dx < 0) close();
    }, { passive: true });
}

export function initGraphPage(opts = {}) {
    if (opts.pollPick) pollPick = opts.pollPick;
    subscribe((st) => { if (root) checkResults(st); });     // 화면을 닫아 둔 동안 나온 결과도 놓치지 않게
    try { const z = Number(localStorage.getItem('gpZoom')); if (ZOOMS.includes(z)) zoom = z; hintSeen = localStorage.getItem('gpHintSeen') === '1'; } catch (e) { /* 기본 100 */ }
    bindSwipe();
    window.openGraphPage = open;
    document.getElementById('m-open-graph')?.addEventListener('click', open);
    window.addEventListener('resize', () => { if (isOpen) draw(); });
    subscribe((st) => {
        if (!isOpen || !root) return;
        paint(st);
        checkResults(st);
        const k = `${st?.prediction?.next?.gameID || ''}:${ox(st).mood?.combo_w ?? ''}:${ox(st).receiver?.on ? 1 : 0}`;
        if (dataKey === null) { dataKey = k; return; }
        if (k !== dataKey && Date.now() - lastLoad > 3000) { dataKey = k; load(); }
    });
}
