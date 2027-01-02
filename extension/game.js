/* 시작이 켜져 있으면 금액을 확인하고 색 버튼을 누른 뒤 정정한다. 정지가 오면 바로 멈춘다. */
(() => {
if (globalThis.__hiloGameFile) return;
globalThis.__hiloGameFile = true;
const MARK = 'hilo-pick-mark';
const RED_MAX = 50000000;

let busy = false;
let tickAgain = false;
let stopCleared = true;

function ensureStyle() {
    if (document.getElementById('hilo-pick-style')) return;
    const style = document.createElement('style');
    style.id = 'hilo-pick-style';
    style.textContent = '.' + MARK + '{outline:3px solid #ffd54f !important;outline-offset:2px;}';
    (document.head || document.documentElement).appendChild(style);
}

function isHilo() {
    return /gtype=hilo/i.test(location.search) || !!document.querySelector('#bet_red');
}

function colorButton(color) {
    const word = color === 'RED' ? 'RED' : 'BLACK';
    return [...document.querySelectorAll('button')].find((button) => {
        const title = button.querySelector('.btn_tit_1');
        return title && title.textContent.trim() === word;
    }) || null;
}

function storageGet(keys) {
    return new Promise((resolve) => chrome.storage.local.get(keys, resolve));
}

function storageSet(values) {
    return new Promise((resolve) => chrome.storage.local.set(values, resolve));
}

function tell(kind, text) {
    chrome.runtime.sendMessage({ type: 'telegram', kind, text }).catch(() => {});
}

function logEvent(text, gameID) {
    const at = Date.now();
    const d = new Date(at);
    const date = `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, '0')}-${String(d.getDate()).padStart(2, '0')}`;
    const when = `${d.getMonth() + 1}월 ${d.getDate()}일 ${String(d.getHours()).padStart(2, '0')}:${String(d.getMinutes()).padStart(2, '0')}:${String(d.getSeconds()).padStart(2, '0')}`;
    chrome.runtime.sendMessage({
        type: 'bet-log',
        row: { id: `e-${at}`, kind: 'event', text, gameID: gameID || 0, at, date, when },
    }).catch(() => {});
}

function logBet(row) {
    const at = Date.now();
    const d = new Date(at);
    const date = `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, '0')}-${String(d.getDate()).padStart(2, '0')}`;
    const when = `${d.getMonth() + 1}월 ${d.getDate()}일 ${String(d.getHours()).padStart(2, '0')}:${String(d.getMinutes()).padStart(2, '0')}:${String(d.getSeconds()).padStart(2, '0')}`;
    chrome.runtime.sendMessage({
        type: 'bet-log',
        row: {
            ...row,
            at,
            date,
            when,
            id: `${row.hilo ? 'h' : 'b'}-${row.gameID}`,   // [2026-12-29 동시 모드] 같은 판의 색 기록과 HL 기록이 안 겹치게
            sent: row.sent !== false,
        },
    }).catch(() => {});
}

function callPage(kind, amount, color, gameID) {
    return new Promise((resolve) => {
        let done = false;
        const finish = (result) => {
            if (done) return;
            done = true;
            resolve(result || { ok: false, reason: '응답 없음' });
        };
        const timer = setTimeout(() => finish({ ok: false, reason: '응답 없음' }), kind === 'moneyFresh' ? 8000 : 4000);
        chrome.runtime.sendMessage({ type: 'bet-act', kind, amount, color, gameID: gameID || 0 }, (result) => {
            clearTimeout(timer);
            finish(result);
        });
    });
}

/* [2026-12-25] 못 건 이유 기록: 픽(gameID)마다 arm·commit 실패 이유를 모아 두고,
   픽이 바뀌었는데 그 판에 배팅이 없었으면 서버 기록(event)으로 한 줄 남긴다. 배팅 로직은 건드리지 않는다. */
const miss = { gameID: 0, pickAt: 0, seenAt: 0, firstTry: 0, lastTry: 0, tries: 0, reasons: {}, bet: false, ticks: {} };
let tickSource = '';

function sec(ms) {
    return (Math.max(0, ms) / 1000).toFixed(1) + 's';
}

function flushMiss(lastBet) {
    const gid = miss.gameID;
    if (!gid) return;
    const placed = miss.bet || (lastBet && Number(lastBet.gameID) === gid);
    if (!placed) {
        let text;
        if (!miss.tries) {
            text = `❌ 못 걸음 #${gid} · 시도 없음(탭 멈춤 의심) · 픽 뒤 첫 확인 +${sec(miss.seenAt - miss.pickAt)}`;
        } else {
            const why = Object.entries(miss.reasons).sort((a, b) => b[1] - a[1])
                .map(([k, n]) => `${k} ${n}`).join(', ');
            text = `❌ 못 걸음 #${gid} · ${why} · 시도 ${miss.tries}번 · 첫 확인 +${sec(miss.seenAt - miss.pickAt)} 첫 시도 +${sec(miss.firstTry - miss.pickAt)} 마지막 +${sec(miss.lastTry - miss.pickAt)}`;
        }
        const ticks = Object.entries(miss.ticks).map(([k, n]) => `${k} ${n}`).join('/');
        if (ticks) text += ` · 틱 ${ticks}`;
        logEvent(text, gid);
    }
    miss.gameID = 0;
}

function trackPick(saved) {
    const pick = saved.lastPick || {};
    const gid = Number(pick.gameID) || 0;
    if (!gid || (pick.color !== 'RED' && pick.color !== 'BLACK' && pick.color !== 'HI' && pick.color !== 'LO')) return;
    if (miss.gameID === gid) return;
    flushMiss(saved.lastBet);
    miss.gameID = gid;
    miss.pickAt = Math.floor(Number(pick.at) || Date.now());
    miss.seenAt = Date.now();
    miss.firstTry = 0;
    miss.lastTry = 0;
    miss.tries = 0;
    miss.reasons = {};
    miss.bet = false;
    miss.ticks = {};
}

function noteTick(source) {
    if (!miss.gameID) return;
    miss.ticks[source] = (miss.ticks[source] || 0) + 1;
}

// '시간 아님'을 남은 시간으로 나눠 적는다: 판번호 다름(아직 다음 판 안 뜸) / 시간 촉박(1.5초 이하) / 시간 지남
function timeWhy(result) {
    const remain = Number(result && result.remain);
    if (!Number.isFinite(remain)) return '시간 아님';
    if (remain > 1500) return '시간 아님·판번호 다름';
    if (remain > 0) return '시간 아님·촉박';
    return '시간 아님·지남';
}

function noteMiss(gameID, stage, reason) {
    if (Number(gameID) !== miss.gameID) return;
    const now = Date.now();
    miss.tries += 1;
    miss.firstTry = miss.firstTry || now;
    miss.lastTry = now;
    const key = `${stage} ${reason || '이유 없음'}`;
    miss.reasons[key] = (miss.reasons[key] || 0) + 1;
}

function noteBet(gameID) {
    if (Number(gameID) === miss.gameID) miss.bet = true;
}

// [2026-12-29 사용자] 보유금은 색·HL 이 같이 쓴다 → 색의 '실제 수익'(보유 − 시작 보유)에서 색 판 시작 뒤 HL 이 벌거나 잃은 돈(서버 HL 기록 hlShare)은 뺀다.
function hlSinceStart(saved) {
    return Math.floor(Number(saved && saved.hlShare) || 0);
}

function heldProfit(saved, money) {
    const start = Math.floor(Number(saved && saved.sessionStart));
    const now = Math.floor(Number(money));
    if (!Number.isSafeInteger(start) || start < 0 || !Number.isSafeInteger(now) || now < 0) return null;
    return now - start - hlSinceStart(saved);
}

async function readHeldProfit(saved) {
    const start = Math.floor(Number(saved && saved.sessionStart));
    if (!Number.isSafeInteger(start) || start < 0) return null;
    const snap = await callPage('money', 0, '');
    if (!snap || !snap.ok) return heldProfit(saved, saved && saved.tableMoney);
    return heldProfit(saved, snap.balance);
}

function mutePage() {
    document.querySelectorAll('audio,video').forEach((el) => {
        el.muted = true;
        el.volume = 0;
    });
    chrome.runtime.sendMessage({ type: 'mute' }).catch(() => {});
}

function paint(saved) {
    if (!isHilo()) return;
    ensureStyle();
    mutePage();
    document.querySelectorAll('.' + MARK).forEach((el) => el.classList.remove(MARK));
    const color = saved && saved.lastPick && saved.lastPick.color;
    if (color !== 'RED' && color !== 'BLACK') return;
    const button = colorButton(color);
    if (button) button.classList.add(MARK);
}

function nextAmount(saved, step) {
    const base = Math.floor(Number(saved.betAmount));
    if (!Number.isSafeInteger(base) || base < 5000) return null;
    if (saved.betMode !== 'martin') return base;
    const n = Math.floor(Number(step === undefined ? saved.martinStep : step) || 0);
    if (n < 0 || n > 20) return null;
    if (saved.martinCustom) {
        const list = Array.isArray(saved.martinPlan) ? saved.martinPlan : [];
        if (n >= list.length) return null;
        const raw = Math.floor(Number(list[n]));
        if (!Number.isSafeInteger(raw) || raw < 5000) return null;
        return raw;
    }
    const amount = base * (2 ** n);
    return Number.isSafeInteger(amount) ? amount : null;
}

async function holdClock(patch) {
    const saved = await storageGet({ sessionStartedAt: 0, sessionPausedAt: 0 });
    const started = Math.floor(Number(saved.sessionStartedAt) || 0);
    const held = Math.floor(Number(saved.sessionPausedAt) || 0);
    await storageSet({
        ...patch,
        running: false,
        paused: true,
        sessionPausedAt: held || (started ? Date.now() : 0),
    });
}

function timerDue(saved) {
    if (!saved.stopTimerOn) return false;
    const mins = Math.floor(Number(saved.stopTimerMin) || 0);
    const started = Math.floor(Number(saved.sessionStartedAt) || 0);
    if (mins < 1 || !started) return false;
    return Date.now() - started >= mins * 60000;
}

function addedProfit(amount, rateText) {
    const text = String(rateText || '');
    if (!/^\d+(\.\d+)?$/.test(text)) return null;
    const parts = text.split('.');
    const frac = parts[1] || '';
    const scale = 10 ** frac.length;
    const rate = Number(parts[0]) * scale + Number(frac || '0');
    if (!Number.isSafeInteger(rate) || !scale) return null;
    const payout = Math.round((amount * rate) / scale);
    if (!Number.isSafeInteger(payout)) return null;
    return payout - amount;
}

const SAVED_KEYS = {
    hiloLive: false,   // [2026-12-29] HL 실전 연결 여부
    hiloLast: null,    // 연결된 데스크가 마지막으로 적은 판 (결과 맞추기용)
    hiloBoth: false,   // [2026-12-29 사용자] 동시 모드: 색 + HL 한 판에 둘 다
    hiloPick: null,    // 동시 모드의 HL 신호 (색 신호는 lastPick)
    hiloBetLock: 0,    // 동시 모드 HL 배팅 잠금 (회차)
    hiloLastBet: null, // 동시 모드 HL 마지막 배팅
    hlProfit: 0,       // [2026-12-29] HL 만의 수익(원) — 색 sessionProfit 과 섞지 않음 (표시용 집계)
    hlShare: 0,        // 색 판 시작 뒤 HL 이 움직인 돈(원) — 서버 HL 기록 기준 (색 목표·장부에서 뺌)
    running: false,
    standby: false,   // [2026-12-28] 다른 컴퓨터가 활성이면 걸지 않음
    betMode: 'fixed',
    betAmount: 10000,
    stopWin: 0,
    stopLose: 0,
    martinStep: 0,
    sessionProfit: 0,
    lastPick: null,
    lastBet: null,
    betLock: 0,
    betState: '',
    sessionWagered: 0,
    streakStopOn: false,
    streakStopN: 4,
    winKeepOn: false,   // [2027-01-02 사용자] 2연승 이상 뒤 첫 실패는 부스트를 안 올리고 처음 금액부터 다시
    winStreak: 0,       // 색 채굴 연속 성공 수(위 옵션용)
    knownResults: [],
    stopTimerOn: false,
    stopTimerMin: 60,
    sessionStartedAt: 0,
    sessionPausedAt: 0,
    stopAfterWin: false,
    martinCustom: false,
    martinPlan: [],
    sessionStart: null,
    tableMoney: null,
};

function rememberedColor(saved, gameID) {
    const known = Array.isArray(saved.knownResults) ? saved.knownResults : [];
    const row = known.find((item) => item && Number(item.gameID) === Number(gameID));
    const color = row && row.actual;
    return color === 'RED' || color === 'BLACK' || color === 'JOKER' ? color : '';
}

async function settleHilo(saved, bet, key = 'lastBet') {
    // [사용자 요청 2026-12-29] 하이로우 실전: 결과·손익은 서버 연습 데스크의 그 판 기록(hiloLast)으로 맞춘다. 봇 단계(martinStep)는 안 건드림.
    const last = saved.hiloLast || null;
    const pick = saved.lastPick || {};
    if (!last || Number(last.gid) !== Number(bet.gameID)) {
        const moved = Number(pick.gameID) > Number(bet.gameID) + 2;
        if (!moved) return saved;   // 서버가 아직 그 판을 안 적음 → 기다림
        const next = { ...saved, [key]: { ...bet, settled: true, unknown: true } };
        await storageSet({ [key]: next[key], ...(key === 'lastBet' ? { bettingNow: false, betState: '결과 확인 못 함 (서버 기록 없음)' } : {}) });
        logBet({ gameID: bet.gameID, color: bet.color, amount: bet.amount, result: '?', delta: null, profit: Math.floor(Number(key === 'lastBet' ? saved.sessionProfit : saved.hlProfit) || 0), step: 0, hilo: true, rate: bet.srvRate || '' });
        return next;
    }
    const win = !!last.win;
    const deltaC = Number(last.delta);
    const delta = win ? Math.round(bet.amount * ((Number(bet.srvRate) || Number(last.rate) || 1) - 1)) : -bet.amount;
    // [2026-12-29 사용자] 색·HL 수익 완전 분리: HL(hiloLastBet) 정산은 hlProfit 에만 더하고 색 sessionProfit 은 안 건드림
    const freshP = await storageGet({ sessionProfit: 0, hlProfit: 0 });
    const hlOnly = key !== 'lastBet';
    let profit = Math.floor(Number(hlOnly ? freshP.hlProfit : freshP.sessionProfit) || 0) + delta;
    let running = saved.running;
    let betState = win ? `${bet.color} 성공 +${delta}원` : `${bet.color} 실패 ${delta}원`;
    if (win && saved.stopAfterWin && key === 'lastBet') { running = false; betState = '맞춰서 멈춤'; }   // 동시 모드에선 '성공 뒤 정지'는 색 쪽이 정함
    const stopLose = Math.floor(Number(saved.stopLose) || 0);
    const stopWin = Math.floor(Number(saved.stopWin) || 0);
    const real = await readHeldProfit(saved);
    if (key === 'lastBet' && stopWin > 0 && real !== null && real >= stopWin) { running = false; betState = '목표를 채워서 멈춤'; tell('goal', '목표 금액을 채워서 멈췄습니다.'); }
    else if (key === 'lastBet' && stopLose > 0 && profit <= -stopLose) { running = false; betState = '목표에 못 미쳐서 멈춤'; tell('miss', '목표에 못 미쳐서 멈췄습니다.'); }
    // HL(hiloLastBet)의 목표·한도는 실전 카드(서버)가 맡음
    const next = { ...saved, ...(hlOnly ? { hlProfit: profit } : { sessionProfit: profit }), running, betState, [key]: { ...bet, settled: true } };
    if (key === 'lastBet') {
        await storageSet({
            sessionProfit: profit, running, paused: !running, betState, lastBet: next.lastBet, bettingNow: false,
            sessionPausedAt: running ? 0 : (Math.floor(Number(saved.sessionPausedAt) || 0) || (Math.floor(Number(saved.sessionStartedAt) || 0) ? Date.now() : 0)),
            stopAfterWin: running ? !!saved.stopAfterWin : false,
        });
    } else {
        await storageSet({ hlProfit: profit, hiloLastBet: next.hiloLastBet, hlState: betState });   // HL 정산: hlProfit 만 · 봇(색) 켜짐/꺼짐·sessionProfit 은 안 건드림
    }
    if (!running && key === 'lastBet') await callPage('clear', 0, '');
    logBet({ gameID: bet.gameID, color: bet.color, amount: bet.amount, result: String(last.actual || (win ? '성공' : '실패')), delta, profit, step: 0, hilo: true, deskDelta: Number.isFinite(deltaC) ? deltaC : null, rate: bet.srvRate || last.rate || '' });
    return next;
}

async function settle(saved) {
    const bet = saved.lastBet;
    const pick = saved.lastPick || {};
    if (!bet || bet.settled) return saved;
    if (bet.hilo) return settleHilo(saved, bet);
    const color = rememberedColor(saved, bet.gameID);
    if (!color) {
        const moved = pick.gameID && Number(bet.gameID) !== Number(pick.gameID);
        const needsResult = saved.betMode === 'martin' || saved.stopWin > 0 || saved.stopLose > 0;
        if (moved && needsResult) {
            await storageSet({ betState: '우리 페이지 결과를 기다림' });
            chrome.runtime.sendMessage({ type: 'need-result' }).catch(() => {});
            return { ...saved, waitResult: true };
        }
        return saved;
    }
    const found = { color };
    const win = found.color === bet.color;
    let profit = Math.floor(Number(saved.sessionProfit) || 0);
    if (win) {
        const gain = addedProfit(bet.amount, bet.rate);
        if (gain === null) return saved;
        profit += gain;
    } else {
        profit -= bet.amount;
    }
    // [2027-01-02 11:18 사용자 "2연승 이상 했어, 그리고 패를 했을 땐 1개만 먹었다고 생각하고 다음번 마틴을 1C 가 아닌 0.5C 부터 다시 시작 · 맞틀맞틀 때는 원래 하던 대로"]
    //   winKeepOn: 부스트 처음 금액(0단계)에서, 바로 앞까지 2번 이상 연달아 성공한 뒤의 첫 실패는 단계를 올리지 않는다(다음도 처음 금액).
    //   그다음 실패부터는 원래대로 올라간다(연속 성공 수가 0 이 되므로). 어제·오늘 실제 신호 대입: 6C 이상까지 간 묶음 43 → 33 · 36 → 28.
    const prevStep = Math.floor(Number(saved.martinStep) || 0);
    const prevWins = Math.floor(Number(saved.winStreak) || 0);
    const keep = !win && !!saved.winKeepOn && saved.betMode === 'martin' && prevStep === 0 && prevWins >= 2;
    const winStreak = win ? prevWins + 1 : 0;
    const step = win ? 0 : (keep ? 0 : prevStep + 1);
    const stopWin = Math.floor(Number(saved.stopWin) || 0);
    const stopLose = Math.floor(Number(saved.stopLose) || 0);
    const streakN = Math.floor(Number(saved.streakStopN) || 0);
    let running = saved.running;
    let betState = saved.betState;
    if (win && saved.stopAfterWin) {
        running = false;
        betState = '맞춰서 멈춤';
    } else if (saved.streakStopOn && streakN > 0 && step >= streakN) {
        running = false;
        betState = `${streakN}연패로 멈춤`;
        tell('emergency', `${streakN}연패라서 멈췄습니다.`);
    }
    // [사용자 요청 2026-12-25] 4연패 'Attention search bot check' 텔레그램은 안 보냄 (6연속 실패부터 서버가 결과·보유와 같이 보냄)
    const real = await readHeldProfit(saved);
    if (stopWin > 0 && real !== null && real >= stopWin) {
        running = false;
        betState = '목표를 채워서 멈춤';
        tell('goal', '목표 금액을 채워서 멈췄습니다.');
    } else if (stopLose > 0 && profit <= -stopLose) {
        running = false;
        betState = '목표에 못 미쳐서 멈춤';
        tell('miss', '목표에 못 미쳐서 멈췄습니다.');
    }
    const next = {
        ...saved,
        sessionProfit: profit,
        martinStep: step,
        winStreak,
        running,
        betState,
        lastBet: { ...bet, settled: true },
    };
    await storageSet({
        sessionProfit: profit,
        martinStep: step,
        winStreak,
        running,
        paused: !running,
        betState,
        lastBet: next.lastBet,
        bettingNow: false,
        sessionPausedAt: running ? 0 : (Math.floor(Number(saved.sessionPausedAt) || 0) || (Math.floor(Number(saved.sessionStartedAt) || 0) ? Date.now() : 0)),
        stopAfterWin: running ? !!saved.stopAfterWin : false,
    });
    if (!running) await callPage('clear', 0, '');
    if (!running && /연패로 멈춤/.test(betState)) logEvent(betState, bet.gameID);
    logBet({
        gameID: bet.gameID,
        color: bet.color,
        amount: bet.amount,
        result: found.color,
        delta: win ? (profit - Math.floor(Number(saved.sessionProfit) || 0)) : -bet.amount,
        profit,
        step,
    });
    return next;
}

async function place(saved) {
    const pick = saved.lastPick || {};
    const isHilo = !!pick.hilo;   // [사용자 요청 2026-12-29] 하이로우 실전: 서버 연습 데스크가 준 HI/LO·금액 그대로 (봇 금액표·단계는 안 씀)
    if (isHilo ? (pick.color !== 'HI' && pick.color !== 'LO') : (pick.color !== 'RED' && pick.color !== 'BLACK')) return;
    if (!pick.gameID) return;
    if (Number(saved.betLock) === Number(pick.gameID) || (saved.lastBet && Number(saved.lastBet.gameID) === Number(pick.gameID))) return;
    if (timerDue(saved)) {
        await holdClock({ betState: '시간이 되어 멈춤', bettingNow: false });
        await callPage('clear', 0, '');
        return;
    }
    const amount = isHilo ? (Math.floor(Number(pick.amount) || 0) >= 5000 ? Math.floor(Number(pick.amount)) : null) : nextAmount(saved);
    if (isHilo && amount === null) return;   // 서버가 금액을 안 줬으면 이 판은 안 건다
    if (amount === null || amount > RED_MAX) {
        const why = saved.betMode === 'martin' && saved.martinCustom && amount === null
            ? '정한 금액이 없어 멈춤'
            : '한도를 넘어 멈춤';
        await holdClock({ betState: why });
        await callPage('clear', 0, '');
        return;
    }
    const stopLose = Math.floor(Number(saved.stopLose) || 0);
    const profitNow = Math.floor(Number(saved.sessionProfit) || 0);
    if (stopLose > 0 && profitNow - amount <= -stopLose) {
        await holdClock({ betState: '목표에 못 미쳐서 멈춤' });
        tell('miss', '다음 판을 지면 손해 한도를 넘어서 멈췄습니다.');
        await callPage('clear', 0, '');
        return;
    }
    const fresh = await storageGet({ running: false, betLock: 0, lastBet: null });
    if (!fresh.running) return;
    if (Number(fresh.betLock) === Number(pick.gameID) || (fresh.lastBet && Number(fresh.lastBet.gameID) === Number(pick.gameID))) return;
    const armed = await callPage('arm', amount, pick.color, pick.gameID);
    if (!armed.ok) {
        noteMiss(pick.gameID, '준비', armed.reason === '시간 아님' ? timeWhy(armed) : armed.reason);
        const wait = ['시간 아님', '잠김', '처리중', '응답 없음', '실행 실패', '프레임 없음'];
        if (wait.includes(armed.reason)) return;
        await callPage('clear', 0, '');
        await holdClock({ betState: armed.reason === '금액 불일치' ? '금액이 달라 멈춤' : '금액 확인이 안 되어 멈춤' });
        flushMiss(null);
        return;
    }
    const again = await storageGet({ running: false });
    if (!again.running) {
        await callPage('clear', 0, '');
        return;
    }
    await storageSet({ betLock: pick.gameID });
    const committed = await callPage('commit', amount, pick.color, pick.gameID);
    if (!committed.clicked) {
        noteMiss(pick.gameID, '클릭', committed.reason === '시간 아님' ? timeWhy(committed) : committed.reason);
        const held = await storageGet({ lastBet: null });
        if (held.lastBet && Number(held.lastBet.gameID) === Number(pick.gameID)) return;
        await callPage('clear', 0, '');
        await storageSet({ betLock: 0 });
        if (committed.reason === '금액 불일치') {
            logBet({
                gameID: pick.gameID,
                color: pick.color,
                amount,
                result: '',
                sent: false,
                delta: null,
                profit: Math.floor(Number(saved.sessionProfit) || 0),
                step: Math.floor(Number(saved.martinStep) || 0),
            });
            await holdClock({ betState: '금액이 달라 멈춤' });
            flushMiss(null);
        }
        return;
    }
    noteBet(pick.gameID);
    colorClickAt = Date.now();   // [2026-12-31] HL 걸기 확인용: 색 금액이 보유금에 반영될 시간을 주려고 시각만 적어 둠 (색 걸기 동작은 그대로)
    await storageSet({
        betLock: pick.gameID,
        lastBet: {
            gameID: pick.gameID,
            color: pick.color,
            amount,
            rate: committed.rate || '',
            settled: false,
            ...(isHilo ? { hilo: true, desk: pick.desk, srvRate: pick.rate, prev: pick.prev } : {}),
        },
        betState: `${amount}원 ${pick.color === 'RED' ? '빨강' : pick.color === 'BLACK' ? '검정' : `${pick.color} (${pick.prev || ''} ${pick.rate || ''}배)`}`,
        running: committed.ok ? again.running : false,
        bettingNow: true,
        sessionWagered: Math.floor(Number(saved.sessionWagered) || 0) + amount,
    });
    logBet({
        gameID: pick.gameID,
        color: pick.color,
        amount,
        result: '',
        delta: null,
        profit: Math.floor(Number(saved.sessionProfit) || 0),
        step: Math.floor(Number(saved.martinStep) || 0),
        ...(isHilo ? { hilo: true } : {}),
    });
    if (!committed.ok) {
        await callPage('clear', 0, '');
        await holdClock({ betState: '정정이 안 되어 멈춤' });
    }
}

/* [사용자 요청 2026-12-29] 동시 모드: 색 배팅(place)과 별개로 같은 판에 HL 도 건다. 잠금·마지막 배팅은 따로(hiloBetLock·hiloLastBet). */
async function runHilo() {
    const s2 = await storageGet(SAVED_KEYS);
    if (!s2.hiloLive || s2.standby) return;
    if (s2.hiloLastBet && !s2.hiloLastBet.settled) await settleHilo(s2, s2.hiloLastBet, 'hiloLastBet');
    const s3 = await storageGet(SAVED_KEYS);
    if (s3.hiloLive && !s3.standby) await placeHilo(s3);
}

async function placeHilo(saved) {
    const pick = saved.hiloPick || {};
    if (pick.color !== 'HI' && pick.color !== 'LO') return;
    if (!pick.gameID) return;
    if (Number(saved.hiloBetLock) === Number(pick.gameID) || (saved.hiloLastBet && Number(saved.hiloLastBet.gameID) === Number(pick.gameID))) return;
    const amount = Math.floor(Number(pick.amount) || 0) >= 5000 ? Math.floor(Number(pick.amount)) : null;
    if (amount === null || amount > RED_MAX) return;
    const fresh = await storageGet({ hiloLive: false, hiloBetLock: 0, hiloLastBet: null });
    if (!fresh.hiloLive) return;
    if (Number(fresh.hiloBetLock) === Number(pick.gameID) || (fresh.hiloLastBet && Number(fresh.hiloLastBet.gameID) === Number(pick.gameID))) return;
    // [2026-12-31 23:45 사용자 "만들어"] 걸린 걸 확인한 뒤에만 '걸었다'고 적는다.
    //   전엔 버튼을 누르기만 하면 걸린 것으로 적어서, 사이트에 안 들어간 판도 실전 기록·수익·다음 금액 계산에 들어갔다(안 잃은 돈을 되찾겠다고 45C 를 누름).
    //   → 누르기 직전 사이트 보유금을 읽어 두고, 누른 뒤 보유금이 건 금액만큼 줄었는지 본다. 안 줄었으면 '못 걸음'으로 적는다.
    const sinceColor = Date.now() - colorClickAt;
    if (colorClickAt && sinceColor >= 0 && sinceColor < 2000) await waitMs(2000 - sinceColor);   // 같은 판 색 금액이 보유금에 먼저 반영되게
    const before = await callPage('moneyFresh', 0, '');
    const armed = await callPage('arm', amount, pick.color, pick.gameID);
    if (!armed.ok) return;   // 시간 아님·처리중(색 클릭 직후) 등은 다음 틱에 다시
    await storageSet({ hiloBetLock: pick.gameID });
    const committed = await callPage('commit', amount, pick.color, pick.gameID);
    if (!committed.clicked) {
        await storageSet({ hiloBetLock: 0 });
        if (committed.reason === '금액 불일치') await callPage('clear', 0, '');
        return;
    }
    let placed = true;
    let seen = '';
    if (before && before.ok && Number.isSafeInteger(before.balance)) {
        let checked = false;
        placed = false;
        for (let i = 0; i < 3 && !placed; i += 1) {
            await waitMs(i === 0 ? 900 : 1200);
            const after = await callPage('moneyFresh', 0, '');
            if (after && after.ok && Number.isSafeInteger(after.balance)) {
                checked = true;
                seen = `보유 ${before.balance}→${after.balance}`;
                if (before.balance - after.balance >= amount) placed = true;
            }
        }
        if (!checked) placed = true;   // 보유금을 한 번도 못 읽었으면 전처럼 걸린 것으로 둔다 (확인 못 한 걸 '못 걸음'으로 지우지 않게)
    }
    if (!placed) {
        // 눌렀지만 사이트 보유금이 안 줄었다 = 안 걸림. 이 판은 다시 누르지 않고(잠금 유지) '못 걸음'으로만 적는다 — 서버의 다음 금액 계산에도 안 들어감
        await storageSet({ hiloBetLock: pick.gameID, hlState: `HL 못 걸음 · 눌렀지만 사이트에 안 들어감 (${seen})` });
        logBet({ gameID: pick.gameID, color: pick.color, amount, result: '', sent: false, delta: null, profit: Math.floor(Number(saved.hlProfit) || 0), step: 0, hilo: true, rate: pick.rate || '' });
        return;
    }
    await storageSet({
        hiloBetLock: pick.gameID,
        hiloLastBet: { gameID: pick.gameID, color: pick.color, amount, rate: committed.rate || '', settled: false, hilo: true, desk: pick.desk, srvRate: pick.rate, prev: pick.prev },
        hlState: `${amount}원 ${pick.color} (${pick.prev || ''} ${pick.rate || ''}배)`,
        sessionWagered: Math.floor(Number(saved.sessionWagered) || 0) + amount,
    });
    logBet({ gameID: pick.gameID, color: pick.color, amount, result: '', delta: null, profit: Math.floor(Number(saved.hlProfit) || 0), step: 0, hilo: true, rate: pick.rate || '' });
}

let colorClickAt = 0;   // [2026-12-31] 색을 마지막으로 누른 시각 (HL 걸기 확인용)
let moneyAt = 0;
let lastMoney = null;
let seenResult = 0;
let moneyRefreshBusy = false;
let moneyRefreshAgain = false;

async function rememberMoney() {
    const now = Date.now();
    if (now - moneyAt < 2000) return;
    moneyAt = now;
    const snap = await callPage('money', 0, '');
    if (!snap || !snap.ok || !Number.isSafeInteger(snap.balance)) return;
    if (snap.balance === lastMoney) return;
    lastMoney = snap.balance;
    await storageSet({ tableMoney: snap.balance });
}

function waitMs(ms) {
    return new Promise((resolve) => setTimeout(resolve, ms));
}

async function refreshMoneySoon() {
    if (moneyRefreshBusy) {
        moneyRefreshAgain = true;
        return;
    }
    moneyRefreshBusy = true;
    try {
        await waitMs(1500);
        for (let i = 0; i < 3; i += 1) {
            const snap = await callPage('moneyFresh', 0, '');
            if (snap && snap.ok && Number.isSafeInteger(snap.balance)) {
                lastMoney = snap.balance;
                moneyAt = Date.now();
                await storageSet({ tableMoney: snap.balance });
            }
            if (i < 2) await waitMs(1200);
        }
    } finally {
        moneyRefreshBusy = false;
        if (moneyRefreshAgain) {
            moneyRefreshAgain = false;
            refreshMoneySoon();
        }
    }
}

function noteRound(saved) {
    const rows = Array.isArray(saved && saved.knownResults) ? saved.knownResults : [];
    const latest = rows.length ? Math.floor(Number(rows[rows.length - 1].gameID) || 0) : 0;
    if (!latest || latest === seenResult) return;
    seenResult = latest;
    refreshMoneySoon();
}

/* 읽기 전용 조사. 배팅 버튼·금액 입력은 누르거나 바꾸지 않는다. */
let probeRound = '';

function pageRoundId() {
    const node = document.querySelector('.roulette_game_id');
    const text = (node && node.textContent) || '';
    const match = text.match(/(\d{6,})/);
    return match ? match[1] : '';
}

function hiLoGameFields(game) {
    if (!game || (typeof game !== 'object' && typeof game !== 'function')) return [];
    const out = [];
    Object.keys(game).forEach((key) => {
        if (!/hi|lo|high|low/i.test(key)) return;
        let value;
        try { value = game[key]; } catch (e) { return; }
        if (typeof value === 'number' || typeof value === 'string') out.push({ key, value });
        else out.push({ key });
    });
    return out;
}

function readPageGameFields() {
    const direct = hiLoGameFields(window.game);
    if (direct.length || window.game) return { seen: !!window.game, fields: direct };
    const mark = 'hilo-probe-game';
    let holder = document.getElementById(mark);
    if (!holder) {
        holder = document.createElement('script');
        holder.id = mark;
        holder.textContent = '(function(){try{var g=window.game;var out=[];if(g&&typeof g==="object"){Object.keys(g).forEach(function(k){if(!/hi|lo|high|low/i.test(k))return;var v;try{v=g[k];}catch(e){return;}if(typeof v==="number"||typeof v==="string")out.push({key:k,value:v});else out.push({key:k});});}document.documentElement.setAttribute("data-hilo-probe-game",JSON.stringify({seen:!!g,fields:out}));}catch(e){document.documentElement.setAttribute("data-hilo-probe-game",JSON.stringify({seen:false,fields:[]}));}})();';
        (document.documentElement || document.head).appendChild(holder);
    }
    try {
        const raw = document.documentElement.getAttribute('data-hilo-probe-game');
        const parsed = raw ? JSON.parse(raw) : null;
        if (parsed && Array.isArray(parsed.fields)) return { seen: !!parsed.seen, fields: parsed.fields };
    } catch (e) { /* 페이지가 막으면 빈 목록 */ }
    return { seen: false, fields: [] };
}

function cardHints() {
    const rows = [];
    document.querySelectorAll('[round]').forEach((el) => {
        const img = el.querySelector('img');
        const text = String(el.textContent || '').replace(/\s+/g, ' ').trim().slice(0, 40);
        const cls = String(el.className || '').slice(0, 80);
        const src = img ? String(img.getAttribute('src') || '').split('/').pop().slice(0, 40) : '';
        const alt = img ? String(img.getAttribute('alt') || '').slice(0, 20) : '';
        if (!text && !cls && !src && !alt) return;
        rows.push({
            round: String(el.getAttribute('round') || '').slice(-8),
            cls,
            text,
            src,
            alt,
        });
    });
    return rows.slice(-4);
}

function probeHiLo() {
    if (!isHilo()) return;
    const buttons = [...document.querySelectorAll('button')].map((button) => {
        const title = button.querySelector('.btn_tit_1');
        return title ? String(title.textContent || '').trim() : '';
    }).filter(Boolean);
    const rates = [...document.querySelectorAll('[id^="rate_"]')].map((el) => ({
        id: el.id,
        value: 'value' in el ? String(el.value || '').trim() : String(el.textContent || '').trim().slice(0, 20),
    }));
    const game = readPageGameFields();
    const found = {
        round: pageRoundId(),
        buttons,
        rates,
        cards: cardHints(),
        gameSeen: game.seen,
        game: game.fields,
    };
    console.log('[probeHiLo]', found);
    chrome.runtime.sendMessage({ type: 'probe_hilo', found }).catch(() => {});
}

function watchProbeRound() {
    if (!isHilo()) return;
    const id = pageRoundId();
    if (!id || id === probeRound) return;
    probeRound = id;
    probeHiLo();
}

async function stopForTime() {
    await holdClock({ betState: '시간이 되어 멈춤', bettingNow: false });
    await callPage('clear', 0, '');
}

async function tick(source) {
    if (!isHilo()) return;
    if (typeof source === 'string') tickSource = source;
    if (busy) {
        tickAgain = true;
        return;
    }
    busy = true;
    tickAgain = false;
    try {
        const saved = await storageGet(SAVED_KEYS);
        noteTick(tickSource || '기타');
        paint(saved);
        noteRound(saved);
        rememberMoney();
        // [사용자 요청 2026-12-29] 색(봇 START)과 HL(실전 카드)은 각자 스위치. 둘 다 꺼져 있을 때만 완전히 쉼.
        const colorOn = !!saved.running && !saved.standby;
        const hlOn = !!saved.hiloLive && !saved.standby;
        if (!colorOn && !hlOn) {
            miss.gameID = 0; // 멈춘 동안의 픽은 못 건 게 아니므로 기록하지 않는다
            if (!stopCleared) {
                stopCleared = true;
                await callPage('clear', 0, '');
            }
            return;
        }
        if (!colorOn) {
            // 색은 꺼짐, HL 만 — 색 쪽 정리만 하고 HL 로
            miss.gameID = 0;
            if (!stopCleared) { stopCleared = true; await callPage('clear', 0, ''); }
            if (!timerDue(saved)) await runHilo();
            return;
        }
        if (timerDue(saved)) {
            await stopForTime();
            return;
        }
        stopCleared = false;
        trackPick(saved);
        const settled = await settle(saved);
        if (settled.running) {
            const stopWin = Math.floor(Number(settled.stopWin) || 0);
            const real = stopWin > 0 ? await readHeldProfit(settled) : null;
            if (stopWin > 0 && real !== null && real >= stopWin) {
                await holdClock({ betState: '목표를 채워서 멈춤', bettingNow: false });
                tell('goal', '목표 금액을 채워서 멈췄습니다.');
                await callPage('clear', 0, '');
                return;
            }
        }
        if (settled.running && !settled.waitResult && !timerDue(settled)) await place(settled);
        else if (timerDue(settled)) await stopForTime();
        // [2026-12-29 사용자] HL 은 색 처리 뒤 같은 틱에서 (수익은 방금 저장된 값 위에)
        if (hlOn && !timerDue(settled)) await runHilo();
    } finally {
        busy = false;
        if (tickAgain) {
            tickAgain = false;
            tick();
        }
    }
}

if (!globalThis.__hiloGameLoop) {
    globalThis.__hiloGameLoop = true;
    globalThis.__hiloTick = () => tick('깨움');
    chrome.storage.onChanged.addListener((changes, area) => {
        if (area !== 'local') return;
        if (changes.running && changes.running.newValue === false) {
            stopCleared = true;
            callPage('clear', 0, '');
            storageSet({ bettingNow: false });
        }
        if (changes.knownResults || changes.lastPick || changes.hiloPick || changes.hiloLast || changes.hiloLive) tick('신호');
        if (changes.lastPick) storageGet({ lastPick: null }).then(paint);
    });
    setInterval(() => tick('시계'), 400);
    tick('시계');
    setTimeout(() => probeHiLo(), 5000);
    setInterval(watchProbeRound, 1000);
}
})();
