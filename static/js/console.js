// [사용자 요청 2026-12-22] /console: 채굴기 콘솔 모양 모바일 화면. 간단 조작 + 지금 상황만 (상세 설정은 /m).
// 화면 글자는 남이 봐도 채굴기처럼 영어 채굴 용어로. 위장 모드면 숫자·금액을 모두 감춘다.
import { apply, getState, subscribe, serverNowSec } from './store.js';
import { connect } from './realtime.js';
import { fillStrip } from './views/strip-graph.js';

const $ = (id) => document.getElementById(id);
const esc = (s) => String(s ?? '').replace(/[&<>"']/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
const C = (won) => `${(Math.round((Number(won) || 0) / 100) / 100).toFixed(2)}C`;   // 1C = 10,000원
const SC = (won) => { const n = Number(won) || 0; return `${n > 0 ? '+' : n < 0 ? '−' : ''}${C(Math.abs(n))}`; };
const pct = (r) => (r == null || !Number.isFinite(r) ? '-' : `${Math.round(r * 100)}`);
const COLOR = { RED: 'RUBY', BLACK: 'ONYX' };
const kst = (sec) => new Date(sec * 1000 + 9 * 3600 * 1000).toISOString().slice(11, 19);

let desk = null;
let rounds = [];          // /api/pattern-rounds (오래된 것 → 최신)
let bets = new Map();     // gid → 실제 배팅 기록
let openKey = null;
let stealth = false;
let busy = false;
const arm = { key: null, timer: null };
try { stealth = localStorage.getItem('cn-stealth') === '1'; } catch (e) { stealth = false; }

// ---------- 데이터 ----------
function ox() { return getState().prediction?.ox_panels || {}; }
function rule(key) { return (ox().rules || []).find((r) => r.key === key) || {}; }
function arrowPct() { const v = Number(rule('arrow_pct').value); return Number.isFinite(v) && v > 0 ? v : 7; }
function laneRev() { const o = ox(); const pr = o.pick_recv; return pr !== undefined && pr !== null ? !!pr : !!o.receiver?.on; }

let flash = null;            // 방금 나온 내 결과 (몇 초 크게)
const pending = new Map();   // 지금 걸린 신호 (결과 나오면 기록보다 먼저 로그에 찍음): gid → {color, lane, power, level}
const flashed = new Set();
let lateTimer = null;
function resultMap() {
    const m = new Map();
    (getState().results || []).forEach((c) => m.set(Number(c.gameID), c.joker ? 'JOKER' : c.color));
    return m;
}
function actualOf(r, rm) {
    const a = rm.get(Number(r.gid));
    if (a) return a;
    const b = bets.get(Number(r.gid));
    if (b && b.result) return b.result;
    return r.actual || null;
}
async function loadRounds(again = true) {
    if (again) { clearTimeout(lateTimer); lateTimer = setTimeout(() => loadRounds(false), 4000); }   // 서버 기록이 늦게 붙는 경우
    try {
        const d = await (await fetch('/api/pattern-rounds?limit=160', { cache: 'no-store' })).json();
        if (d && Array.isArray(d.rows)) rounds = d.rows.filter((r) => r && r.gid).sort((a, b) => a.gid - b.gid);
    } catch (e) { /* 다음 블록에 다시 */ }
    try {
        const d = await (await fetch('/api/bet-log', { cache: 'no-store' })).json();
        const m = new Map();
        const list = (d.rows || []).filter((r) => r.color && r.gameID && r.kind !== 'event').sort((a, b) => a.at - b.at);
        // 부스트 단계: 기록의 step 은 결과 뒤 단계 → 실패면 그 값, 성공이면 바로 앞 실패 단계 + 1
        let prevStep = 0;
        list.forEach((r) => {
            const step = Math.floor(Number(r.step) || 0);
            if (!r.result) { m.set(Number(r.gameID), { ...r, level: step + 1 }); return; }   // 결과 전: step = 지금까지 연속 실패 수
            const lose = r.result !== r.color;
            m.set(Number(r.gameID), { ...r, level: lose ? Math.max(1, step) : prevStep + 1 });
            prevStep = lose ? step : 0;
        });
        bets = m;
        const latest = Number(getState().latest_round);
        const b = m.get(latest);
        if (b && b.result && (!flashed.has(latest) || (flash && flash.gid === latest && Date.now() < flash.until))) {
            flashed.add(latest);
            const win = b.result === b.color;
            flash = { until: Date.now() + 6000, cls: b.result === 'JOKER' ? 'k-j' : win ? 'k-g' : 'k-r',
                text: b.result === 'JOKER' ? `STALE ${SC(Number(b.delta) || -(Number(b.amount) || 0))}` : win ? `HIT ${SC(Number(b.delta) || 0)}` : `MISS ${SC(-(Number(b.amount) || 0))}`, gid: latest };
        }
    } catch (e) { /* 다음 블록에 다시 */ }
    renderAll();
}

// 대기 이유(서버 한글) → 채굴기 말투
function idleWhy(why) {
    const w = String(why || '');
    let m;
    if ((m = w.match(/마틴\s*(\d+)연패 쉼 · 가상 (\d+)\/(\d+)승 · 최대 (\d+)판/))) return { key: 'idle', post: ` · boost rest L${m[1]} · v-hit ${m[2]}/${m[3]} · ≤${m[4]}`, k: 'k-c' };
    if ((m = w.match(/교체 직후 쉼 · (\d+)/))) return { key: 'idle', post: ` · warmup ${m[1]} left`, k: 'k-y' };
    if ((m = w.match(/흔들림 쉼 · (\d+)/))) return { key: 'idle', post: ` · shake rest ${m[1]}`, k: 'k-y' };
    if ((m = w.match(/엇박자 쉼 · 최근 (\d+)블록 방향 (\d+)번/))) return { key: 'idle', post: ` · whipsaw ${m[2]}x/${m[1]}`, k: 'k-y' };
    if ((m = w.match(/엇박자 강화 쉼 · 최근 (\d+)번 중 (\d+)번/))) return { key: 'idle', post: ` · cold rig ${m[2]}/${m[1]}`, k: 'k-y' };
    if ((m = w.match(/긴 교차 쉼 · (\d+)블록/))) return { key: 'idle', post: ` · chop zone ${m[1]} left`, k: 'k-y' };
    if ((m = w.match(/시간 쉼 · (\S+) \((\d+)분/))) return { key: 'idle', post: ` · time rest ${m[1]} ${m[2]}m`, k: 'k-y' };
    if ((m = w.match(/장줄 쉼 · (RED|BLACK) (\d+)장/))) return { key: 'idle', post: ` · long line ${m[1] === 'RED' ? 'RUBY' : 'ONYX'} x${m[2]}`, k: 'k-y' };
    if ((m = w.match(/장줄 끝 · 교차 구간 쉼 (\d+)/))) return { key: 'idle', post: ` · after long line ${m[1]} left`, k: 'k-y' };
    if (/긴 퐁당/.test(w)) return { key: 'idle', post: ' · long chop', k: 'k-y' };
    if (/줄 역배팅/.test(w)) return { key: 'idle', post: ' · line guard', k: 'k-y' };
    if (/퐁당 분석기/.test(w)) return { key: 'idle', post: ' · chop-only rig waiting', k: 'k-y' };
    if (/쉬는 구간/.test(w)) return { key: 'idle', post: ' · chop guard', k: 'k-y' };
    if (/동점/.test(w)) return { key: 'idle', post: ' · tie', k: 'k-d' };
    if (/신호 낸 채굴기 없음/.test(w)) return { key: 'idle', post: ' · no rig signal', k: 'k-d' };   // [2027-01-01] 쉼 문구가 실제 이유를 말하게 바뀜
    if (/종합 규칙|채굴기 1개뿐|앞서야 검|이상이어야 검|3개 중 2:1|전부 같은 색|안 검\)/.test(w)) return { key: 'idle', post: ' · split / no consensus', k: 'k-d' };
    if (/교체완료/.test(w)) return { key: 'idle', post: ' · pick off (repick done)', k: 'k-r' };
    if (/MANUAL/.test(w)) return { key: 'manual', post: ' · waiting for your pick', k: 'k-j' };
    if (/승률|멈춤/.test(w)) return { key: 'idle', post: ' · sensor hold', k: 'k-y' };
    return { key: 'idle', post: '', k: 'k-d' };
}

// 채굴기 1~5: 지금 세트(since 이후) 성공률·튐·같은 방향
function rigStats() {
    const since = Number(ox().daily_since) || 0;
    const rows = rounds.filter((r) => r.gid >= since && (r.actual === 'RED' || r.actual === 'BLACK'));
    const out = [];
    for (let i = 1; i <= 5; i += 1) {
        const seq = []; const agree = [];
        rows.forEach((r) => {
            const c = r[`raw${i}`];
            if (c !== 'RED' && c !== 'BLACK') return;
            seq.push(c === r.actual);
            const others = [1, 2, 3, 4, 5].filter((j) => j !== i).map((j) => r[`raw${j}`]).filter((x) => x === 'RED' || x === 'BLACK');
            const red = others.filter((x) => x === 'RED').length; const blk = others.length - red;
            if (others.length && red !== blk) agree.push(c === (red > blk ? 'RED' : 'BLACK'));
        });
        const flips = seq.slice(1).filter((x, k) => x !== seq[k]).length;
        out.push({ n: seq.length, hit: seq.length ? seq.filter(Boolean).length / seq.length : null,
            flip: seq.length > 1 ? flips / (seq.length - 1) : null, sync: agree.length ? agree.filter(Boolean).length / agree.length : null });
    }
    return { rigs: out, blocks: rows.length };
}

function laneHit(n = 30) {
    const rows = rounds.filter((r) => r.actual === 'RED' || r.actual === 'BLACK').slice(-n);
    const rate = (key) => { const s = rows.filter((r) => r[key] === 'RED' || r[key] === 'BLACK'); return s.length ? s.filter((r) => r[key] === r.actual).length / s.length : null; };
    return { fwd: rate('normal'), rev: rate('recv'), live: rate('pick') };
}

function shape() {
    const cols = (getState().results || []).filter((c) => !c.joker && (c.color === 'RED' || c.color === 'BLACK')).slice(0, 30).map((c) => c.color);
    const runs = []; let cur = 1;
    for (let i = 1; i < cols.length; i += 1) { if (cols[i] === cols[i - 1]) cur += 1; else { runs.push(cur); cur = 1; } }
    if (cols.length) runs.push(cur);
    const tot = cols.length || 1;
    const share = (f) => Math.round(runs.filter(f).reduce((s, r) => s + r, 0) / tot * 100);
    return { line: share((r) => r >= 5), short: share((r) => r >= 3 && r <= 4), chop: share((r) => r === 1) };
}

function missNow() { return Math.max(0, Math.floor(Number(desk?.martinStep) || 0)); }
function nextPower() {
    if (!desk) return null;
    const base = Math.floor(Number(desk.betAmount)) || 0;
    if (desk.betMode !== 'martin') return base || null;
    const step = missNow();
    if (desk.martinCustom && Array.isArray(desk.martinPlan)) {
        const n = Number(desk.martinPlan[step]) || 0;
        if (n > 0) return n;
    }
    const amt = base * (2 ** step);
    return Number.isFinite(amt) && amt > 0 ? amt : null;
}

// ---------- 그리기 ----------
function renderCards() {
    const cards = (getState().results || []).slice(0, 15);
    $('cn-cards').innerHTML = cards.map((c) => `<span class="cn-card ${c.joker ? 'j' : c.color === 'RED' ? 'r' : ''}"></span>`).join('');
    $('cn-cards-lab').textContent = stealth ? 'POOL BLOCKS' : 'LAST 15 · RUBY / ONYX';
}

function renderOx() {
    const tb = ox().top_board || {};
    const cells = tb.cells || []; const kind = tb.kind || []; const bet = tb.bet || []; const gids = tb.gids || [];
    const jok = new Set((getState().results || []).filter((c) => c.joker).map((c) => Number(c.gameID)));
    const out = [];
    for (let i = cells.length - 1; i >= 0 && out.length < 50; i -= 1) {   // 왼쪽 = 최신
        const c = cells[i]; let cls = 'cn-c';
        if (jok.has(Number(gids[i]))) cls += ' j';
        else if (c === 'O' || c === 'X') {
            cls += c === 'O' ? ' o' : ' x';
            if (kind[i] === 'r') cls += ' rv';
            if (kind[i] === 'v') cls = `cn-c v${c === 'O' ? ' o p' : ' x p'}`;
            else if (kind[i] === 'g') cls = `cn-c g${c === 'O' ? ' o p' : ' x p'}`;   // [2027-01-01] 쉼으로 안 건 판 (흐리게)
            else if (!bet[i]) cls += ' p';
        }
        out.push(`<span class="${cls}"></span>`);
    }
    $('cn-ox').innerHTML = out.join('');
    $('cn-ox-lab').textContent = stealth ? 'SHARE MAP' : `SHARE MAP · ${out.length} jobs`;
}

function fakeLines(n) {
    const rows = rounds.slice(-n);
    const out = [];
    rows.forEach((r, i) => {
        const h = (r.gid * 2654435761) % 1000;
        out.push(['k-c', `ETH: ${kst(r.t || 0)} - New job from asia.srx-pool.net:20535`]);
        if (i % 3 === 0) out.push(['k-c', `ETH - Total Speed: ${(105 + h / 500).toFixed(3)} Mh/s, Total Shares: ${100 + i}, Rejected: 0`]);
        if (i % 2 === 0) out.push(['k-g', `ETH: Share accepted (${240 + (h % 90)} ms)!`]);
        if (i % 5 === 0) out.push(['k-m', `GPU0 t=${50 + (h % 6)}C fan=100%, GPU1 t=${51 + (h % 5)}C fan=100%, GPU2 t=${47 + (h % 4)}C fan=100%`]);
    });
    return out;
}

function realLines(n) {
    const out = [];
    const { rigs } = rigStats();
    out.push(['k-m', `RIG ${rigs.map((g, i) => `${i + 1}:t=${g.hit == null || g.n < 5 ? '--' : pct(g.hit)}C`).join(' ')} fan=100%`]);
    const rm = resultMap();
    rounds.slice(-n).forEach((r) => {
        out.push(['k-c', `SRX: ${kst(r.t || 0)} - New job #${r.gid}`]);
        const b = bets.get(Number(r.gid));
        const act = actualOf(r, rm);
        const joker = act === 'JOKER' || (b && b.result === 'JOKER');
        const pick = (b && b.color) || r.pick;
        if (pick === 'RED' || pick === 'BLACK') {
            const lane = r.pick_recv ? 'REV' : 'FWD';
            const pw = b ? `${C(b.amount)} | Boost: L${b.level || 1}` : 'paper';
            out.push(['k-y', `SC - Signal: ${COLOR[pick]} | Lane: ${lane} | Power: ${pw}`]);
            if (joker) out.push(['k-j', `SRX: Stale share - orphan block #${r.gid}${b ? ` (${SC(Number(b.delta) || -(Number(b.amount) || 0))})` : ''}`]);
            else if (act === 'RED' || act === 'BLACK') {
                const win = pick === act;
                const amt = b ? ` (${win ? SC(Number(b.delta) || 0) : SC(-(Number(b.amount) || 0))})` : ' (paper)';
                out.push([win ? 'k-g' : 'k-r', `SRX: Share ${win ? 'accepted' : 'rejected'}${amt}`]);
            } else out.push(['k-d', 'SRX: waiting for share result…']);
        } else {
            const iw = idleWhy(r.why);
            out.push(['k-d', `SRX: Idle${iw.post.replace(/^ ·/, ' -')}`]);
            if (joker) out.push(['k-j', `SRX: Stale share - orphan block #${r.gid}`]);
        }
    });
    // 서버 블록 기록보다 먼저 들어온 실제 채굴(방금 건 것)도 바로 보여 준다
    const lastGid = rounds.length ? rounds[rounds.length - 1].gid : 0;
    const shownBets = new Set([...bets.keys()].filter((g) => g > lastGid));
    const latest = Number(getState().latest_round) || 0;
    [...pending.keys()].filter((g) => g > lastGid && g <= latest && !shownBets.has(g)).sort((a, b) => a - b).forEach((g) => {
        const p = pending.get(g);
        const act = rm.get(g) || null;
        out.push(['k-c', `SRX: ${kst(p.at / 1000)} - New job #${g}`]);
        out.push(['k-y', `SC - Signal: ${COLOR[p.color]} | Lane: ${p.lane} | Power: ${p.power ? C(p.power) : '-'} | Boost: L${p.level}`]);
        if (act === 'JOKER') out.push(['k-j', `SRX: Stale share - orphan block #${g}`]);
        else if (act === 'RED' || act === 'BLACK') {
            const win = act === p.color;
            const amt = p.power ? ` (${win ? SC(p.power * 0.97) : SC(-p.power)})` : '';
            out.push([win ? 'k-g' : 'k-r', `SRX: Share ${win ? 'accepted' : 'rejected'}${amt}`]);
        } else out.push(['k-d', 'SRX: waiting for share result…']);
    });
    [...bets.keys()].filter((g) => g > lastGid).sort((a, b) => a - b).forEach((g) => {
        const b = bets.get(g);
        const act = rm.get(g) || b.result || null;
        out.push(['k-c', `SRX: ${kst((b.at || 0) / 1000)} - New job #${g}`]);
        out.push(['k-y', `SC - Signal: ${COLOR[b.color] || b.color} | Lane: ${laneRev() ? 'REV' : 'FWD'} | Power: ${C(b.amount)} | Boost: L${b.level || 1}`]);
        if (act === 'JOKER') out.push(['k-j', `SRX: Stale share - orphan block #${g} (${SC(Number(b.delta) || -(Number(b.amount) || 0))})`]);
        else if (act === 'RED' || act === 'BLACK') {
            const win = act === b.color;
            out.push([win ? 'k-g' : 'k-r', `SRX: Share ${win ? 'accepted' : 'rejected'} (${win ? SC(Number(b.delta) || 0) : SC(-(Number(b.amount) || 0))})`]);
        } else out.push(['k-d', 'SRX: waiting for share result…']);
    });
    return out;
}

function renderLog() {
    const lines = stealth ? fakeLines(16) : realLines(14);
    $('cn-log').innerHTML = lines.map(([k, t]) => `<div class="${k}">${esc(t)}</div>`).join('');
}

function renderSumm() {
    const el = $('cn-summ');
    if (stealth) {
        el.innerHTML = ['avg 52C', '· fan 100%', '· eff 98.7%', '· rej 0', '· 106.0 Mh/s'].map((t) => `<span>${t}</span>`).join('');
        return;
    }
    const md = ox().mood || {};
    const d = md.combo_w != null && md.combo_100r != null ? (md.combo_w - md.combo_100r) * 100 : null;
    const rev = laneRev();
    const lh = laneHit(30);
    const { rigs } = rigStats();
    const off = rigs.filter((g) => g.sync != null && g.n >= 5 && g.sync < 0.6).length;
    const flipper = rigs.map((g, i) => ({ ...g, i })).filter((g) => g.flip != null && g.n >= 8 && g.flip >= 0.65).sort((a, b) => b.flip - a.flip)[0];
    const miss = missNow();
    const swap = Number(getState().latest_round) - Number(ox().daily_since);
    const sh = shape();
    const mismatch = lh.fwd != null && lh.rev != null && (rev ? lh.fwd - lh.rev >= 0.15 : lh.rev - lh.fwd >= 0.15);
    const trend = (r, r100, th) => (r == null || r100 == null ? ['', ''] : r - r100 >= th ? ['k-g', '↗'] : r - r100 <= -th ? ['k-r', '↘'] : ['', '→']);
    const tc = trend(md.combo_w, md.combo_100r, arrowPct() / 100);
    const ta = trend(md.ana_w, md.ana_100r, 0.05);
    const parts = [
        [tc[0], `cmb ${pct(md.combo_w)}/${pct(md.combo_100r)}${tc[1]}`],
        [ta[0], `· all ${pct(md.ana_w)}/${pct(md.ana_100r)}${ta[1]}`],
        [rev ? 'k-m' : 'k-c', `· Δ ${d == null ? '-' : d.toFixed(1)}/${arrowPct()} ${rev ? 'REV' : 'FWD'}`],
        [mismatch ? 'k-y' : '', `· fwd ${pct(lh.fwd)} rev ${pct(lh.rev)}`],
        [off >= 2 ? 'k-r' : '', `· rig ${5 - off}/5 sync`],
        flipper ? ['k-r', `· flip RIG${flipper.i + 1}`] : ['', '· flip -'],
        [miss >= 5 ? 'k-r' : miss >= 3 ? 'k-y' : '', `· miss ${miss}`],
        [Number.isFinite(swap) && swap > 90 ? 'k-y' : '', `· swap ${Number.isFinite(swap) ? swap : '-'}`],
        ['', `· line ${sh.line} short ${sh.short} chop ${sh.chop}`],
    ];
    el.innerHTML = parts.map(([k, t]) => `<span class="${k}">${esc(t)}</span>`).join('');
}

function renderSig() {
    const st = getState();
    const gid = st.prediction?.next?.gameID || st.next_round || '-';
    // 마감 시각이 지나도 0에서 멈추지 않게: 다음 소식이 올 때까지 한 블록 주기(약 21초)씩 넘겨서 계속 센다
    let t = Number(st.timing?.next_bet_close_at) || 0;
    const per = Number(st.timing?.period) || Number(st.round_sec) || 21;
    const now = serverNowSec();
    if (t && t <= now && per > 5) t += Math.ceil((now - t) / per) * per;
    const left = t ? Math.max(0, Math.floor(t - now)) : null;
    let html;
    if (stealth) {
        const h = ((Number(gid) || 1) * 2654435761 >>> 0).toString(16).padStart(8, '0');
        html = `&gt; job 0x${h.slice(0, 4)}…${h.slice(-4)} <b class="b">diff 4.21G</b> · 106.0 Mh/s`;
    } else {
        const cur = ox().current?.daily_mix;
        if (cur === 'RED' || cur === 'BLACK') {
            const pw = nextPower();
            if (desk?.running && Number(gid) > (Number(st.latest_round) || 0) && !pending.has(Number(gid))) {
                pending.set(Number(gid), { color: cur, lane: laneRev() ? 'REV' : 'FWD', power: pw, level: missNow() + 1, at: Date.now() });
                if (pending.size > 20) pending.delete(Math.min(...pending.keys()));
            }
            html = `&gt; job #${esc(gid)} <b class="b ${cur === 'RED' ? 'k-ruby' : 'k-onyx'}">${COLOR[cur]}</b> · ${laneRev() ? 'REV' : 'FWD'}`
                + `${pw ? ` · ${C(pw)}` : ''} · L${missNow() + 1}${left != null ? ` · ${left}s` : ''}`
                + (/긴 교차 주의/.test(String(ox().pick_why || '')) ? ' <span class="k-y">· ⚠ chop zone</span>' : '');
        } else {
            const iw = idleWhy(ox().pick_why);
            html = `&gt; job #${esc(gid)} <b class="b ${iw.k}">${iw.key}</b>${esc(iw.post)}${left != null ? ` · ${left}s` : ''}`;
        }
    }
    if (!stealth && flash && Date.now() < flash.until) {
        html = `<b class="b ${flash.cls}">${esc(flash.text)}</b> <span class="k-d">#${esc(String(flash.gid).slice(-3))}</span><br>${html}`;
    }
    $('cn-sig').innerHTML = `${html}<span class="cur"> _</span>`;
}

function clock(started, pausedAt) {
    const t = Math.floor(Number(started) || 0);
    if (!t) return '--:--:--';
    const held = Math.floor(Number(pausedAt) || 0);
    const sec = Math.max(0, Math.floor(((held > t ? held : Date.now()) - t) / 1000));
    const p = (n) => String(n).padStart(2, '0');
    return `${p(Math.floor(sec / 3600))}:${p(Math.floor((sec % 3600) / 60))}:${p(sec % 60)}`;
}
function runState() {
    if (!desk) return { t: 'OFFLINE', k: 'k-d', cls: 'st-stop' };
    if (desk.running && desk.stopAfterWin) return { t: 'STOPPING', k: 'k-y', cls: 'st-win' };
    if (desk.running) return { t: 'MINING', k: 'k-g', cls: 'st-run' };
    if (desk.paused) return { t: 'PAUSED', k: 'k-r', cls: 'st-stop' };
    return { t: 'IDLE', k: 'k-d', cls: 'st-stop' };
}
// 수익: 모바일 메뉴 '손익'과 같은 계산 = 지금 보유 − 시작 보유 + 판 도중 환전 − 판 도중 입금 (못 읽으면 봇이 센 수익)
function deskProfit() {
    if (!desk) return 0;
    const start = desk.sessionStart; const money = desk.tableMoney;
    const going = !!(desk.running || desk.paused || Math.floor(Number(desk.sessionStartedAt) || 0));
    if (going && start !== null && start !== undefined && money !== null && money !== undefined
        && Number.isFinite(Number(start)) && Number.isFinite(Number(money))) {
        const cash = Math.max(0, Math.floor(Number(desk.sessionCashout) || 0));
        const dep = Math.max(0, Math.floor(Number(desk.sessionDeposit) || 0));
        const hl = Math.floor(Number(desk.hlShare) || 0);   // [2026-12-29] HL 몫 제외 (서버 기록)
        return Math.floor(Number(money)) - Math.floor(Number(start)) + cash - dep - hl;
    }
    return Number(desk.sessionProfit) || 0;
}
// ---------- [사용자 요청 2026-12-30] HL 화면: 레일 HL 버튼으로 RB ↔ HL 전환, 내용은 섞지 않음 ----------
let hlView = false;
let hl = null;            // /api/practice 의 live (desk·rows·signal·money·today·total·cap…)
let hlDesks = [];         // HL 데스크 목록 (번호·이름·오늘)
let hlBusy = false;
let hlBook = false;       // 장부 펼침
try { hlView = localStorage.getItem('cn-hlview') === '1'; } catch (e) { hlView = false; }
if (location.hash === '#hl') hlView = true;   // /console#hl 로 열면 HL 화면부터
async function loadHl() {
    try {
        const r = await fetch('/api/practice', { cache: 'no-store' }); const j = await r.json();
        hl = j.live || null; hlDesks = (j.desks || []).filter((d) => String(d.preset || '').startsWith('hilo'));
    } catch (e) { /* 다음 번에 */ }
    renderHl(); renderStatus(); renderRail();
}
const hlOn = () => !!(hl && hl.desk && !hl.paused);
const hlNo = () => { const d = hlDesks.find((x) => x.name === hl?.desk); return d ? d.no : ''; };
function hlElapsed() {
    const since = Number(hl?.since) || 0; if (!since) return '--:--:--';
    const s = Math.max(0, Math.floor(Date.now() / 1000 - since));
    return `${String(Math.floor(s / 3600)).padStart(2, '0')}:${String(Math.floor((s % 3600) / 60)).padStart(2, '0')}:${String(s % 60).padStart(2, '0')}`;
}
function hlRowCls(r) {
    if (!r) return 'cn-c';
    if (r.sent === false) return 'cn-c m';
    let cls = 'cn-c ' + (r.delta == null ? 'w' : (Number(r.delta) > 0 ? 'o' : 'x'));
    if (r.giveup) cls += ' g';
    else if (Number(r.amount) > 5000 && r.delta != null) cls += ' rec';   // 0.5C 넘게 건 판 = 회수 단계
    return cls;
}
function renderHl() {
    const box = $('cn-hl'); const rb = $('cn-rb');
    const show = hlView && !stealth;
    box.hidden = !show; rb.hidden = show;
    if (!show) return;
    const live = hl || {}; const s = live.signal || {}; const m = live.money || {}; const t = live.today || {}; const a = live.total || {};
    const rows = Array.isArray(live.rows) ? live.rows : [];
    const byGid = new Map(rows.map((r) => [Number(r.gid), r]));
    // 머리: 풀 이름·데스크 번호·상태·시간·한도
    const linked = !!live.desk;
    $('hl-pool').innerHTML = `<span>POOL B</span><b>HL${linked ? ` · ${hlNo() ? hlNo() + ' ' : ''}${esc(live.desk)}` : ''}</b>`
        + `<span class="tag ${!linked ? 'off' : hlOn() ? 'on' : 'off'}">${!linked ? 'NOT LINKED' : hlOn() ? (live.stop_after_win ? 'ON · STOP AFTER WIN' : 'ON') : 'PAUSED'}</span>`
        + (linked ? `<span>⏱ <span id="hl-clock">${hlElapsed()}</span></span><span>cap ${live.cap || live.cap_default || '-'}</span>` : '')
        + (live.stopped ? `<span class="k-y">${esc(live.stopped)}</span>` : '');
    // 최근 15장 카드 + 건 판 표시
    const cards = (getState().results || []).slice(0, 15);
    $('hl-cards').innerHTML = cards.map((c) => {
        const r = byGid.get(Number(c.gameID));
        const res = r ? (r.sent === false ? 'w' : r.delta == null ? 'w' : Number(r.delta) > 0 ? 'o' : 'x') : '';
        const mark = r ? (r.pick === 'HI' ? '▲' : '▼') + (res === 'o' ? '✓' : res === 'x' ? '✗' : '·') : '·';
        return `<div class="hl-cd ${c.joker ? 'jk' : c.color === 'RED' ? 'r' : ''}${r ? ' bet ' + res : ''}">${c.joker ? 'JK' : esc(String(c.label || c.number || '?')) + esc(c.suit || '')}<small>${mark}</small></div>`;
    }).join('');
    // 셰어맵: 실제 건 판 50개 (왼쪽 최신)
    const recent = rows.slice(-50).reverse();
    $('hl-ox').innerHTML = recent.map((r) => `<span class="${hlRowCls(r)}" title="#${String(r.gid).slice(-3)} ${r.pick} ${r.rate || ''} ${C(r.amount)}${r.delta != null ? ' ' + SC(r.delta) : ''}"></span>`).join('');
    $('hl-ox-lab').textContent = `HL SHARE MAP · ${recent.length} jobs · ▢ 회수 단계 · ▢ 포기 뒤 새 출발`;
    // 신호
    const ico = s.pick === 'HI' ? '<div class="hl-ico">▲<small>HI</small></div>' : s.pick === 'LO' ? '<div class="hl-ico lo">▼<small>LO</small></div>' : '<div class="hl-ico rest">⏸<small>쉼</small></div>';
    const txt = !linked ? '연습 페이지 실전 카드에서 HL 데스크를 연결하면 신호가 와요'
        : s.pick ? `직전 <b>${esc(s.prev || '?')}</b> · 배당 <b>${s.rate}</b> · 걸 금액 <b>${C(s.amount_won)}</b> (${(Number(s.amount_won) || 0).toLocaleString()}원)<br><span class="k-d">회수 대기 ${s.seq_loss || 0}C · 실제 연패 ${s.seq_n || 0}${s.giveup ? ' · 한도 → 새 출발' : ''}</span>`
        : `직전 <b>${esc(s.prev || '?')}</b> · <span class="k-d">${esc(s.why || (hlOn() ? '신호 없음' : 'HL 정지 중'))}</span>`;
    $('hl-sig').innerHTML = ico + `<div class="hl-sig-t">${txt}</div>`;
    // 타일
    const tp = Number(t.pl) || 0, ap = Number(a.pl) || 0;
    $('hl-tiles').innerHTML = `<div class="hl-tile"><small>HL TODAY</small><b class="${tp > 0 ? 'up' : tp < 0 ? 'dn' : ''}">${SC(tp)}</b></div>`
        + `<div class="hl-tile"><small>SINCE LINK</small><b class="${ap > 0 ? 'up' : ap < 0 ? 'dn' : ''}">${SC(ap)}</b></div>`
        + `<div class="hl-tile"><small>WIN / BET</small><b>${t.wins || 0} / ${t.bets || 0}</b></div>`
        + `<div class="hl-tile"><small>MAX / LOSE</small><b>${C(Number(t.max_amt) || 0)} · ${t.max_lose || 0}</b></div>`;
    // 조작 (HL 전용 — 색 봇과 무관)
    if (!hlBusy && !$('hl-ctl').contains(document.activeElement)) {   // 드롭다운 고르는 중엔 안 다시 그림
        // [사용자 2026-12-30] 글씨 대신 아이콘 버튼 (레일과 같은 모양) — 누르고 있으면 설명(title)
        const capSel = live.cap_table ? `<select id="hl-cap" aria-label="연패 한도" title="연패 한도(단계)">${Object.keys(live.cap_table).map((k) => `<option value="${k}" ${Number(k) === Number(live.cap) ? 'selected' : ''}>⛔ ${k} · ${live.cap_table[k].amts.slice(-1)[0]}C</option>`).join('')}</select>` : '';
        const deskSel = `<select id="hl-desk" aria-label="HL 데스크" title="HL 데스크 번호"><option value="">—</option>${hlDesks.map((d) => `<option value="${esc(d.name)}" ${d.name === live.desk ? 'selected' : ''}>${d.no} ${esc(d.name)}</option>`).join('')}</select>`;
        const I = {
            play: '<svg viewBox="0 0 24 24"><path d="M8 5v14l11-7z"/></svg>',
            stop: '<svg viewBox="0 0 24 24"><rect x="6" y="6" width="12" height="12" rx="2"/></svg>',
            ws: '<svg viewBox="0 0 24 24"><rect x="5" y="7" width="10" height="10" rx="2"/><path d="M14 13l3 3 5-6"/></svg>',
            book: '<svg viewBox="0 0 24 24"><path d="M5 4h11a3 3 0 0 1 3 3v13H8a3 3 0 0 1-3-3z"/><path d="M5 17a3 3 0 0 1 3-3h11"/><path d="M9 8h6"/></svg>',
            link: '<svg viewBox="0 0 24 24"><path d="M10 14a4 4 0 0 0 5.7 0l3-3a4 4 0 0 0-5.7-5.7l-1 1"/><path d="M14 10a4 4 0 0 0-5.7 0l-3 3a4 4 0 0 0 5.7 5.7l1-1"/></svg>',
        };
        $('hl-ctl').innerHTML = (linked
            ? `<button type="button" class="cn-ib ${hlOn() ? 'stop' : 'hon'}" data-hl="${hlOn() ? 'pause' : 'resume'}" title="${hlOn() ? 'HL 정지' : 'HL 켜기'}" aria-label="${hlOn() ? 'HL 정지' : 'HL 켜기'}">${hlOn() ? I.stop : I.play}</button>`
              + `<button type="button" class="cn-ib ws ${live.stop_after_win ? 'on' : ''}" data-hl="${live.stop_after_win ? 'winStop_off' : 'winStop_on'}" title="회수 끝나면 정지 ${live.stop_after_win ? '(켜짐)' : ''}" aria-label="회수 끝나면 정지">${I.ws}</button>`
              + `<button type="button" class="cn-ib ${hlBook ? 'on' : ''}" data-hl="book" title="HL 수익 저장 (장부에 적고 0부터) · 길게/다시 누르면 장부 보기" aria-label="HL 수익 저장">${I.book}</button>` + capSel
            : '') + deskSel + `<button type="button" class="cn-ib" data-hl="link" title="이 데스크로 연결" aria-label="연결">${I.link}</button>`;
    }
    // 장부 (저장한 세션들)
    const books = Array.isArray(live.books) ? live.books.slice().reverse() : [];
    const bk = $('hl-book'); bk.hidden = !hlBook;
    if (hlBook) {
        const sum = books.reduce((a, b) => a + (Number(b.pl) || 0), 0);
        bk.innerHTML = `<div class="cn-lab"><span>HL LEDGER · ${books.length} sessions · 합계 <b class="${sum > 0 ? 'k-g' : sum < 0 ? 'k-r' : ''}">${SC(sum)}</b></span><span>현재 세션 ${SC(Number(a.pl) || 0)} · ${t.bets || 0}건</span></div>`
            + (books.length ? books.map((b) => { const d = new Date(b.since * 1000 + 9 * 3600 * 1000); const u = new Date(b.until * 1000 + 9 * 3600 * 1000);
                return `<div class="hl-bk"><span>${d.toISOString().slice(5, 10)} ${d.toISOString().slice(11, 16)}~${u.toISOString().slice(11, 16)}</span><span class="k-d">${esc(b.desk || '')}${b.note ? ' · ' + esc(b.note) : ''}</span><span>${b.wins}/${b.bets} · 최장 ${b.max_lose}</span><b class="${b.pl > 0 ? 'k-g' : b.pl < 0 ? 'k-r' : ''}">${SC(b.pl)}</b></div>`; }).join('')
              : '<div class="k-d">아직 저장한 세션 없음 — 📒 버튼으로 저장</div>');
    }
    // 로그: 실제 건 판 (최신 아래) + 쉰 이유는 신호 줄에서
    const lines = rows.slice(-14).map((r) => {
        const when = r.at ? kst(Math.floor(Number(r.at) / 1000)).slice(0, 8) : '';
        const pk = r.pick === 'HI' ? '▲HI' : '▼LO';
        if (r.sent === false) return `<span class="k-r">HL: ${when} #${String(r.gid).slice(-3)} ${pk} ${C(r.amount)} 안 들어감</span>`;
        if (r.delta == null) return `<span class="k-c">HL: ${when} #${String(r.gid).slice(-3)} prev ${esc(r.prev || '?')} ${pk} ${r.rate || ''} · ${C(r.amount)}${Number(r.amount) > 5000 ? ' <span class="k-hl">(recovery)</span>' : ''} · waiting</span>`;
        const win = Number(r.delta) > 0;
        return `<span class="${win ? 'k-g' : 'k-r'}">HL: ${when} share ${win ? 'accepted' : 'rejected'} ${pk} ${C(r.amount)} → ${esc(r.actual || r.result || '?')} · ${SC(r.delta)}${r.giveup ? ' · <span class="k-hl">new start</span>' : ''}</span>`;
    });
    $('hl-log').innerHTML = lines.map((l) => `<div>${l}</div>`).join('') || '<div class="k-d">HL: no shares yet</div>';
    const nxt = getState().next_round;
    $('hl-cur').innerHTML = `<span class="k-hl">HL&gt;</span> job #${esc(String(nxt || s.gid || '-'))} ${!linked ? '<span class="k-d">not linked</span>' : !hlOn() ? '<span class="k-y">paused</span>' : s.pick ? `<span class="k-hl">armed</span> · ${s.pick === 'HI' ? '▲HI' : '▼LO'} ${C(s.amount_won)}` : '<span class="k-d">idle</span>'} <span class="cur">_</span>`;
}
$('cn-hl').addEventListener('click', async (ev) => {
    const b = ev.target.closest('button[data-hl]'); if (!b || hlBusy) return;
    const post = (url, body) => fetch(url, { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body || {}) });
    hlBusy = true; b.classList.add('busy');
    try {
        if (b.dataset.hl === 'link') {
            const name = $('hl-desk')?.value || '';
            if (name !== (hl?.desk || '') && !confirm(name ? `HL 연결을 '${name}' 로 바꿀까요? (봇이 멈춘 상태에서 바꾸세요)` : 'HL 연결을 끊을까요?')) return;
            await post('/api/practice/live', { name, both: true });
        } else if (b.dataset.hl === 'book') {
            // 첫 누름: 장부 펼침. 펼쳐진 상태에서 누름: 지금 세션 저장(확인 뒤)
            if (!hlBook) { hlBook = true; }
            else if ((Number(hl?.total?.bets) || 0) > 0 && confirm(`지금 HL 세션(${SC(Number(hl?.total?.pl) || 0)} · ${hl?.total?.bets}건)을 장부에 저장하고 0부터 다시 셀까요?`)) await post('/api/practice/live/book', {});
            else if (!(Number(hl?.total?.bets) || 0)) hlBook = false;
        } else await post('/api/practice/live/ctl', { action: b.dataset.hl });
    } catch (e) { /* 아래에서 다시 읽음 */ }
    finally { hlBusy = false; }
    await loadHl();
});
$('cn-hl').addEventListener('change', async (ev) => {
    if (ev.target.id !== 'hl-cap') return;
    try { await fetch('/api/practice/live/cap', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ cap: ev.target.value }) }); } catch (e) { /* 무시 */ }
    loadHl();
});
$('cn-hlbtn').addEventListener('click', () => {
    hlView = !hlView;
    if (stealth) { stealth = false; try { localStorage.setItem('cn-stealth', '0'); } catch (e) { /* 무시 */ } }
    try { localStorage.setItem('cn-hlview', hlView ? '1' : '0'); } catch (e) { /* 무시 */ }
    openKey = null;
    renderAll(); if (hlView) loadHl();
});

function renderStatus() {
    const el = $('cn-status');
    const up = clock(desk?.sessionStartedAt, desk?.sessionPausedAt);
    if (stealth) {
        el.innerHTML = `<div><small>Uptime</small><b>${up}</b></div><div><small>Pool</small><b class="k-g">connected</b></div>`
            + '<div><small>Ping</small><b>265ms</b></div>';
        return;
    }
    const rs = runState();
    const profit = deskProfit();
    const goal = Number(desk?.stopWin) || 0; const lim = Number(desk?.stopLose) || 0;
    const bal = desk?.tableMoney;
    el.innerHTML = `<div><small>UPTIME</small><b>${up}</b></div>`
        + `<div><small>PROFIT</small><b class="${profit > 0 ? 'k-g' : profit < 0 ? 'k-r' : ''}">${SC(profit)}</b></div>`
        + `<div><small>BALANCE</small><b>${bal == null ? '-' : C(bal)}</b></div>`
        + `<div><small>TARGET</small><b class="k-y">${goal ? `${(profit / 10000).toFixed(1)}/${(goal / 10000).toFixed(0)}C` : 'OFF'}</b></div>`
        + `<div><small>LIMIT</small><b class="k-r">${lim ? `−${(lim / 10000).toFixed(0)}C` : 'OFF'}</b></div>`
        + `<div><small>STATE</small><b class="${rs.k}">${rs.t}</b></div>`;
    if (hl && hl.desk) {   // [2026-12-30] HL 은 상태줄에서 '│' 로 갈라 따로
        const hp = Number(hl.today?.pl) || 0; const s = hl.signal || {};
        el.innerHTML += '<div class="sep">│</div>'
            + `<div><small>HL</small><b class="hlg">${hlOn() ? 'ON' : 'OFF'}${hlNo() ? ` · ${hlNo()}` : ''}</b></div>`
            + `<div><small>HL PROFIT</small><b class="${hp > 0 ? 'k-g' : hp < 0 ? 'k-r' : ''}">${SC(hp)}</b></div>`
            + `<div><small>HL NEXT</small><b class="hlg">${s.pick ? `${s.pick === 'HI' ? '▲HI' : '▼LO'} ${C(s.amount_won)}` : '-'}</b></div>`
            + `<div><small>HL STATE</small><b class="${hlOn() ? (s.pick ? 'k-g' : 'k-d') : 'k-y'}">${hlOn() ? (hl.stop_after_win ? 'STOP AFTER WIN' : s.pick ? 'ARMED' : 'IDLE') : 'PAUSED'}</b></div>`;
    }
}

function renderRail() {
    const rs = runState();
    const run = document.querySelector('[data-open="run"]');
    run.classList.remove('st-run', 'st-win', 'st-stop');
    run.classList.add(rs.cls);
    run.classList.toggle('paused', !(desk && desk.running));
    const lane = document.querySelector('[data-open="lane"]');
    lane.classList.toggle('lane-r', laneRev()); lane.classList.toggle('lane-f', !laneRev());
    document.querySelectorAll('.cn-rb[data-open]').forEach((b) => b.classList.toggle('on', b.dataset.open === openKey));
    const sb = $('cn-stealth'); sb.classList.toggle('on', stealth); sb.setAttribute('aria-pressed', stealth ? 'true' : 'false');
    document.body.classList.toggle('stealth', stealth);
    const hb = $('cn-hlbtn'); hb.classList.toggle('on', hlView && !stealth); hb.classList.toggle('live', hlOn() && !stealth); hb.classList.toggle('blink', hlOn() && !hlView && !stealth);
    hb.setAttribute('aria-pressed', hlView ? 'true' : 'false');
    $('cn-dot').className = `cn-dot ${connState}`;
}

// ---------- 팝업 ----------
const TITLES = { run: 'MINER CONTROL', lane: 'LANE', arrow: 'DIFF THRESHOLD', rig: 'RIG STATUS', chart: 'SESSION', now: 'NOW', graph: 'BLOCK MAP', lab: 'PRACTICE' };
function row(k, v, cls = '') { return `<div class="cn-row"><span>${esc(k)}</span><span class="${cls}">${v}</span></div>`; }

function drawerHtml(key) {
    const o = ox();
    if (key === 'run') {
        const rs = runState();
        const running = !!desk?.running; const martin = desk?.betMode === 'martin';
        return row('state', `<b class="b ${rs.k}">${rs.t}</b>`)
            + `<button type="button" class="cn-pb big g" data-act="start" ${running || !desk ? 'disabled' : ''}>START</button>`
            + `<button type="button" class="cn-pb big yb ${desk?.stopAfterWin ? 'sel' : ''}" data-act="winstop" ${running && martin ? '' : 'disabled'}>HALT AFTER SHARE${desk?.stopAfterWin ? ' ✓' : ''}</button>`
            + `<button type="button" class="cn-pb big rb" data-act="halt" ${running ? '' : 'disabled'}>HALT</button>`
            + `<button type="button" class="cn-pb ${arm.key === 'reset' ? 'arm' : ''}" data-act="reset" ${running || !desk ? 'disabled' : ''}>${arm.key === 'reset' ? 'TAP AGAIN TO RESET' : 'RESET SESSION'}</button>`
            + '<div class="cn-sub">HALT AFTER SHARE = 이번 부스트가 성공하면 멈춤 · RESET = 이번 판 정리(손익 저장)</div>';
    }
    if (key === 'lane') {
        const auto = !!rule('r_arrow').on; const rev = laneRev();
        const m = o.manual || {};
        const sel = (k) => (k === 'AUTO' ? auto : !auto && (k === 'REV') === rev);
        const lh = laneHit(30);
        const lb = (k) => `<button type="button" class="cn-pb ${arm.key === `lane-${k}` ? 'arm' : sel(k) ? 'sel' : ''}" data-lane="${k}">${k}</button>`;
        const mb = (c, label) => `<button type="button" class="cn-pb ${m.on && m.color === c ? 'sel' : ''}" data-man="${c}">${label}</button>`;
        return `<div class="cn-g3">${lb('FWD')}${lb('REV')}${lb('AUTO')}</div>`
            + `<div class="cn-sub">${auto ? 'AUTO = 화살표가 방향을 정해요' : '고정 중 · 화살표 꺼짐'} · 두 번 누르면 바뀜</div>`
            + '<div class="cn-sub">MANUAL SIGNAL</div>'
            + `<div class="cn-g3">${mb('RED', '<span class="k-ruby">RUBY</span>')}${mb('BLACK', 'ONYX')}<button type="button" class="cn-pb ${m.on ? '' : 'sel'}" data-man="OFF">OFF</button></div>`
            + `<div class="cn-sub">${m.on ? 'MANUAL ON · 이번 블록 색을 골라야 걸려요' : '자동 신호로 채굴 중'}</div>`
            + '<div class="cn-sub">HIT RATE · last 30 jobs</div>'
            + row('FWD', `${pct(lh.fwd)}%`, 'k-c') + row('REV', `${pct(lh.rev)}%`, 'k-m') + row('LIVE', `${pct(lh.live)}%`);
    }
    if (key === 'arrow') {
        const md = o.mood || {};
        const d = md.combo_w != null && md.combo_100r != null ? (md.combo_w - md.combo_100r) * 100 : null;
        return `<div style="display:flex;align-items:center;justify-content:space-between"><button type="button" class="cn-pb" data-arrow="-1" aria-label="화살표 % 내리기" style="width:48px;font-size:18px">−</button>`
            + `<span class="cn-big">${arrowPct()}%</span><button type="button" class="cn-pb" data-arrow="1" aria-label="화살표 % 올리기" style="width:48px;font-size:18px">+</button></div>`
            + row('combo avg20 / avg100', `${pct(md.combo_w)} / ${pct(md.combo_100r)}`)
            + row('all rigs avg20 / avg100', `${pct(md.ana_w)} / ${pct(md.ana_100r)}`)
            + row('Δ', d == null ? '-' : d.toFixed(1), laneRev() ? 'k-m' : 'k-c')
            + row('lane', laneRev() ? 'REV' : 'FWD', laneRev() ? 'k-m' : 'k-c')
            + `<div class="cn-sub">Δ ≤ −${arrowPct()} → REV · Δ ≥ +${arrowPct()} → FWD${rule('r_arrow').on ? '' : ' · 지금 화살표 꺼짐'}</div>`;
    }
    if (key === 'rig') {
        const { rigs, blocks } = rigStats();
        const p = (r) => (r == null ? '-' : `${pct(r)}%`);
        const body = rigs.map((g, i) => `<div class="cn-rig"><span class="k-m">RIG${i + 1}</span>`
            + `<span class="${g.hit != null && g.n >= 8 ? (g.hit >= 0.58 ? 'k-g' : g.hit <= 0.42 ? 'k-r' : '') : ''}">${p(g.hit)}</span>`
            + `<span class="${g.flip != null && g.n >= 8 && g.flip >= 0.65 ? 'k-r' : ''}">${p(g.flip)}</span>`
            + `<span class="${g.sync != null && g.n >= 5 && g.sync < 0.6 ? 'k-r' : ''}">${p(g.sync)}</span></div>`).join('');
        const reco = o.repick_reco || {};
        const KIND = { normal: 'FWD', lose: 'MISS', pong: 'CHOP' };
        const rb = (k, label) => `<button type="button" class="cn-pb ${arm.key === `rp-${k}` ? 'arm' : ''}" data-repick="${k}">${arm.key === `rp-${k}` ? 'TAP AGAIN' : label}</button>`;
        return '<div class="cn-rig h"><span></span><span>HIT</span><span>FLIP</span><span>SYNC</span></div>' + body
            + `<div class="cn-sub">mode ${KIND[o.daily_mode] || 'FWD'} · ${blocks} jobs since swap · pool reco ${KIND[reco.kind] || '-'}</div>`
            + `<div class="cn-g2">${rb('auto', 'REPICK AUTO')}${rb('normal', 'REPICK FWD')}${rb('lose', 'REPICK MISS')}${rb('pong', 'REPICK CHOP')}</div>`
            + '<div class="cn-sub">두 번 누르면 교체 · 교체 직후엔 대기 블록이 생겨요</div>';
    }
    if (key === 'chart') return '<div id="cn-chart" class="cn-sub">loading…</div>';
    if (key === 'lab') return '<div id="cn-lab" class="cn-sub">loading…</div>';   // [사용자 요청 2026-12-28] 연습 모드
    if (key === 'graph') {   // [사용자 요청 2026-12-24] 카드 그래프 · 정/꺽 그래프 (모바일 /m 과 같은 그림, 왼쪽 = 최신)
        return '<div class="cn-lab"><span>CARD FLOW · RUBY / ONYX</span><span id="cn-g-card-n"></span></div>'
            + '<div id="cn-g-card" class="jk-graph cn-graph"></div>'
            + '<div class="cn-lab"><span>MATCH FLOW · 정 / 꺽</span><span id="cn-g-match-n"></span></div>'
            + '<div id="cn-g-match" class="jk-graph cn-graph"></div>'
            + '<div class="cn-sub">한 열 = 같은 결과가 이어진 구간 · 열 아래 숫자 = 개수 · 카드 귀퉁이 = 그 카드의 정/꺽</div>';
    }
    if (key === 'now') {
        const md = o.mood || {};
        const d = md.combo_w != null && md.combo_100r != null ? (md.combo_w - md.combo_100r) * 100 : null;
        const lh = laneHit(30); const { rigs } = rigStats(); const rev = laneRev();
        const off = rigs.map((g, i) => ({ ...g, i })).filter((g) => g.sync != null && g.n >= 5 && g.sync < 0.6);
        const best = rigs.map((g, i) => ({ ...g, i })).filter((g) => g.hit != null && g.n >= 8).sort((a, b) => b.hit - a.hit)[0];
        const flip = rigs.map((g, i) => ({ ...g, i })).filter((g) => g.flip != null && g.n >= 8 && g.flip >= 0.65).sort((a, b) => b.flip - a.flip)[0];
        const miss = missNow(); const swap = Number(getState().latest_round) - Number(o.daily_since);
        const mismatch = lh.fwd != null && lh.rev != null && (rev ? lh.fwd - lh.rev >= 0.15 : lh.rev - lh.fwd >= 0.15);
        const live = rounds.filter((r) => (r.pick === 'RED' || r.pick === 'BLACK') && (r.actual === 'RED' || r.actual === 'BLACK')).slice(-30);
        const idle = rounds.slice(-30).filter((r) => !(r.pick === 'RED' || r.pick === 'BLACK')).length / Math.max(1, Math.min(30, rounds.length));
        let v = ['k-g', 'FLOW OK · keep'];
        if (miss >= 4) v = ['k-y', `HOLD · miss ${miss} in a row`];
        else if (mismatch) v = ['k-y', 'LANE MISMATCH · check lane'];
        else if (off.length >= 2) v = ['k-y', 'RIGS SPLIT · consider repick'];
        else if (Number.isFinite(swap) && swap > 90 && live.length >= 10 && live.filter((r) => r.pick === r.actual).length / live.length < 0.5) v = ['k-y', 'RIG AGING · consider repick'];
        const sh = shape();
        return `<div class="cn-verdict ${v[0]}">${v[1]}</div>`
            + row('diff', `avg20 ${pct(md.combo_w)} / avg100 ${pct(md.combo_100r)} → ${rev ? 'REV' : 'FWD'}`, rev ? 'k-m' : 'k-c')
            + row('Δ / threshold', `${d == null ? '-' : d.toFixed(1)} / ${arrowPct()}`)
            + row('lane hit (30)', `FWD ${pct(lh.fwd)}% · REV ${pct(lh.rev)}%`, mismatch ? 'k-y' : '')
            + row('rigs', off.length ? `${off.map((g) => `RIG${g.i + 1}`).join(', ')} off-sync` : `all in sync${best ? ` · best RIG${best.i + 1}` : ''}`, off.length ? 'k-r' : 'k-g')
            + row('flip', flip ? `RIG${flip.i + 1} ${pct(flip.flip)}% (choppy)` : 'none', flip ? 'k-r' : '')
            + row('idle (30)', `${pct(idle)}%`)
            + row('miss streak', `${miss} · boost L${miss + 1}`, miss >= 5 ? 'k-r' : miss >= 3 ? 'k-y' : '')
            + row('since swap', `${Number.isFinite(swap) ? swap : '-'} jobs`, Number.isFinite(swap) && swap > 90 ? 'k-y' : '')
            + row('cards (30)', `line ${sh.line} · short ${sh.short} · chop ${sh.chop}`)
            + '<div class="cn-sub">bot report every :36 (Telegram)</div>';
    }
    return '';
}

async function drawChart() {
    const el = $('cn-chart');
    if (!el) return;
    const start = Math.floor(Number(desk?.sessionStartedAt) || 0);
    if (!start) { el.textContent = 'session not started'; return; }
    try {
        const d = await (await fetch(`/api/session-curve?start=${start}`, { cache: 'no-store' })).json();
        const pts = (d.points || []).map((p) => Number(p.profit) / 10000);
        if (!$('cn-chart')) return;
        if (pts.length < 2) { el.textContent = 'not enough shares yet'; return; }
        const all = [0, ...pts]; const hi = Math.max(...all); const lo = Math.min(...all);
        const W = 250; const H = 120; const sx = W / (all.length - 1); const sy = (hi - lo) || 1;
        const y = (v) => (H - 6 - ((v - lo) / sy) * (H - 12)).toFixed(1);
        const poly = all.map((v, i) => `${(i * sx).toFixed(1)},${y(v)}`).join(' ');
        const last = all[all.length - 1];
        const wins = (d.points || []).filter((p) => p.win).length;
        el.className = '';
        el.innerHTML = `<div class="cn-big ${last >= 0 ? 'k-g' : 'k-r'}" style="font-size:26px">${last >= 0 ? '+' : '−'}${Math.abs(last).toFixed(1)}C</div>`
            + `<svg width="100%" viewBox="0 0 ${W} ${H}" role="img" aria-label="이번 판 수익 흐름"><path d="M0 ${y(0)}H${W}" stroke="#2a2f37" stroke-dasharray="3 4"/>`
            + `<polyline fill="none" stroke="${last >= 0 ? '#7cfc7c' : '#ff7b7b'}" stroke-width="2" stroke-linejoin="round" points="${poly}"/></svg>`
            + row('peak', `+${hi.toFixed(1)}C`, 'k-g') + row('low', `${lo < 0 ? '−' : ''}${Math.abs(lo).toFixed(1)}C`, 'k-r')
            + row('shares', `${pts.length} · hit ${Math.round(wins / pts.length * 100)}%`);
    } catch (e) { el.textContent = 'chart unavailable'; }
}

const G_CARD = { RED: { cls: 'red', text: '' }, BLACK: { cls: 'black', text: '' } };
const G_MATCH = { true: { cls: 'jung', text: '정' }, false: { cls: 'kkeok', text: '꺽' } };
let graphRound = null;
function drawGraphs() {
    const st = getState();
    const flowRows = st.flow || [];
    const mm = new Map();
    flowRows.forEach((f) => { if (f.m === true) mm.set(f.g, { cls: 'sub-jung', text: '정' }); else if (f.m === false) mm.set(f.g, { cls: 'sub-kkeok', text: '꺽' }); });
    const cards = (st.results || []).map((c) => ({ g: c.gameID, v: c.joker || (c.color !== 'RED' && c.color !== 'BLACK') ? null : c.color }));
    const match = flowRows.map((f) => ({ g: f.g, v: f.m === true || f.m === false ? f.m : null }));
    const nc = fillStrip($('cn-g-card'), cards, G_CARD, (g) => mm.get(g) || null);
    const nm = fillStrip($('cn-g-match'), match, G_MATCH);
    const m30 = match.filter((f) => f.v !== null).slice(0, 30);
    if ($('cn-g-card-n')) $('cn-g-card-n').textContent = nc ? `${nc} cols ◀ NOW` : '';
    if ($('cn-g-match-n')) $('cn-g-match-n').textContent = nm ? `last30 정 ${m30.filter((f) => f.v === true).length} · 꺽 ${m30.filter((f) => f.v === false).length}` : '';
    graphRound = st.latest_round;
}

let labRound = null;
async function drawLab() {
    try {
        const d = await (await fetch('/api/practice', { cache: 'no-store' })).json();
        const el = $('cn-lab'); if (!el) return;
        const c = (v) => `${v >= 0 ? '+' : ''}${Number(v).toFixed(1)}C`;
        el.innerHTML = (d.desks || []).map((x) => {
            const t = x.today || {};
            const rec = (x.recent || []).slice(-30).map((r) => `<b class="${r.down ? 'k-r' : (r.win ? 'k-g' : 'k-y')}">${r.down ? 'D' : (r.win ? 'O' : 'X')}</b>`).join('');
            return `<div class="cn-verdict ${x.total_pl >= 0 ? 'k-g' : 'k-r'}">${esc(x.name)} · ${Number(x.balance).toFixed(1)}C (start ${x.start}C · ${c(x.total_pl)})</div>`
                + row('setup', esc(x.preset_label || '지금 설정 그대로'))
                + row('today', `${c(t.pl || 0)} · ${t.wins || 0}/${t.bets || 0} · down ${t.downs || 0} · max ${t.max_lose || 0}`, (t.pl || 0) >= 0 ? 'k-g' : 'k-r')
                + row('step', `${x.step} · next ${x.next_amount ?? '-'}C · miss ${x.lose_run}`)
                + row('total', `${x.rate ?? '-'}% · ${x.wins}/${x.bets} · down ${x.downs} · max ${x.max_lose}`)
                + `<div class="cn-sub" style="letter-spacing:2px">${rec || 'no data'}</div>`
                + `<button type="button" class="cn-pb ${x.on ? 'rb' : 'g'}" data-act="labrun" data-name="${esc(x.name)}" data-on="${x.on ? '0' : '1'}">${x.on ? 'STOP' : 'START'} ${esc(x.name)}</button>`
                + `<button type="button" class="cn-pb" data-act="labreset" data-name="${esc(x.name)}">RESET ${esc(x.name)}</button>`;
        }).join('') + '<div class="cn-sub">paper trading · no real bets · follows server signals &amp; rests</div>';
    } catch (e) { const el = $('cn-lab'); if (el) el.textContent = 'practice: load failed'; }
}
function renderDrawer() {
    const box = $('cn-drawer');
    if (!openKey || stealth) { box.hidden = true; box.classList.remove('wide'); return; }
    box.hidden = false;
    box.classList.toggle('wide', openKey === 'graph');
    if (openKey === 'graph') {   // 블록이 바뀔 때만 다시 그림 (보던 자리 스크롤 유지)
        $('cn-dt').textContent = TITLES.graph;
        if (!$('cn-g-card')) { $('cn-db').innerHTML = drawerHtml('graph'); graphRound = null; }
        if (graphRound !== getState().latest_round) drawGraphs();
        return;
    }
    $('cn-dt').textContent = TITLES[openKey] || '';
    const html = drawerHtml(openKey);
    if (openKey === 'chart') { if (!$('cn-chart')) { $('cn-db').innerHTML = html; drawChart(); } return; }
    if (openKey === 'lab') { if (!$('cn-lab') || labRound !== getState().latest_round) { labRound = getState().latest_round; if (!$('cn-lab')) $('cn-db').innerHTML = html; drawLab(); } return; }
    $('cn-db').innerHTML = html;
}

function renderAll() {
    renderCards(); renderOx(); renderLog(); renderSumm(); renderSig(); renderStatus(); renderRail(); renderDrawer(); renderHl();
}

// ---------- 조작 ----------
function armOr(key, fn) {
    if (arm.key !== key) {
        arm.key = key; clearTimeout(arm.timer);
        arm.timer = setTimeout(() => { arm.key = null; renderDrawer(); }, 4000);
        renderDrawer();
        return;
    }
    arm.key = null; clearTimeout(arm.timer);
    fn();
}
async function post(url, body) {
    const r = await fetch(url, { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body) });
    return r.json().catch(() => ({}));
}
async function refresh() {
    try {
        const d = await (await fetch('/api/state?lite=1', { cache: 'no-store' })).json();
        if (d.prediction) apply({ prediction: d.prediction, server_time: d.server_time, timing: d.timing || getState().timing });
        if (d.results && d.latest_round !== getState().latest_round) apply({ results: d.results, latest_round: d.latest_round, next_round: d.next_round, timing: d.timing });
    } catch (e) { /* 다음 번에 */ }
}

let socket = null;
function sendDesk(body) { if (socket) socket.emit('desk_set', body); }

$('cn-db').addEventListener('click', async (ev) => {
    const b = ev.target.closest('button');
    if (!b || b.disabled || busy) return;
    const act = b.dataset.act;
    if (act === 'start') sendDesk({ action: desk?.paused ? 'resume' : 'begin' });
    else if (act === 'halt') sendDesk({ action: 'pause' });
    else if (act === 'winstop') sendDesk({ action: 'winStop', stopAfterWin: !desk?.stopAfterWin });
    else if (act === 'reset') armOr('reset', () => sendDesk({ action: 'reset', saveBook: true }));
    else if (act === 'labrun') { await fetch(`/api/practice/${encodeURIComponent(b.dataset.name)}/run`, { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ on: b.dataset.on === '1' }) }); labRound = null; renderDrawer(); }
    else if (act === 'labreset') armOr(`lab-${b.dataset.name}`, async () => { await fetch(`/api/practice/${encodeURIComponent(b.dataset.name)}/reset`, { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: '{}' }); labRound = null; renderDrawer(); });
    else if (b.dataset.lane) {
        const k = b.dataset.lane;
        armOr(`lane-${k}`, async () => {
            busy = true;
            try {
                if (k === 'AUTO') await post('/api/rules', { rules: { r_arrow: true } });
                else {
                    await post('/api/rules', { rules: { r_arrow: false } });
                    await post('/api/receiver', { on: k === 'REV' });
                }
                await refresh();
            } finally { busy = false; renderAll(); }
        });
        return;
    } else if (b.dataset.man) {
        const c = b.dataset.man;
        busy = true;
        try {
            if (c === 'OFF') await post('/api/manual', { on: false, from: 'console' });
            else {
                if (!ox().manual?.on) await post('/api/manual', { on: true, from: 'console' });
                await post('/api/manual', { color: c });
            }
            await refresh();
        } finally { busy = false; renderAll(); }
        return;
    } else if (b.dataset.arrow) {
        const v = Math.min(50, Math.max(1, arrowPct() + Number(b.dataset.arrow)));
        busy = true;
        try { await post('/api/rules', { rules: { arrow_pct: v } }); await refresh(); } finally { busy = false; renderAll(); }
        return;
    } else if (b.dataset.repick) {
        const k = b.dataset.repick;
        armOr(`rp-${k}`, async () => {
            busy = true; b.textContent = '…';
            try { await post('/api/repick', { kind: k }); await refresh(); await loadRounds(); } finally { busy = false; renderAll(); }
        });
        return;
    }
    renderDrawer();
});

document.querySelectorAll('.cn-rb[data-open]').forEach((b) => b.addEventListener('click', () => {
    openKey = openKey === b.dataset.open ? null : b.dataset.open;
    arm.key = null;
    if (stealth) { stealth = false; try { localStorage.setItem('cn-stealth', '0'); } catch (e) { /* 무시 */ } }
    $('cn-db').innerHTML = '';
    renderAll();
}));
$('cn-close').addEventListener('click', () => { openKey = null; renderAll(); });
$('cn-stealth').addEventListener('click', () => {
    stealth = !stealth;
    try { localStorage.setItem('cn-stealth', stealth ? '1' : '0'); } catch (e) { /* 무시 */ }
    renderAll();
});

// ---------- 연결 ----------
let connState = '';
let lastRound = null;
subscribe((st) => {
    if (st.latest_round !== lastRound) {
        lastRound = st.latest_round;
        const g = Number(st.latest_round); const p = pending.get(g);
        const act = resultMap().get(g);
        if (p && act && !flashed.has(g) && !stealth) {
            flashed.add(g);
            const win = act === p.color;
            flash = { until: Date.now() + 6000, gid: g, cls: act === 'JOKER' ? 'k-j' : win ? 'k-g' : 'k-r',
                text: act === 'JOKER' ? 'STALE' : win ? `HIT${p.power ? ` ${SC(p.power * 0.97)}` : ''}` : `MISS${p.power ? ` ${SC(-p.power)}` : ''}` };
        }
        renderAll();          // 결과 나오자마자 로그·카드부터 다시 그림
        loadRounds();         // 정확한 금액은 기록이 오면 바뀜
        return;
    }
    renderCards(); renderOx(); renderSumm(); renderSig(); renderRail();
    if (hlView) renderHl();
    if (openKey && openKey !== 'chart' && !busy) renderDrawer();
});
socket = connect({ lite: true, onConnectionChange: (s) => { connState = s === 'ok' ? 'ok' : 'down'; renderRail(); } });
socket.on('bet_log', (row) => {
    // 봇이 결과를 보자마자 보내는 기록: 다시 불러오기 전에 바로 로그·HIT/MISS 에 반영
    try {
        if (row && row.color && row.gameID && row.result && row.kind !== 'event') {
            const g = Number(row.gameID);
            const lose = row.result !== row.color;
            const prev = [...bets.values()].filter((b) => Number(b.gameID) < g).sort((a, b) => b.gameID - a.gameID)[0];
            const prevStep = prev && prev.result !== prev.color ? Math.floor(Number(prev.step) || 0) : 0;
            const step = Math.floor(Number(row.step) || 0);
            bets.set(g, { ...row, level: lose ? Math.max(1, step) : prevStep + 1 });
            if (!stealth && (!flashed.has(g) || (flash && flash.gid === g))) {
                flashed.add(g);
                flash = { until: Date.now() + 6000, gid: g, cls: row.result === 'JOKER' ? 'k-j' : lose ? 'k-r' : 'k-g',
                    text: row.result === 'JOKER' ? `STALE ${SC(Number(row.delta) || -(Number(row.amount) || 0))}` : lose ? `MISS ${SC(-(Number(row.amount) || 0))}` : `HIT ${SC(Number(row.delta) || 0)}` };
            }
            renderAll();
        }
    } catch (e) { /* 아래에서 다시 불러옴 */ }
    loadRounds();
});
socket.on('desk', (d) => { desk = d; renderStatus(); renderSig(); renderRail(); if (openKey === 'run' && !arm.key) renderDrawer(); });
setInterval(refresh, 2000);
loadHl(); setInterval(loadHl, 8000);                       // HL 상태 (상태줄에도 쓰므로 항상)
setInterval(() => { const c = $('hl-clock'); if (c && hlView) c.textContent = hlElapsed(); }, 1000);
setInterval(renderSig, 250);          // 초가 건너뛰거나 멈춰 보이지 않게 자주 다시 그림
setInterval(renderStatus, 1000);
document.addEventListener('visibilitychange', () => {
    if (document.visibilityState === 'visible') { if (socket.connected) socket.disconnect(); socket.connect(); refresh(); loadRounds(); }
});
renderAll();
