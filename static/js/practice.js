// [사용자 요청 2026-12-28] 연습 모드 화면 그리기 — /m 연습 탭과 /practice 페이지가 같이 쓴다
// [사용자 요청 2026-12-29] OX 칸에 마우스를 올리거나(PC) 터치하면(모바일) 그 판의 카드·배당·금액 팝업
const esc = (s) => String(s).replace(/&/g, '&amp;').replace(/"/g, '&quot;').replace(/</g, '&lt;');
const hm = (t) => { if (!t) return ''; const d = new Date(t * 1000); return `${String(d.getHours()).padStart(2, '0')}:${String(d.getMinutes()).padStart(2, '0')}`; };
const colorKo = (v) => v === 'RED' ? 'RUBY' : v === 'BLACK' ? 'ONYX' : (v ?? '-');
// [2026-12-30 사용자] 'OX 전체' 버튼: 데스크 카드의 최근 30판 대신 지난 기록 전부(최근 300판)를 날짜별로 펼친다. 8초 갱신에도 열림 상태 유지
window.prOxOpen = window.prOxOpen || new Set();
window.prOxCache = window.prOxCache || {};
const dayOf = (t) => { if (!t) return ''; const d = new Date(t * 1000); return `${d.getMonth() + 1}/${d.getDate()}`; };
// [2027-01-01 사용자 "쉴 때 흐리게, 들어갔을 때 진하게, 역이면 보라 테두리, 정이면 노란 테두리"]
//   kind 'rest' = 쉬느라 안 건 블록(걸었다면 났을 결과) → 흐린 칸(gh). dir 'r' 역방향 → 보라 테두리(dr) · 'n' 정방향 → 노란 테두리(dn).
const isRest = (r) => r.kind === 'rest';
const cellCls = (r) => `${r.down || r.kind === 'down' ? 'pd' : (r.win ? 'po' : 'px')}${isRest(r) ? ' gh' : ''}${r.dir === 'r' ? ' dr' : r.dir === 'n' ? ' dn' : ''}`;
const cellTxt = (r) => (r.down || r.kind === 'down' ? 'D' : (r.win ? 'O' : 'X'));
// 건 판(recent)과 쉰 판(rest)을 블록 번호순으로 합침 (쉰 판을 안 주는 데스크는 그대로)
const withRest = (x) => [...(x.recent || []), ...(x.rest || [])].sort((a, b) => Number(a.gid) - Number(b.gid));
// [2027-01-02 16:51 사용자 "아 빈칸을 안 넣어서 그랬구나"] 신호가 없던 블록(채굴기 동점·신호 없음·조커)은 기록이 없어 칸이 빠지고, 그래서 실전 OX 와 자리가 어긋나 보였다.
//   쉰 칸까지 그리는 연습기는 블록 번호가 비는 자리에 빈칸(·)을 끼워 자리를 맞춘다. 한 번에 12칸 넘게 비면(연습기를 꺼 둔 동안 등) 줄임표 한 칸만.
const BLANK = (gid) => ({ kind: 'blank', gid });
function withBlanks(rows) {
    const out = [];
    rows.forEach((r, i) => {
        const prev = i ? Number(rows[i - 1].gid) : null; const g = Number(r.gid);
        if (prev != null && g - prev > 1) {
            if (g - prev - 1 > 12) out.push({ kind: 'blank', gid: prev + 1, many: g - prev - 1 });
            else for (let k = prev + 1; k < g; k += 1) out.push(BLANK(k));
        }
        out.push(r);
    });
    return out;
}
const cellHtml = (r, tip) => (r.kind === 'blank'
    ? `<i class="pe" data-tip="${r.many ? `#${r.gid} 부터 ${r.many}블록 기록 없음` : `#${r.gid}\n신호 없던 블록 (채굴기 동점·신호 없음·STALE)`}">${r.many ? '…' : '·'}</i>`
    : `<i class="${cellCls(r)}" data-tip="${esc(tip(r))}">${cellTxt(r)}</i>`);
function oxAllHtml(rows, tip) {
    if (!rows || !rows.length) return '<small>기록 없음</small>';
    const groups = []; let cur = null;
    rows.forEach((r) => { const k = dayOf(r.t); if (!cur || cur.day !== k) { cur = { day: k, rows: [] }; groups.push(cur); } cur.rows.push(r); });
    return groups.reverse().map((g) => {
        // 성적(성공/건 판)은 실제로 건 판만 센다 — 쉰 판(흐린 칸)은 따로 몇 판인지만 적음
        const bets = g.rows.filter((r) => r.kind !== 'down' && !isRest(r));
        const w = bets.filter((r) => r.win).length, n = bets.length, rs = g.rows.filter(isRest).length;
        const cells = (g.rows.some(isRest) ? withBlanks(g.rows) : g.rows).slice().reverse().map((r) => cellHtml(r, tip)).join('');
        return `<div class="pr-oxday"><span class="pr-oxday-h">${g.day} · ${w}/${n}${rs ? ` · 쉼 ${rs}` : ''}</span>${cells}</div>`;
    }).join('');
}
window.prOxAll = async function prOxAll(name, btn) {
    if (window.prOxOpen.has(name)) { window.prOxOpen.delete(name); btn && (btn.textContent = 'OX 전체'); const box = document.getElementById('pr-oxall-' + name); if (box) box.hidden = true; return; }
    btn && (btn.textContent = '불러오는 중…');
    try {
        const r = await fetch(`/api/practice/${encodeURIComponent(name)}/rows?limit=300`, { cache: 'no-store' }); const j = await r.json();
        window.prOxCache[name] = j.rows || [];
    } catch (e) { btn && (btn.textContent = '실패'); return; }
    window.prOxOpen.add(name); btn && (btn.textContent = 'OX 접기');
    const box = document.getElementById('pr-oxall-' + name); if (box) { box.innerHTML = oxAllHtml(window.prOxCache[name], tipOf); box.hidden = false; }
};

// [2026-12-31 사용자 "HL 과 RB 를 탭 방식으로 구분"] 연습 화면 탭: RB(색 데스크) · HL — 고른 탭은 이 기기에 기억(안 되면 그냥 RB)
window.prTab = window.prTab || (() => { try { return localStorage.getItem('prTab') === 'hl' ? 'hl' : 'rb'; } catch (e) { return 'rb'; } })();
if (!window.__prTabInit) {
    window.__prTabInit = true;
    document.addEventListener('click', (ev) => {
        const b = ev.target.closest?.('button[data-pr-tab]'); if (!b) return;
        window.prTab = b.dataset.prTab === 'hl' ? 'hl' : 'rb';
        try { localStorage.setItem('prTab', window.prTab); } catch (e) { /* 저장 못 해도 화면은 바뀜 */ }
        document.querySelectorAll('button[data-pr-tab]').forEach((x) => x.classList.toggle('on', x.dataset.prTab === window.prTab));
        document.querySelectorAll('.pr-pane').forEach((x) => { x.hidden = x.dataset.pane !== window.prTab; });
    }, true);
}
const noTag = (x) => `<span class="pr-no ${x.kind === 'hl' ? 'hl' : 'rb'}">${esc(x.no || '?')}</span>`;
const oldTag = (x) => (x.old_no ? ` <small class="pr-old">옛 ${esc(x.old_no)}번</small>` : '');

// [2027-01-02 16:20 사용자 "조합 차이가 정확히 몇 프로였는지, 해당 픽이 걸릴 때가 몇이었는지도 OX 누르면 나오게"] 그 신호가 나갈 때의 조합 % · 회색 선(100블록 평균) · 둘의 차이 · 전체 %
function mixLine(r) {
    if (r.cw == null) return '';
    const p = (v) => `${Math.round(v * 1000) / 10}%`;
    let s = `조합 ${p(r.cw)}`;
    if (r.c1 != null) { const d = Math.round((r.cw - r.c1) * 1000) / 10; s += ` · 회색선 ${p(r.c1)} · 차이 ${d > 0 ? '+' : ''}${d}%p`; }
    if (r.aw != null) s += ` · 전체 ${p(r.aw)}`;
    return s;
}
function tipOf(r) {
    const L = [`#${r.gid}${r.t ? ' · ' + hm(r.t) : ''}`];
    if (r.kind === 'down') { L.push(`다운 · 잔고 ${r.lost ?? '-'}C 잃음 (필요 ${r.need ?? '-'}C)`); return L.join('\n'); }
    const dirKo = r.dir === 'r' ? '역방향' : r.dir === 'n' ? '정방향' : '';
    if (r.kind === 'rest') {
        L.push(`쉼 — 안 걸었음${r.why ? ' (' + r.why + ')' : ''}`);
        L.push(`${dirKo ? dirKo + ' · ' : ''}걸었다면 ${colorKo(r.pick)} → 결과 ${colorKo(r.actual)} · ${r.win ? '성공' : '실패'}`);
        if (mixLine(r)) L.push(mixLine(r));
        L.push('잔고·성적에는 안 들어감');
        return L.join('\n');
    }
    if (r.hilo) {
        const favTxt = r.fav ? `정배 ${r.fav} ${r.fav === 'HI' ? r.rate_hi : r.rate_lo}배 · 역배 ${r.fav === 'HI' ? 'LO' : 'HI'} ${r.fav === 'HI' ? r.rate_lo : r.rate_hi}배` : `HI ${r.rate_hi ?? '-'}배 · LO ${r.rate_lo ?? '-'}배`;
        L.push(`직전 ${r.prev ?? '-'} → 나온 카드 ${r.actual ?? '-'}`);
        L.push(favTxt);
        L.push(`신호 ${r.pick} (${r.rate ?? '-'}배) · 건 금액 ${r.amount}C`);
    } else {
        L.push(`${dirKo ? dirKo + ' · ' : ''}신호 ${colorKo(r.pick)} → 결과 ${colorKo(r.actual)}`);
        L.push(`${r.step != null ? (r.win ? '성공 → 0단계' : r.step + '단계로') : ''} · 건 금액 ${r.amount}C`);
    }
    L.push(`${r.win ? '성공' : '실패'} ${r.delta >= 0 ? '+' : ''}${r.delta}C · 잔고 ${r.balance}C${r.down ? ' · 다운(충전)' : ''}`);
    if (!r.hilo && mixLine(r)) L.push(mixLine(r));
    return L.join('\n');
}
(function installTip() {
    if (window.__prTip) return;
    const tip = document.createElement('div'); tip.className = 'pr-tip'; tip.hidden = true; document.body.appendChild(tip); window.__prTip = tip;
    let cur = null;
    const show = (el) => {
        cur = el; tip.textContent = el.dataset.tip; tip.hidden = false;
        const r = el.getBoundingClientRect(); const w = tip.offsetWidth, h = tip.offsetHeight;
        let x = r.left + r.width / 2 - w / 2; x = Math.max(6, Math.min(x, window.innerWidth - w - 6));
        let y = r.top - h - 8; if (y < 6) y = r.bottom + 8;
        tip.style.left = x + 'px'; tip.style.top = y + 'px';
    };
    const hide = () => { cur = null; tip.hidden = true; };
    document.addEventListener('mouseover', (ev) => { const el = ev.target.closest?.('.pr-rec i[data-tip]'); if (el) show(el); });
    document.addEventListener('mouseout', (ev) => { if (ev.target.closest?.('.pr-rec i[data-tip]') && !window.matchMedia('(hover: none)').matches) hide(); });
    document.addEventListener('click', (ev) => { const el = ev.target.closest?.('.pr-rec i[data-tip]'); if (el) { if (cur === el && !tip.hidden) hide(); else show(el); ev.stopPropagation(); } else if (!ev.target.closest?.('.pr-tip')) hide(); }, true);
    document.addEventListener('scroll', hide, true);
})();

// [사용자 요청 2026-12-29] 실전 연결 카드: 연습 데스크 카드처럼 OX(최신 왼쪽·팝업)·보유·수익·지금 신호 — 단위는 원
const wonF = (n) => `${Math.round(Number(n) || 0).toLocaleString()}원`;
const cWon = (n) => `${(Number(n) || 0) >= 0 ? '+' : ''}${Math.round(Number(n) || 0).toLocaleString()}원`;
function liveTip(r) {
    const L = [`#${r.gid}${r.at ? ' · ' + hm(r.at / 1000) : ''}`];
    L.push(`직전 ${r.prev ?? '-'} → 나온 카드 ${r.actual || (r.result ? r.result : '아직')}`);
    if (r.rate_hi || r.rate_lo) L.push(r.fav ? `정배 ${r.fav} ${r.fav === 'HI' ? r.rate_hi : r.rate_lo}배 · 역배 ${r.fav === 'HI' ? 'LO' : 'HI'} ${r.fav === 'HI' ? r.rate_lo : r.rate_hi}배` : `HI ${r.rate_hi}배 · LO ${r.rate_lo}배`);
    L.push(`걸음 ${r.pick} (${r.rate ?? '-'}배) · ${(Math.round(Number(r.amount) / 100) / 100)}C${r.desk_amount != null && Math.round(r.desk_amount * 10000) !== Number(r.amount) ? ` (연습 ${r.desk_amount}C)` : ''}`);
    if (r.ghost) { L.length = 2; if (r.rate_hi || r.rate_lo) L.push(r.fav ? `정배 ${r.fav} ${r.fav === 'HI' ? r.rate_hi : r.rate_lo}배` : `HI ${r.rate_hi}배 · LO ${r.rate_lo}배`); L.push(`실전은 안 걸었음 — 연결한 연습기 기준 ${r.pick} (${r.rate ?? '-'}배)`); L.push(`걸었다면 ${r.win ? '성공' : '실패'} · 수익·건수에는 안 들어감`); return L.join('\n'); }
    if (r.sent === false) L.push('못 걸음');
    else if (r.delta == null) L.push('결과 대기');
    else L.push(`${r.win ? '성공' : '실패'} ${(Number(r.delta) >= 0 ? '+' : '')}${Math.round(Number(r.delta) / 100) / 100}C`);
    return L.join('\n');
}
function elapsed(since) {
    const s = Math.max(0, Math.floor(Date.now() / 1000 - (Number(since) || 0)));
    if (!since) return '0분';
    const h = Math.floor(s / 3600), mi = Math.floor((s % 3600) / 60);
    return h ? `${h}시간 ${mi}분` : `${mi}분`;
}
if (!window.__lvClock) {
    window.__lvClock = setInterval(() => document.querySelectorAll('.lv-clock').forEach((el) => { el.textContent = `⏱ ${elapsed(el.dataset.since)}`; }), 30000);
}
// [사용자 요청 2026-12-29] 버튼 누르면 뭐가 됐는지 바로 보이게: 카드 안 작은 토스트(3초) + 버튼 눌림 표시
window.lvToast = function lvToast(text, kind) {
    document.querySelectorAll('.lv-toast').forEach((e) => e.remove());
    const host = document.querySelector('.pr-real') || document.getElementById('m-practice') || document.body;
    const t = document.createElement('div'); t.className = `lv-toast ${kind || ''}`; t.textContent = text; host.appendChild(t);
    try { navigator.vibrate && navigator.vibrate(kind === 'err' ? [40, 40, 40] : 25); } catch (e) { /* 진동 없음 */ }
    setTimeout(() => t.remove(), 3200);
};
function liveCard(live) {
    // [사용자 요청 2026-12-29] 가독성: 신호는 아이콘(▲HI/▼LO/⏸), 금액은 C, 보유·세션·오늘·전체는 타일 4칸(겹치지 않게), 모바일 줄바꿈 없음
    const t = live.today || {}, a = live.total || {}, m = live.money || {}, s = live.signal || {};
    const C = (won) => `${(Math.round((Number(won) || 0) / 100) / 100).toLocaleString()}C`;
    const Cs = (won) => `${(Number(won) || 0) >= 0 ? '+' : '−'}${C(Math.abs(Number(won) || 0))}`;
    const lvAll = window.prOxOpen.has('__live');
    // [2027-01-01 20:30 사용자 "실전 OX 도 연결이 되어 있을 때 배팅 중이 아니라면 표시는 하되 흐리게 — 결과를 내가 알 수 있게"]
    //   live.ghost = 연결한 뒤 연습기는 걸었는데 실전은 안 건 판. 실제 건 판과 블록 번호순으로 섞어 흐린 O/X(gh) 로만 그린다(수익·건수 계산엔 없음).
    const rows = [...(live.rows || []), ...(live.ghost || [])].sort((a, b) => Number(a.gid) - Number(b.gid)).slice(lvAll ? -300 : -30).reverse();
    const ox = rows.map((r) => (r.ghost
        ? `<i class="${r.win ? 'po' : 'px'} gh" data-tip="${esc(liveTip(r))}">${r.win ? 'O' : 'X'}</i>`
        : `<i class="${r.sent === false ? 'pm' : r.delta == null ? 'pw' : (r.win ? 'po' : 'px')}" data-tip="${esc(liveTip(r))}">${r.sent === false ? '–' : r.delta == null ? '·' : (r.win ? 'O' : 'X')}</i>`)).join('')
        + `<button type="button" class="pr-oxbtn" data-lv-ox="1">${lvAll ? 'OX 접기' : 'OX 전체'}</button>`;
    const bot = m.running ? '켜짐' : (m.paused ? '일시정지' : '멈춤');
    const sigIcon = s.pick === 'HI' ? '<span class="lv-ico hi">▲<small>HI</small></span>' : s.pick === 'LO' ? '<span class="lv-ico lo">▼<small>LO</small></span>' : '<span class="lv-ico rest">⏸<small>쉼</small></span>';
    const chips = s.pick
        ? `<span class="lv-chip">직전 <b>${esc(s.prev || '?')}</b></span><span class="lv-chip">배당 <b>${s.rate}</b></span><span class="lv-chip gold">걸 금액 <b>${C(s.amount_won)}</b></span>${s.seq_loss ? `<span class="lv-chip">회수 대기 <b>${s.seq_loss}C</b></span>` : ''}`
        : `<span class="lv-chip">직전 <b>${esc(s.prev || '?')}</b></span><span class="lv-chip dim">${esc(s.why || '')}</span>`;
    // [2027-01-01 사용자 "실전 연결기 위에 카드 15개 나오게" · "배팅 중은 노란색, 맞았으면 초록색, 틀리면 빨간색 테두리"]
    //   최근 카드 15장 (최신이 맨 왼쪽). 맨 앞 한 칸은 '다음 판' 자리: 실제로 HL 을 걸어 둔 동안 노란 테두리(▲HI/▼LO).
    //   카드가 나오면 그 판에 실제로 건 기록으로 초록(성공)/빨강(실패) 테두리. 안 건 판은 테두리 없음. 3·4·5(▲)·J·Q·K(▼)는 작은 화살표.
    const betOf = new Map((live.rows || []).filter((r) => r.sent !== false).map((r) => [Number(r.gid), r]));
    const cs = live.cards || [];
    const nextGid = cs.length ? Number(cs[0].gid) + 1 : 0;
    const nb = betOf.get(nextGid);
    const nextSlot = nb && nb.delta == null
        ? `<span class="lv-card next bet" data-tip="#${String(nextGid).slice(-3)} ${esc(nb.pick || '')} 걸어 둠 · 결과 대기"><b>${nb.pick === 'HI' ? '▲' : nb.pick === 'LO' ? '▼' : '?'}</b><i>${esc(nb.pick || '')}</i></span>`
        : `<span class="lv-card next" data-tip="#${String(nextGid).slice(-3)} 다음 판 · 건 것 없음"><b>·</b></span>`;
    const cardStrip = cs.length ? `<div class="lv-cards" title="최근 카드 15장 · 최신이 맨 왼쪽">${nextSlot}${cs.map((c) => {
        const r = betOf.get(Number(c.gid));
        const st = !r ? '' : (r.delta == null ? ' bet' : (Number(r.delta) > 0 ? ' won' : ' lost'));
        const tip = `#${String(c.gid || '').slice(-3)}${r ? ` · ${esc(r.pick || '')} ${r.delta == null ? '결과 대기' : (Number(r.delta) > 0 ? '성공' : '실패')}` : ''}`;
        if (c.joker) return `<span class="lv-card jk${st}" data-tip="${tip} STALE">ST</span>`;
        const n = Number(c.number); const spot = [3, 4, 5].includes(n) ? '▲' : ([11, 12, 13].includes(n) ? '▼' : '');
        return `<span class="lv-card ${c.color === 'RED' ? 'r' : 'b'}${st}" data-tip="${tip}"><b>${esc(c.label || String(c.number || '?'))}</b><i>${esc(c.suit || '')}</i>${spot ? `<u>${spot}</u>` : ''}</span>`;
    }).join('')}</div>` : '';
    return `${cardStrip}<div class="pr-desk pr-real">
        <div class="pr-head"><b>실전 · ${live.no ? `<span class="pr-no hl">${esc(live.no)}</span> ` : ''}${esc(live.desk)}</b><span class="pr-badge ${!live.paused ? 'on' : ''}">HL ${live.paused ? '정지' : '켜짐'}</span><span class="pr-badge ${m.running ? 'on' : ''}">색 ${m.running ? '켜짐' : '꺼짐'}</span><span class="lv-clock" data-since="${live.since || 0}">⏱ ${elapsed(live.since)}</span></div>
        ${live.stopped ? `<div class="lv-note on">⏹ ${esc(live.stopped)} — 봇을 멈췄어요. 다시 하려면 리셋하거나 목표를 바꾸고 ▶ 재개</div>` : ''}
        <div class="lv-sig">${sigIcon}<div class="lv-chips"><div class="lv-gid">#${String(s.gid || '').slice(-3)} 블록</div>${chips}</div></div>
        <div class="lv-tiles">
            <div class="lv-tile"><small>보유</small><b>${m.tableMoney != null ? C(m.tableMoney) : '-'}</b></div>
            <div class="lv-tile"><small>색 세션</small><b class="${(m.sessionProfit || 0) >= 0 ? 'up' : 'dn'}">${m.sessionProfit != null ? Cs(m.sessionProfit) : '-'}</b><em>색 봇 수익 (HL 제외)</em></div>
            <div class="lv-tile"><small>오늘</small><b class="${(t.pl || 0) >= 0 ? 'up' : 'dn'}">${Cs(t.pl)}</b><em>${t.wins || 0}/${t.done || 0}${t.rate != null ? ` · ${t.rate}%` : ''}</em></div>
            <div class="lv-tile"><small>연결 후${live.target ? ` · 목표 ${live.target}C` : ''}</small><b class="${(a.pl || 0) >= 0 ? 'up' : 'dn'}">${Cs(a.pl)}</b><em>${a.wins || 0}/${a.done || 0}${live.target ? ` · ${Math.min(100, Math.max(0, Math.round((a.pl || 0) / (live.target * 10000) * 100)))}%` : ''}</em>${live.target ? `<i class="lv-bar"><i style="width:${Math.min(100, Math.max(0, (a.pl || 0) / (live.target * 10000) * 100))}%"></i></i>` : ''}</div>
        </div>
        <div class="lv-meta"><span>최장 연속 실패 <b>${t.max_lose || 0}</b></span><span>지금 연속 실패 <b>${a.lose_run || 0}</b></span><span>오늘 최대 <b>${C(t.max_amt)}</b></span><span>건 <b>${t.bets || 0}</b></span></div>
        <div class="pr-rec">${ox || '<small>아직 건 판 없음</small>'}</div>
        <div class="pr-legend">최신이 맨 왼쪽 · <i class="po">O</i> 성공 · <i class="px">X</i> 실패 · <i class="pw">·</i> 대기 · <i class="pm">–</i> 못 걸음 · <i class="po gh">O</i><i class="px gh">X</i> 흐린 칸 = 안 건 판(연습기 기준 결과, 수익엔 안 들어감) · 칸을 누르면 상세</div>
        <div class="lv-cap">
            <label>연패 한도 <select id="lv-cap">${Object.keys(live.cap_table || {}).map((n) => { const c = live.cap_table[n]; return `<option value="${n}" ${Number(live.cap) === Number(n) ? 'selected' : ''}>${n}단계 — 최대 ${c.amts[c.amts.length - 1]}C · 합 ${c.total}C</option>`; }).join('')}</select></label>
            <small>${live.cap ? `${live.cap}연패면 포기하고 0.5C부터 · 금액은 배당 ${(live.cap_table?.[live.cap] || {}).rate}(가장 낮은 배당) 기준 최악치` : ''}${live.cap_default && Number(live.cap) !== Number(live.cap_default) ? ` · 데스크 기본 ${live.cap_default}단계` : ''}</small>
        </div>
        <div class="lv-goal">
            <label>목표 <input type="number" step="0.5" min="0" id="lv-target" value="${live.target || ''}" placeholder="C"></label>
            <label>한도 <input type="number" step="0.5" min="0" id="lv-limit" value="${live.limit || ''}" placeholder="C"></label>
            <button type="button" class="lv-mini" id="lv-goal-save">저장</button>
            <button type="button" class="lv-mini" id="lv-book" title="지금 세션 수익을 장부에 적고 0부터">📒 수익 저장</button>
            <button type="button" class="lv-mini warn" id="lv-reset">금액 리셋</button>
        </div>
        ${(live.books || []).length ? `<details class="lv-books"><summary>HL 장부 ${live.books.length}건 · 합계 ${(() => { const s = live.books.reduce((a, b) => a + (Number(b.pl) || 0), 0); return `<b class="${s >= 0 ? 'up' : 'dn'}">${Cs(s)}</b>`; })()}</summary>${live.books.slice().reverse().map((b) => { const d = new Date(b.since * 1000), u = new Date(b.until * 1000); const f = (x) => `${String(x.getHours()).padStart(2, '0')}:${String(x.getMinutes()).padStart(2, '0')}`; return `<div class="lv-bk"><span>${d.getMonth() + 1}/${d.getDate()} ${f(d)}~${f(u)}</span><span class="dim">${esc(b.desk || '')}${b.note ? ' · ' + esc(b.note) : ''}</span><span>${b.wins}/${b.bets}</span><b class="${b.pl >= 0 ? 'up' : 'dn'}">${Cs(b.pl)}</b></div>`; }).join('')}</details>` : ''}
        <div class="lv-btns">
            ${live.paused ? `<button type="button" class="lv-btn go" data-hl-act="resume">▶ HL 재개</button>`
                          : `<button type="button" class="lv-btn stop" data-hl-act="pause">⏹ HL 바로 정지</button><button type="button" class="lv-btn ${live.stop_after_win ? 'on blink' : ''}" data-hl-act="${live.stop_after_win ? 'winStop_off' : 'winStop_on'}">${live.stop_after_win ? '✓ HL 회수 끝나면 정지' : 'HL 회수 끝나면 정지'}</button>`}
        </div>
        <div class="lv-hint">이 버튼은 <b>HL만</b> · 색은 모바일 START/STOP ON WIN · 지금 색 채굴 ${m.running ? '<b>켜짐</b>' : '꺼짐'}${m.computer ? ' · ' + esc(m.computer) : ''}</div>
    </div>`;
}

window.practiceHtml = function practiceHtml(d) {
    const c = (v) => `${v >= 0 ? '+' : ''}${Number(v).toFixed(1)}C`;
    const desks = d.desks || [];
    // 오늘 순위: 다운 적은 순 → 최장 연속 실패 짧은 순 → 수익 많은 순 (탭마다 따로)
    const byRank = (a, b) => ((a.today?.downs || 0) - (b.today?.downs || 0)) || ((a.today?.max_lose || 0) - (b.today?.max_lose || 0)) || ((b.today?.pl || 0) - (a.today?.pl || 0));
    const tableOf = (list, kind) => `<div class="pr-help">${kind === 'hl'
        ? '돈을 안 걸고, HL 데스크마다 <b>자기 규칙</b>대로 가상으로 걸어 봅니다. 포기(다운)가 적은 순으로 보세요.'
        : '돈을 안 걸고, 각 데스크가 <b>자기 설정</b>대로 가상으로 걸어 봅니다. <b class="pr-fx">고정</b> 데스크는 서버 옵션을 바꿔도 안 따라가고 정해 둔 조합 하나로만 갑니다(봇 금액표 8단계). 나머지는 "지금 서버 설정에서 한 가지만 다르게".'}</div>
        <table class="pr-rank"><thead><tr><th>#</th><th>데스크 (설정)</th><th>오늘</th><th>다운</th><th>최장</th></tr></thead><tbody>
        ${list.slice().sort(byRank).map((x, i) => `<tr class="${x.preset === 'server' ? 'srv' : ''}"><td>${i + 1}</td><td><b>${noTag(x)} ${esc(x.title || x.name)}</b>${x.fixed ? ' <b class="pr-fx">고정</b>' : ''}${oldTag(x)}<br><small>${esc(x.preset_label || '')}</small></td><td class="${(x.today?.pl || 0) >= 0 ? 'up' : 'dn'}">${c(x.today?.pl || 0)}</td><td>${x.today?.downs || 0}</td><td>${x.today?.max_lose || 0}</td></tr>`).join('')}
        </tbody></table>
        <div class="pr-legend">최근 30판 (최신이 맨 왼쪽): <i class="po">O</i> 성공 · <i class="px">X</i> 실패 · <i class="pd">D</i> 다운(충전) · 칸을 누르면 카드·배당·금액<br>rb-17·18: <i class="po dn">O</i> 정방향(노란 테두리) · <i class="po dr">O</i> 역방향(보라 테두리) · <i class="po gh dn">O</i><i class="px gh dr">X</i> 흐린 칸 = 쉰 판(걸었다면 났을 결과, 성적엔 안 들어감) · 다른 연습기는 쉰 판을 안 그림</div>`;
    const cardOf = (x) => {
        const t = x.today || {};
        const rec = (x.rest ? withBlanks(withRest(x)).slice(-45) : withRest(x).slice(-30)).reverse().map((r) => cellHtml(r, tipOf)).join('');
        const days = Object.keys(x.days || {}).sort().slice(-5).reverse().map((k) => `<div class="pr-day"><span>${k.slice(5)}</span><span>${c(x.days[k].pl)} · 다운 ${x.days[k].downs} · 최장 ${x.days[k].max_lose}</span></div>`).join('');
        return `<div class="pr-desk ${x.preset === 'server' ? 'srv' : ''}" data-name="${x.name}">
            <div class="pr-head"><b>${noTag(x)} ${esc(x.title || x.name)}</b>${x.fixed ? ' <b class="pr-fx">고정</b>' : ''}${oldTag(x)} <em class="pr-on ${x.on ? 'on' : ''}">${x.on ? '연습 중' : '멈춤'}</em> <span class="pr-bal ${x.total_pl >= 0 ? 'up' : 'dn'}">${Number(x.balance).toFixed(1)}C</span></div>
            <div class="pr-set"><b>${x.preset_label || '지금 설정 그대로'}</b></div>
            ${(x.spec || []).length ? `<dl class="pr-spec">${x.spec.map(([k, v]) => `<dt class="k-${k === '채굴' ? 'mine' : k === '부스트' ? 'boost' : k === '쉼' ? 'rest' : 'stage'}">${esc(k)}</dt><dd>${esc(v)}</dd>`).join('')}</dl>` : ''}
            ${x.preset_desc ? `<details class="pr-why"><summary>만든 이유·계산</summary><div>${x.preset_desc}</div></details>` : ''}
            ${x.pyo_log ? `<div class="pr-row pr-pyo"><span>방향</span><span>${x.pyo_now ? (x.pyo_now.recv ? '역방향' : '정방향') : '-'}</span><span>${x.pyo_now ? (x.pyo_now.by_rule ? '규칙이 잡은 방향' : '화살표(바탕) 그대로') : '아직 계산 전'}</span></div>
            <details class="pr-why pr-pyolog"><summary>규칙이 한 일 (최근 ${x.pyo_log.length}건)</summary><div>${x.pyo_log.length ? [...x.pyo_log].reverse().map((e) => `<p><b>${esc(e.at || '')}</b> ${esc(String(e.gid).slice(-3))} · ${esc(e.ev)} <small>${esc(e.why || '')}</small></p>`).join('') : '<small>아직 없음</small>'}</div></details>` : ''}
            <div class="pr-row"><span>오늘</span><span class="${t.pl >= 0 ? 'up' : 'dn'}">${c(t.pl || 0)}</span><span>성공 ${t.wins || 0}/${t.bets || 0} · 다운 ${t.downs || 0} · 최장 연속 실패 ${t.max_lose || 0}</span></div>
            <div class="pr-row"><span>지금</span><span>${x.step}단계</span><span>다음 ${x.next_amount ?? '-'}C 걸 차례 · 연속 실패 ${x.lose_run}</span></div>
            ${x.max_amt ? `<div class="pr-row"><span>깊이</span><span>오늘 최대 ${x.today?.max_amt ?? 0}C</span><span>전체 최대 ${x.max_amt}C · 회수 대기 ${x.seq_loss}C</span></div>` : ''}
            ${(x.seqs && x.seqs.length) || x.cur_seq ? `<div class="pr-seqs"><b>연패별 금액</b>${x.cur_seq ? `<div class="pr-seq now">진행 중: ${x.cur_seq.amts.join(' → ')}C <small>(${x.cur_seq.cards.join(' · ')})</small></div>` : ''}${[...x.seqs].reverse().filter((s) => s.amts.length > 1 || s.down).slice(0, 8).map((s) => `<div class="pr-seq ${s.down ? 'dn' : ''}">${s.amts.join(' → ')}C ${s.down ? (s.giveup ? '✗ 포기 ' : '✗ 다운 ') + s.pl + 'C' : '✓ ' + (s.pl >= 0 ? '+' : '') + s.pl + 'C'} <small>(${s.cards.join(' · ')})</small></div>`).join('') || '<div class="pr-seq"><small>아직 2단계 이상 간 연패 없음</small></div>'}</div>` : ''}
            <div class="pr-row"><span>누적</span><span>${c(x.total_pl)}</span><span>${x.wins}/${x.bets} · 다운 ${x.downs}번(충전 ${x.refills || 0}) · 최장 ${x.max_lose}</span></div>
            <div class="pr-rec">${rec || '<small>아직 기록 없음</small>'}<button type="button" class="pr-oxbtn" data-pr-ox="${esc(x.name)}">${window.prOxOpen.has(x.name) ? 'OX 접기' : 'OX 전체'}</button></div>
            <div class="pr-rec pr-oxall" id="pr-oxall-${esc(x.name)}" ${window.prOxOpen.has(x.name) ? '' : 'hidden'}>${window.prOxOpen.has(x.name) ? oxAllHtml(window.prOxCache[x.name] || [], tipOf) : ''}</div>
            ${days}
            <div class="pr-btns"><button type="button" class="${x.on ? 'stop' : 'go'}" data-pr-run="${x.name}" data-on="${x.on ? '0' : '1'}">${x.on ? '연습 멈춤' : '연습 시작'}</button><button type="button" data-pr-reset="${x.name}">100C부터 다시</button>${desks.length > 1 ? `<button type="button" data-pr-del="${x.name}">지우기</button>` : ''}</div>
        </div>`;
    };
    const opts = (d.presets || []).map((p) => `<option value="${p.key}">${p.label} — ${p.desc}</option>`).join('');
    const allOn = desks.some((x) => x.on);
    const bulk = `<div class="pr-bulk"><button type="button" id="pr-reset-all">전체 리셋 (100C부터)</button><button type="button" id="pr-run-all" data-on="${allOn ? '0' : '1'}">${allOn ? '전체 멈춤' : '전체 재개'}</button></div>`;
    // [사용자 요청 2026-12-29] HL 실전 연결: HL 데스크 하나를 골라 봇이 그 데스크의 신호·금액 그대로 걸게 함
    const live = d.live || {};
    const hiloDesks = desks.filter((x) => x.kind === 'hl' || String(x.preset || '').startsWith('hilo'));
    const rbDesks = desks.filter((x) => !hiloDesks.includes(x));
    const liveBox = hiloDesks.length ? `<div class="pr-live ${live.desk ? 'on' : ''}"><b>HL 실전 연결</b>
        <select id="pr-live-desk"><option value="">연결 안 함 (봇은 색만)</option>${hiloDesks.map((x) => `<option value="${esc(x.name)}" ${live.desk === x.name ? 'selected' : ''}>${esc(x.no || '?')} ${esc(x.title || x.name)}${x.old_no ? ` (옛 ${esc(x.old_no)}번)` : ''} — ${esc(x.preset_label || '')}</option>`).join('')}</select><button type="button" id="pr-live-apply">연결</button>
        <div class="pr-live-note">${live.desk ? `연결 중: <b>${esc(live.desk)}</b> · 이 데스크가 거는 판에 같은 금액(C×1만원)으로 HI/LO를 겁니다. <b>HL 켜고 끄기는 이 카드</b>, <b>색은 모바일 START</b> — 둘 다 켜면 한 판에 둘 다, 하나만 켜면 그것만. 오늘 실제 ${live.today?.bets || 0}건 ${(live.today?.pl || 0) >= 0 ? '+' : ''}${live.today?.pl || 0}C` : '연결하면 봇이 색 대신 그 데스크의 HL 신호를 따라갑니다. 봇 멈춘 상태에서 바꾸세요.'}</div>
        ${live.desk ? liveCard({ ...live, no: (desks.find((x) => x.name === live.desk) || {}).no }) : ''}
        ${false && live.desk && live.signal ? `<div class="pr-live-now">지금 신호 #${String(live.signal.gid || '').slice(-3)} · 직전 ${esc(live.signal.prev || '?')} → ${live.signal.pick ? `<b>${live.signal.pick} ${live.signal.rate}배 · ${live.signal.amount}C(${(live.signal.amount_won || 0).toLocaleString()}원)</b>` : `쉼 (${esc(live.signal.why || '')})`}${live.signal.seq_loss ? ` · 회수 대기 ${live.signal.seq_loss}C` : ''}</div>` : ''}
        ${live.desk && (live.rows || []).length ? `<div class="pr-live-rows">${[...live.rows].reverse().slice(0, 8).map((r) => `<span class="${r.result ? (Number(r.delta) > 0 ? 'po' : 'px') : ''}">#${String(r.gid).slice(-3)} ${r.pick} ${Math.round(r.amount / 100) / 100}C${r.result ? ` → ${r.result} ${Number(r.delta) > 0 ? '성공 +' : '실패 '}${Math.round(Number(r.delta) / 100) / 100}C` : (r.sent === false ? ' 못 걸음' : ' 걸림 · 결과 대기')}</span>`).join('')}</div>` : ''}
    </div>` : '';
    const tab = window.prTab === 'hl' ? 'hl' : 'rb';
    const tabs = `<div class="pr-tabs"><button type="button" data-pr-tab="rb" class="${tab === 'rb' ? 'on' : ''}">RB <small>${rbDesks.length}</small></button><button type="button" data-pr-tab="hl" class="${tab === 'hl' ? 'on' : ''}">HL <small>${hiloDesks.length}</small>${live.desk ? ' <i class="pr-dot"></i>' : ''}</button></div>`;
    const addBox = `<div class="pr-new"><select id="pr-preset">${opts}</select><button type="button" id="pr-add">이 설정으로 데스크 추가</button><small>이름은 자동(설정 이름) · 100C. 번호는 색 데스크 rb-, HL 데스크 hl- 로 자동.</small></div>`;
    return tabs + bulk
        + `<div class="pr-pane" data-pane="rb" ${tab === 'rb' ? '' : 'hidden'}>${tableOf(rbDesks, 'rb')}${rbDesks.map(cardOf).join('')}</div>`
        + `<div class="pr-pane" data-pane="hl" ${tab === 'hl' ? '' : 'hidden'}>${liveBox}${tableOf(hiloDesks, 'hl')}${hiloDesks.map(cardOf).join('')}</div>`
        + addBox;
};
