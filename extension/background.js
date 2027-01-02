/* 모바일 페이지와 같은 소켓을 듣고, 사용자가 고른 칸의 색만 저장한다. 클릭은 하지 않는다. */
const DEFAULT_ORIGIN = 'https://web-production-e9925121.up.railway.app';
const DEFAULT_SITE_HOSTS = ['bt-7979.com', 'bt-7777.com'];
const GAME_HOST_MATCH = 'https://*.tgame365.com/*';

function normalizeHost(raw) {
    let text = String(raw || '').trim().toLowerCase();
    if (!text) return '';
    text = text.replace(/^https?:\/\//, '');
    text = text.split('/')[0].split('?')[0].split('#')[0];
    text = text.replace(/:\d+$/, '');
    if (text.startsWith('www.')) text = text.slice(4);
    if (!/^[a-z0-9.-]+\.[a-z0-9.-]+$/.test(text) || text.includes('..')) return '';
    return text;
}

function hostMatches(host) {
    return [`https://${host}/*`, `https://*.${host}/*`];
}

function siteUrlPatterns(hosts) {
    const urls = [GAME_HOST_MATCH];
    (hosts || []).forEach((host) => {
        hostMatches(host).forEach((item) => {
            if (!urls.includes(item)) urls.push(item);
        });
    });
    return urls;
}

function cleanHosts(list) {
    const hosts = [];
    (Array.isArray(list) ? list : []).forEach((item) => {
        const host = normalizeHost(item);
        if (host && !hosts.includes(host)) hosts.push(host);
    });
    DEFAULT_SITE_HOSTS.forEach((host) => {
        if (!hosts.includes(host)) hosts.push(host);
    });
    return hosts;
}

function loadSiteHosts() {
    return new Promise((resolve) => {
        chrome.storage.local.get({ siteHosts: DEFAULT_SITE_HOSTS }, (saved) => {
            resolve(cleanHosts(saved.siteHosts));
        });
    });
}

function urlOnHost(url, host) {
    try {
        const parsed = new URL(url);
        return parsed.protocol === 'https:' && (parsed.hostname === host || parsed.hostname.endsWith(`.${host}`));
    } catch (e) {
        return false;
    }
}

async function queryTabs(patterns) {
    const found = [];
    const seen = new Set();
    for (const url of patterns || []) {
        try {
            const tabs = await chrome.tabs.query({ url });
            (tabs || []).forEach((tab) => {
                if (!tab || !tab.id || seen.has(tab.id)) return;
                seen.add(tab.id);
                found.push(tab);
            });
        } catch (e) { /* 아직 허용되지 않은 주소는 건너뛴다 */ }
    }
    return found;
}

async function applySiteScripts() {
    const hosts = await loadSiteHosts();
    try {
        const existing = await chrome.scripting.getRegisteredContentScripts();
        const ids = (existing || [])
            .filter((row) => String(row.id || '').startsWith('hilo-site-'))
            .map((row) => row.id);
        if (ids.length) await chrome.scripting.unregisterContentScripts({ ids });
    } catch (e) { /* 등록된 스크립트가 없으면 그대로 둔다 */ }
    const extra = hosts.filter((host) => !DEFAULT_SITE_HOSTS.includes(host));
    const jobs = [];
    extra.forEach((host) => {
        const matches = hostMatches(host);
        const key = host.replace(/\./g, '_');
        jobs.push({
            id: `hilo-site-${key}-site`,
            matches,
            js: ['site.js'],
            runAt: 'document_idle',
        });
        jobs.push({
            id: `hilo-site-${key}-awake`,
            matches,
            js: ['awake.js'],
            allFrames: true,
            runAt: 'document_start',
        });
        jobs.push({
            id: `hilo-site-${key}-game`,
            matches,
            js: ['game.js'],
            allFrames: true,
            runAt: 'document_idle',
        });
    });
    if (!jobs.length) return;
    try { await chrome.scripting.registerContentScripts(jobs); } catch (e) { /* 권한이 없으면 메뉴에서 다시 허용한다 */ }
}

async function pullSiteMemos() {
    const hosts = await loadSiteHosts();
    const tabs = await queryTabs(siteUrlPatterns(hosts).filter((item) => item !== GAME_HOST_MATCH));
    (tabs || []).forEach((tab) => {
        chrome.scripting.executeScript({
            target: { tabId: tab.id },
            func: () => {
                if (typeof globalThis.__hiloPullMemos === 'function') globalThis.__hiloPullMemos(true);
            },
        }).catch(() => {});
    });
}

let origin = DEFAULT_ORIGIN;
let pickKey = 'daily_mix';
let ws = null;
let retryMs = 1000;
let retryTimer = null;
let lastPanels = null;
let lastGameID = null;
let knownResults = [];

function cardColor(row) {
    if (!row) return '';
    if (row.joker === true || row.actual === 'JOKER' || row.result === 'JOKER') return 'JOKER';
    if (row.actual === 'RED' || row.actual === 'BLACK') return row.actual;
    if (row.color === 'RED' || row.color === 'BLACK') return row.color;
    return '';
}

function remember(rows) {
    const map = new Map(knownResults.map((row) => [row.gameID, row.actual]));
    for (const row of rows || []) {
        const id = Math.floor(Number(row && row.gameID));
        const actual = cardColor(row);
        if (!id || !actual) continue;
        map.set(id, actual);
    }
    knownResults = [...map.entries()].sort((a, b) => a[0] - b[0]).slice(-300)
        .map(([gameID, actual]) => ({ gameID, actual }));
}

function saveState(extra) {
    const current = (lastPanels && lastPanels.current) || {};
    const labels = (lastPanels && lastPanels.labels) || {};
    const color = current[pickKey];
    // [사용자 요청 2026-12-29] HL 실전 연결: 서버에 연결된 HL 데스크가 있으면 색 신호 대신 그 데스크의 HI/LO 신호·금액을 그대로 쓴다
    const hl = (lastPanels && lastPanels.hilo_live) || null;
    const hiloOn = !!(hl && hl.desk);
    const hiloPick = hiloOn ? {
        key: 'hilo',
        label: `HL ${hl.desk}`,
        color: hl.on !== false && (hl.pick === 'HI' || hl.pick === 'LO') && Math.floor(Number(hl.amount_won) || 0) >= 5000 ? hl.pick : null,
        gameID: Math.floor(Number(hl.gid) || 0) || lastGameID,
        at: Date.now(),
        hilo: true,
        desk: hl.desk,
        amount: Math.floor(Number(hl.amount_won) || 0),
        rate: Number(hl.rate) || 0,
        prev: hl.prev || '',
        why: hl.why || '',
    } : null;
    // [사용자 요청 2026-12-29] 동시 모드(hl.both): 색 신호는 lastPick 그대로(색 배팅 코드 그대로 씀), HL 신호는 hiloPick 으로 따로 → 한 판에 둘 다
    const both = hiloOn;   // [2026-12-29 사용자] 색·HL 완전 분리: 색 신호는 늘 lastPick, HL 은 hiloPick (각자 스위치)
    const hlActive = hiloOn && hl.active !== false;
    const colorPick = {
        key: pickKey,
        label: labels[pickKey] || '',
        color: color === 'RED' || color === 'BLACK' ? color : null,
        gameID: lastGameID,
        at: Date.now(),
    };
    const hlSince = hiloOn ? Math.floor(Number(hl.since) || 0) : 0;
    chrome.storage.local.get({ hlSince: 0, hlShare: 0 }, (cur) => {
        // [2026-12-29] 실전 카드에서 '금액 리셋'(since 바뀜)하면 확장의 HL 수익 집계도 0부터
        const resetHl = hlSince && hlSince !== Math.floor(Number(cur.hlSince) || 0);
        chrome.storage.local.set({
            origin,
            pickKey,
            labels,
            hiloLive: hlActive,   // HL 스위치(실전 카드) — 봇 START 와 무관
            hiloBoth: both,
            hiloPick: both ? hiloPick : null,
            hiloLast: hiloOn && hl.last ? hl.last : null,
            hiloWinStop: !!(hiloOn && hl.stop_after_win),   // HL 회수 끝나면 정지 (서버 상태)
            hiloDesk: hiloOn ? String(hl.desk || '') : '',
            hlShare: hiloOn ? Math.floor(Number(hl.pl_color) || 0) : Math.floor(Number(cur.hlShare) || 0),   // 색 판 시작 뒤 HL 이 움직인 돈 (서버 기록) → 색 목표·장부에서 뺌. [2026-12-30] HL 신호가 잠깐 비어도 0으로 안 만듦(0이 되면 목표 계산이 HL 수익까지 더해 일찍 멈춤)
            hlPl: hiloOn && hl.pl_since != null ? Math.floor(Number(hl.pl_since) || 0) : null,   // 연결 후 HL 수익 (서버 기록)
            ...(resetHl ? { hlSince, hlProfit: 0 } : {}),
            lastPick: colorPick,
            oxCells: Array.isArray(lastPanels && lastPanels[pickKey]) ? lastPanels[pickKey].slice(-24) : [],
            ...extra,
            ...(knownResults.length ? { knownResults } : {}),
        });
    });
}

function onFrame(text) {
    if (text.startsWith('0')) {
        ws.send('40' + JSON.stringify({ lite: true }));
        return;
    }
    if (text === '2') {
        ws.send('3');
        return;
    }
    if (!text.startsWith('42')) return;
    let msg;
    try {
        msg = JSON.parse(text.slice(2));
    } catch (e) {
        return;
    }
    if (!Array.isArray(msg) || !msg[0]) return;
    if (msg[0] === 'desk') {
        applyDesk(msg[1]);
        return;
    }
    if (msg[0] === 'bet_log_drop') {
        const id = msg[1] && String(msg[1].id || '');
        if (!id) return;
        chrome.storage.local.get({ betLog: [] }, (saved) => {
            const list = Array.isArray(saved.betLog) ? saved.betLog : [];
            chrome.storage.local.set({ betLog: list.filter((row) => row && row.id !== id) });
        });
        return;
    }
    if (msg[0] === 'snapshot' || msg[0] === 'results') {
        remember(msg[1] && msg[1].results);
        retryMs = 1000;
        saveState({ connected: true, error: '' });
        return;
    }
    if (msg[0] !== 'prediction' || !msg[1]) return;
    const data = msg[1];
    lastPanels = data.ox_panels || null;
    lastGameID = (data.next && data.next.gameID) || null;
    remember(data.recent);
    remember(data.history && data.history.rows);
    retryMs = 1000;
    saveState({ connected: true, error: '' });
}

function onPacket(text) {
    String(text).split('\u001e').forEach((part) => {
        if (part) onFrame(part);
    });
}

function connect() {
    if (retryTimer) {
        clearTimeout(retryTimer);
        retryTimer = null;
    }
    if (ws) {
        ws.onclose = null;
        try { ws.close(); } catch (e) { /* 이미 닫힘 */ }
        ws = null;
    }
    const root = origin.replace(/\/+$/, '');
    const url = root.replace(/^http/, 'ws') + '/socket.io/?EIO=4&transport=websocket';
    try {
        ws = new WebSocket(url);
    } catch (e) {
        saveState({ connected: false, error: '주소가 잘못되었습니다' });
        return;
    }
    ws.onopen = () => saveState({ connected: true, error: '' });
    ws.onmessage = (ev) => {
        if (typeof ev.data === 'string') onPacket(ev.data);
    };
    ws.onerror = () => saveState({ connected: false, error: '연결 실패' });
    ws.onclose = () => {
        saveState({ connected: false });
        retryTimer = setTimeout(connect, retryMs);
        retryMs = Math.min(retryMs * 2, 15000);
    };
}

chrome.storage.local.get({ origin: DEFAULT_ORIGIN, pickKey: 'daily_mix' }, (saved) => {
    origin = saved.origin || DEFAULT_ORIGIN;
    pickKey = saved.pickKey || 'daily_mix';
    connect();
});

function installMute() {
    if (window.__hiloAlwaysMute) return;
    window.__hiloAlwaysMute = true;
    function mute() {
        try {
            const howler = window.Howler;
            if (howler && !howler.__hiloLock && howler.mute && howler.volume) {
                const origMute = howler.mute.bind(howler);
                const origVolume = howler.volume.bind(howler);
                howler.mute = function () { return origMute(true); };
                howler.volume = function (value) {
                    return typeof value === 'undefined' ? 0 : origVolume(0);
                };
                howler.__hiloLock = true;
                origMute(true);
                origVolume(0);
            }
            if (typeof window.hilo === 'function') {
                const game = window.hilo();
                if (game && game.sound_mute) game.sound_mute();
            }
            document.querySelectorAll('audio,video').forEach((el) => {
                el.muted = true;
                el.volume = 0;
            });
        } catch (e) { /* 소리 객체가 아직 없음 */ }
    }
    mute();
    setInterval(mute, 500);
    document.addEventListener('visibilitychange', mute);
}

const RELOAD_URL = 'http://127.0.0.1:8791/rev';
let seenRev = null;
let reloading = false;

async function checkRev() {
    if (reloading) return;
    try {
        const res = await fetch(RELOAD_URL, { cache: 'no-store' });
        if (res.ok) {
            const rev = (await res.text()).trim();
            if (rev && seenRev === null) seenRev = rev;
            else if (rev && rev !== seenRev) {
                reloading = true;
                chrome.runtime.reload();
            }
        }
    } catch (e) { /* 새로고침 도우미가 꺼져 있으면 그냥 둔다 */ }
    pollTelegram();
    pushReport();
}

chrome.alarms.create('ext-rev', { periodInMinutes: 1 });
chrome.alarms.onAlarm.addListener((alarm) => {
    if (alarm.name === 'ext-rev') {
        ensureOffscreen();
        checkRev();
    }
});

function won(n) {
    const v = Math.floor(Number(n) || 0);
    return `${v.toLocaleString('ko-KR')}원`;
}

function nextAmountOf(saved, step) {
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

function betTexts(saved) {
    const open = saved.lastBet && saved.lastBet.settled === false ? saved.lastBet : null;
    const step = Math.floor(Number(saved.martinStep) || 0);
    const money = (n) => (n === null ? '확인' : won(n));
    if (open) {
        const nowBet = `${won(open.amount)} ${open.color === 'RED' ? '빨강' : open.color === 'BLACK' ? '검정' : open.color}`;
        const nextBet = saved.betMode !== 'martin'
            ? money(nextAmountOf(saved, 0))
            : `이기면 ${money(nextAmountOf(saved, 0))} 지면 ${money(nextAmountOf(saved, step + 1))}`;
        return { nowBet, nextBet };
    }
    return { nowBet: '없음', nextBet: money(nextAmountOf(saved, step)) };
}

function playedMs(saved, now) {
    const started = Math.floor(Number(saved.sessionStartedAt) || 0);
    if (!started) return 0;
    const held = Math.floor(Number(saved.sessionPausedAt) || 0);
    const end = held > started ? held : (now || Date.now());
    return Math.max(0, end - started);
}

function readBalance(saved) {
    const money = Math.floor(Number(saved.tableMoney));
    if (saved.tableMoney !== null && saved.tableMoney !== undefined && Number.isSafeInteger(money) && money >= 0) return money;
    return null;
}

// [2026-12-29 사용자] 보유금은 색·HL 공용 → 색 손익(보유 − 시작)에서 색 판 시작 뒤 HL 이 움직인 돈은 뺀다
function hlSinceStart(saved) {
    return Math.floor(Number(saved && saved.hlShare) || 0);   // 서버가 HL 기록으로 센 값 (hilo_live.pl_color)
}

function stampOpen(row, saved, now) {
    const started = readBalance({ tableMoney: saved.sessionStart });
    const money = readBalance(saved);
    const elapsed = playedMs(saved, now);
    row.wagered = Math.max(0, Math.floor(Number(saved.sessionWagered) || 0));
    row.elapsed = elapsed;
    if (started !== null) row.start = started;
    if (started !== null && money !== null) {
        row.end = money;
        row.profit = money - started - hlSinceStart(saved);
    }
    const profit = Math.floor(Number(row.profit) || 0);
    if (!Math.floor(Number(row.hit50) || 0) && profit >= 50000) row.hit50 = elapsed || 1;
    if (!Math.floor(Number(row.hit100) || 0) && profit >= 100000) row.hit100 = elapsed || 1;
}

function closeBooks(books, saved, now) {
    const list = Array.isArray(books) ? books : [];
    let last = -1;
    list.forEach((row, i) => { if (row && row.open) last = i; });
    list.forEach((row, i) => {
        if (!row || !row.open) return;
        if (i === last) stampOpen(row, saved, now);
        row.open = false;
    });
    return list;
}

function todayKey() {
    const now = new Date();
    return `${now.getFullYear()}-${String(now.getMonth() + 1).padStart(2, '0')}-${String(now.getDate()).padStart(2, '0')}`;
}

async function beginSession() {
    const saved = await chrome.storage.local.get({
        running: false,
        books: [],
        bookStart: 0,
        tableMoney: null,
        sessionProfit: 0,
        sessionWagered: 0,
        sessionStartedAt: 0,
        sessionPausedAt: 0,
        sessionStart: null,
        hlShare: 0,
    });
    const balance = readBalance(saved);
    const frozen = readBalance({ tableMoney: saved.sessionStart });
    if (saved.running) {
        if (frozen !== null) return false;
        if (balance === null) return false;
        if (Math.floor(Number(saved.sessionWagered) || 0) || Math.floor(Number(saved.sessionProfit) || 0)) return false;
        const books = Array.isArray(saved.books) ? saved.books.slice() : [];
        const open = [...books].reverse().find((row) => row && row.open);
        if (open) {
            open.start = balance;
            open.end = balance;
            open.profit = 0;
        }
        await chrome.storage.local.set({ sessionStart: balance, books });
        return true;
    }
    const books = closeBooks(saved.books, saved, Date.now());
    const start = frozen !== null ? frozen : balance;
    books.push({
        date: todayKey(),
        start,
        profit: 0,
        wagered: 0,
        end: start,
        elapsed: 0,
        hit50: 0,
        hit100: 0,
        open: true,
    });
    await chrome.storage.local.set({
        running: true,
        martinStep: 0,
        sessionProfit: 0,
        sessionWagered: 0,
        betLock: 0,
        bettingNow: false,
        paused: false,
        betState: '시작',
        lastBet: null,
        sessionStartedAt: Date.now(),
        sessionPausedAt: 0,
        sessionStart: start,
        stopAfterWin: false,
        books,
    });
    return true;
}

async function pauseSession() {
    const saved = await chrome.storage.local.get({ sessionStartedAt: 0, sessionPausedAt: 0 });
    const started = Math.floor(Number(saved.sessionStartedAt) || 0);
    const held = Math.floor(Number(saved.sessionPausedAt) || 0);
    await chrome.storage.local.set({
        running: false,
        paused: true,
        betState: '일시정지',
        bettingNow: false,
        sessionPausedAt: held || (started ? Date.now() : 0),
        stopAfterWin: false,
    });
}

async function resumeSession() {
    const saved = await chrome.storage.local.get({ sessionStartedAt: 0, sessionPausedAt: 0 });
    const started = Math.floor(Number(saved.sessionStartedAt) || 0);
    const held = Math.floor(Number(saved.sessionPausedAt) || 0);
    const now = Date.now();
    const elapsed = started && held > started ? held - started : 0;
    await chrome.storage.local.set({
        running: true,
        paused: false,
        betState: '이어하기',
        bettingNow: false,
        sessionStartedAt: started ? now - elapsed : 0,
        sessionPausedAt: 0,
    });
}

function closeWithBalance(books, saved, now) {
    const list = Array.isArray(books) ? books : [];
    let last = -1;
    list.forEach((row, i) => { if (row && row.open) last = i; });
    if (last < 0) return list.filter((row) => row && !row.open);
    const row = list[last];
    const started = readBalance({ tableMoney: saved.sessionStart });
    const money = readBalance(saved);
    if (started === null || money === null) {
        return list.filter((item) => item && !item.open);
    }
    stampOpen(row, saved, now);
    row.start = started;
    row.end = money;
    row.profit = money - started - hlSinceStart(saved);
    row.open = false;
    return list.filter((item, i) => item && (i === last || !item.open));
}

async function resetSession(saveBook) {
    const saved = await chrome.storage.local.get({
        books: [],
        sessionProfit: 0,
        sessionWagered: 0,
        sessionStartedAt: 0,
        sessionPausedAt: 0,
        sessionStart: null,
        tableMoney: null,
        hlShare: 0,
    });
    const books = saveBook === false
        ? (Array.isArray(saved.books) ? saved.books : []).filter((row) => row && !row.open)
        : closeWithBalance(saved.books, saved, Date.now());
    await chrome.storage.local.set({
        running: false,
        paused: false,
        martinStep: 0,
        sessionProfit: 0,
        sessionWagered: 0,
        betLock: 0,
        bettingNow: false,
        betState: '초기화',
        lastBet: null,
        sessionStartedAt: 0,
        sessionPausedAt: 0,
        sessionStart: null,
        stopAfterWin: false,
        books,
    });
}

let telegramBusy = false;

// [사용자 요청 2026-12-22] 텔레그램 글도 채굴 말투로 (서버 services/mining_words.py 와 같은 뜻)
const MINING_RULES = [
    [/(\d+)\s*연패/g, '$1연속 실패'], [/연패/g, '연속 실패'], [/(\d+)\s*연승/g, '$1연속 성공'], [/연승/g, '연속 성공'],
    [/목표 금액/g, '목표 채굴량'], [/금액/g, '투입량'], [/손해/g, '소모'], [/손익/g, '수익'],
    [/역배팅/g, '역채굴'], [/배팅|베팅/g, '채굴'], [/마틴/g, '부스트'], [/리시버/g, '역방향'], [/분석기/g, '채굴기'],
    [/다음 판/g, '다음 블록'], [/(\d+)\s*판/g, '$1블록'], [/빨강/g, '루비'], [/검정/g, '오닉스'],
    [/\bRED\b/g, 'RUBY'], [/\bBLACK\b/g, 'ONYX'], [/사망/g, '다운'], [/퐁당/g, '교차'],
];
function miningText(t) {
    let s = String(t || '');
    for (const [re, to] of MINING_RULES) s = s.replace(re, to);
    return s;
}

async function telegramSend(token, chat, text) {
    if (!token || !chat || !text) return;
    text = miningText(text);
    await fetch(`https://api.telegram.org/bot${token}/sendMessage`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ chat_id: chat, text }),
    });
}

async function pollTelegram() {
    if (telegramBusy) return;
    telegramBusy = true;
    try {
        const saved = await chrome.storage.local.get({
            telegramToken: '',
            telegramChat: '',
            telegramOffset: 0,
            running: false,
            paused: false,
            betState: '',
            sessionProfit: 0,
            betAmount: 10000,
            betMode: 'fixed',
            martinStep: 0,
            martinCustom: false,
            martinPlan: [],
            lastPick: null,
            lastBet: null,
        });
        const token = String(saved.telegramToken || '').trim();
        if (!token) return;
        const offset = Math.floor(Number(saved.telegramOffset) || 0);
        const res = await fetch(`https://api.telegram.org/bot${token}/getUpdates?timeout=0&offset=${offset}`);
        const data = await res.json();
        const updates = (data && data.result) || [];
        let nextOffset = offset;
        let chat = String(saved.telegramChat || '');
        for (const update of updates) {
            nextOffset = update.update_id + 1;
            const message = update.message || {};
            const from = message.chat && message.chat.id;
            const text = String(message.text || '').trim();
            if (!from || !text) continue;
            if (!chat) {
                chat = String(from);
                await chrome.storage.local.set({ telegramChat: chat });
                await telegramSend(token, chat, '이 대화로 알림을 보냅니다. 일시정지, 이어하기, 초기화, 상태 라고 보내면 됩니다.');
            }
            if (String(from) !== chat) continue;
            const word = text.replace(/^\//, '').split(/\s/)[0];
            if (word === '멈춤' || word === '일시정지' || word.toLowerCase() === 'stop') {
                await pauseSession();
                await telegramSend(token, chat, '잠시 멈췄습니다. 금액과 연패는 그대로입니다.');
            } else if (word === '초기화' || word.toLowerCase() === 'reset') {
                await resetSession();
                await telegramSend(token, chat, '초기화했습니다. 수익과 연패를 비웠습니다.');
            } else if (word === '이어하기') {
                await resumeSession();
                await telegramSend(token, chat, '이어서 합니다.');
            } else if (word === '시작' || word.toLowerCase() === 'start') {
                if (saved.running) {
                    await telegramSend(token, chat, '이미 돌아가는 중입니다. 수익은 그대로입니다.');
                } else if (saved.paused) {
                    await resumeSession();
                    await telegramSend(token, chat, '이어서 합니다.');
                } else {
                    await beginSession();
                    await telegramSend(token, chat, '시작했습니다.');
                }
            } else if (word === '상태' || word.toLowerCase() === 'status') {
                const amount = nextAmountOf(saved);
                const pick = saved.lastPick || {};
                const color = pick.color === 'RED' ? '빨강' : pick.color === 'BLACK' ? '검정' : '쉼';
                await telegramSend(token, chat, [
                    saved.running ? '돌아가는 중' : saved.paused ? '잠시 멈춤' : '멈춰 있음',
                    `지금 색 ${color}`,
                    `다음 배팅 ${amount === null ? '확인' : won(amount)}`,
                    `수익 ${won(saved.sessionProfit)}`,
                    saved.betState || '',
                ].filter(Boolean).join('\n'));
            }
        }
        if (nextOffset !== offset) await chrome.storage.local.set({ telegramOffset: nextOffset });
    } catch (e) { /* 텔레그램이 안 되면 배팅은 그대로 둔다 */ }
    finally { telegramBusy = false; }
}

/* [2026-12-25] 메뉴 창을 모니터 안쪽에 띄운다. 크롬 창 오른쪽에 자리가 있으면 그 옆, 없으면 크롬 창 안 오른쪽 위에 겹쳐서. */
async function menuPlace(win, width, height) {
    let area = null;
    try {
        const displays = await chrome.system.display.getInfo();
        const cx = (win.left || 0) + (win.width || 800) / 2;
        const cy = (win.top || 0) + (win.height || 600) / 2;
        const hit = displays.find((d) => {
            const a = d.workArea;
            return cx >= a.left && cx < a.left + a.width && cy >= a.top && cy < a.top + a.height;
        }) || displays.find((d) => d.isPrimary) || displays[0];
        if (hit) area = hit.workArea;
    } catch (e) { /* 모니터 정보를 못 읽으면 크롬 창 기준으로 한다 */ }
    const winLeft = win.left || 0;
    const winTop = win.top || 0;
    const winWidth = win.width || 800;
    const winHeight = win.height || 600;
    const gap = 8;
    let left = winLeft + winWidth + gap;
    let top = winTop;
    if (area) {
        if (left + width > area.left + area.width) left = winLeft + winWidth - width - gap;
        left = Math.min(Math.max(left, area.left), area.left + area.width - width);
        height = Math.min(height, area.height);
        top = Math.min(Math.max(top, area.top), area.top + area.height - height);
    } else {
        left = winLeft + winWidth - width - gap;
        top = winTop + 60;
        height = Math.min(height, winHeight - 60);
    }
    return { left: Math.round(left), top: Math.round(top), width, height: Math.max(480, Math.round(height)) };
}

async function openMenuWindow(tab, focus) {
    const win = await chrome.windows.get(tab.windowId);
    const width = 360;
    const height = Math.max(640, Math.min(win.height || 800, 900));
    const box = await menuPlace(win, width, height);
    const place = { ...box, state: 'normal', focused: !!focus };
    const saved = await chrome.storage.local.get({ menuWindowId: 0 });
    if (saved.menuWindowId) {
        try {
            const existing = await chrome.windows.get(saved.menuWindowId, { populate: true });
            const isMenu = (existing.tabs || []).some((item) => (item.url || '').includes('sidepanel.html'));
            if (isMenu) {
                await chrome.windows.update(existing.id, place);
                return;
            }
        } catch (e) { /* 없거나 다른 창이면 새로 만든다 */ }
    }
    const created = await chrome.windows.create({
        url: chrome.runtime.getURL('sidepanel.html'),
        type: 'popup',
        ...box,
        focused: !!focus,
    });
    if (created && created.id) {
        await chrome.storage.local.set({ menuWindowId: created.id });
        await chrome.windows.update(created.id, place);
    }
}

async function showMenu(tab, focus) {
    if (!tab || !tab.windowId) return;
    try { await openMenuWindow(tab, focus); } catch (e) { /* 창을 못 열면 다음 로드에 다시 시도한다 */ }
}

// [2026-12-25] 툴바 확장 아이콘을 누르면 메뉴 창을 연다(이미 있으면 화면 안으로 옮기고 앞으로 가져온다)
chrome.action.onClicked.addListener((tab) => {
    if (tab && tab.windowId) {
        showMenu(tab, true);
        return;
    }
    chrome.windows.getLastFocused().then((win) => showMenu({ windowId: win.id }, true)).catch(() => {});
});

async function betAct(kind, amount, color, gameID) {
    function colorFromCode(code) {
        const text = String(code || '').trim().toUpperCase();
        if (!text) return '';
        if (text === 'JOKER') return 'JOKER';
        const suit = text.charAt(0);
        if (suit === 'D' || suit === 'H') return 'RED';
        if (suit === 'S' || suit === 'C') return 'BLACK';
        return '';
    }
    const $ = window.jQuery;
    const game = typeof window.hilo === 'function' ? window.hilo() : null;
    const input = document.querySelector('#unit');
    const reset = document.querySelector('button.btn_reset');
    if (kind === 'moneyFresh') {
        const ctrl = new AbortController();
        const timer = setTimeout(() => ctrl.abort(), 6000);
        try {
            const res = await fetch(location.href, { cache: 'no-store', credentials: 'same-origin', signal: ctrl.signal });
            const html = await res.text();
            const match = html.match(/hilo\(\)\.ready\(\s*'[^']*'\s*,\s*'[^']*'\s*,\s*(\d+)/)
                || html.match(/hilo\(\)\.ready\(\s*"[^"]*"\s*,\s*"[^"]*"\s*,\s*(\d+)/);
            const balance = match ? Math.floor(Number(match[1])) : NaN;
            if (!Number.isSafeInteger(balance) || balance < 0) return { ok: false, reason: '금액 없음' };
            if (game) {
                game.balance = balance;
                if (typeof game.refresh_balance === 'function') game.refresh_balance();
            }
            return { ok: true, balance };
        } catch (e) {
            return { ok: false, reason: '금액 없음' };
        } finally {
            clearTimeout(timer);
        }
    }
    function digits(value) {
        return String(value == null ? '' : value).replace(/\D/g, '');
    }
    function remain() {
        if (!game || typeof game.betting_e !== 'number' || !(game.betting_e > 0)) return 0;
        return game.betting_e - Date.now();
    }
    function pageRound() {
        const node = document.querySelector('.roulette_game_id');
        const text = (node && node.textContent) || '';
        const match = text.match(/(\d{6,})/);
        return match ? Math.floor(Number(match[1])) : 0;
    }
    function alreadyOnTable() {
        const cash = game && game.betting_cash;
        if (!cash) return false;
        // [2026-12-29 동시 모드] 같은 종류(색끼리 / HI·LO끼리)만 '이미 걸림'으로 본다 — 색을 걸어 둔 상태에서 HL 도 걸 수 있게
        const keys = Object.keys(cash);
        if (!isHL) return Number(cash.red) > 0 || Number(cash.black) > 0;
        const mine = keys.filter((k) => (/^(hi|high|lo|low)$/i.test(k) || (/(hi|lo|high|low)$/i.test(k) && !/red|black|joker/i.test(k))));
        return mine.some((k) => Number(cash[k]) > 0);
    }
    function roundReady() {
        const want = Math.floor(Number(gameID) || 0);
        const seen = pageRound();
        if (!want) return false;
        if (seen && seen !== want) return false;
        return true;
    }
    const isHL = color === 'HI' || color === 'LO';
    const clickKey = isHL ? '__hlClickedRound' : '__hiloClickedRound';   // [2026-12-29] 동시 모드: 색 클릭과 HL 클릭을 따로 기억
    function clickedThisRound() {
        const want = Math.floor(Number(gameID) || 0);
        return want > 0 && Math.floor(Number(window[clickKey]) || 0) === want;
    }
    // [2026-12-31 23:45 사용자 "4연패가 나왔는데 배팅이 되지 않았어"] HL 은 '이번 판에 우리가 눌렀을 때만' 이미 걸린 것으로 본다.
    //   사이트 기록과 대조해 보니 HL 이 실제로 들어간 판 다음부터는 누르지도 않고 '걸렸다'고 보고하고 있었다(23:17~23:29 16건 전부 사이트에 없음).
    //   지난 판의 HI/LO 금액이 game.betting_cash 에 남아 있으면 alreadyOnTable() 이 계속 참이 되어, 금액 입력·클릭 없이 clicked:true 로 돌아간 것으로 보인다.
    //   색(RED/BLACK)은 전과 똑같이 본다.
    function onTable() {
        return isHL ? (alreadyOnTable() && clickedThisRound()) : alreadyOnTable();
    }
    function readRate() {
        if (color === 'HI' || color === 'LO') return '';   // [2026-12-29] 하이로우 배당은 서버(직전 카드별 표)가 알려줌
        const rateEl = document.querySelector(color === 'RED' ? '#rate_red' : '#rate_black');
        return rateEl ? String(rateEl.value || '').trim() : '';
    }
    function colorButton() {
        const word = color === 'HI' || color === 'LO' ? color : (color === 'RED' ? 'RED' : 'BLACK');   // [2026-12-29] HI/LO 버튼도 같은 .btn_tit_1 글자로 찾음
        return [...document.querySelectorAll('button')].find((button) => {
            const title = button.querySelector('.btn_tit_1');
            return title && title.textContent.trim() === word;
        }) || null;
    }
    function snap() {
        return {
            unit: game && typeof game.betting_unit === 'number' ? game.betting_unit : null,
            shown: input ? digits(input.value) : '',
            remain: remain(),
        };
    }
    if (!game || typeof game.betting_unit !== 'number' || !$ || !input || !reset) {
        return { ok: false, reason: '금액 확인 불가', ...snap() };
    }
    if (kind === 'money') {
        const balance = Math.floor(Number(game.balance));
        if (!Number.isSafeInteger(balance) || balance < 0) return { ok: false, reason: '금액 없음' };
        return { ok: true, balance };
    }
    if (kind === 'clear') {
        reset.click();
        const state = snap();
        return { ok: state.unit === 0, reason: state.unit === 0 ? '' : '정정 실패', ...state };
    }
    if (kind === 'result') {
        const wanted = String(amount);
        const item = [...document.querySelectorAll('[round]')].find((el) => el.getAttribute('round') === wanted);
        if (item) {
            if (item.classList.contains('red')) return { ok: true, color: 'RED' };
            if (item.classList.contains('black')) return { ok: true, color: 'BLACK' };
            if (item.classList.contains('joker')) return { ok: true, color: 'JOKER' };
        }
        const rows = [...document.querySelectorAll('#result dt')];
        for (const row of rows) {
            if ((row.textContent || '').trim() !== wanted) continue;
            const img = row.nextElementSibling && row.nextElementSibling.querySelector('img');
            const file = img ? (img.getAttribute('src') || '').split('/').pop().split('.')[0] : '';
            const fromRow = colorFromCode(file);
            if (fromRow) return { ok: true, color: fromRow };
        }
        try {
            const res = await fetch('result.json', { cache: 'no-store', credentials: 'same-origin' });
            const list = await res.json();
            const row = Array.isArray(list) ? list.find((one) => String(one && one.gameID) === wanted) : null;
            const fromFile = colorFromCode(row && row.result);
            if (fromFile) return { ok: true, color: fromFile };
        } catch (e) { /* 기록이 아직 없으면 다음 번에 다시 본다 */ }
        return { ok: false, reason: '결과 없음' };
    }
    const text = String(amount);
    if (!/^[1-9]\d*$/.test(text)) {
        reset.click();
        return { ok: false, reason: '금액 형식', ...snap() };
    }
    const wanted = Number(text);
    if (kind === 'arm') {
        if (!roundReady() || !(remain() > 1500)) return { ok: false, reason: '시간 아님', ...snap() };
        if (onTable()) return { ok: true, already: true, ...snap() };
        reset.click();
        if (game.betting_unit !== 0) return { ok: false, reason: '정정 실패', ...snap() };
        game.betting_unit = wanted;
        if (typeof game.refresh_betting_unit === 'function') game.refresh_betting_unit();
        else if ($) $(input).val(typeof wanted.format === 'function' ? wanted.format() : text);
        else input.value = text;
        const state = snap();
        if (state.unit !== wanted || state.shown !== text) {
            reset.click();
            return { ok: false, reason: '금액 불일치', ...state, wanted: text };
        }
        return { ok: true, ...state };
    }
    if (kind === 'commit') {
        if (onTable() && roundReady() && remain() > 800) {
            reset.click();
            return { ok: true, clicked: true, reason: '', rate: readRate(), ...snap() };
        }
        if (onTable()) {
            reset.click();
            return { ok: false, reason: '시간 아님', clicked: false, ...snap() };
        }
        if (clickedThisRound() && (game.betting_pending || alreadyOnTable())) {
            reset.click();
            return { ok: true, clicked: true, reason: '', rate: readRate(), ...snap() };
        }
        const before = snap();
        if (before.unit !== wanted || before.shown !== text) {
            reset.click();
            return { ok: false, reason: '금액 불일치', clicked: false, ...snap() };
        }
        if (!roundReady() || !(remain() > 800)) {
            reset.click();
            return { ok: false, reason: '시간 아님', clicked: false, ...snap() };
        }
        const button = colorButton();
        if (!button) {
            reset.click();
            return { ok: false, reason: '버튼 없음', clicked: false, ...snap() };
        }
        // [2026-12-29 동시 모드] 같은 판에 다른 종류(색↔HL)를 방금 눌러 페이지가 서버 응답을 기다리는 중이면 최대 2.5초 기다렸다가 누른다
        // (처리중 표시를 억지로 풀고 겹쳐 누르면 페이지가 두 번째 배팅을 흘릴 수 있음)
        {
            const want = Math.floor(Number(gameID) || 0);
            const otherKey = isHL ? '__hiloClickedRound' : '__hlClickedRound';
            if (game.betting_pending && want > 0 && Math.floor(Number(window[otherKey]) || 0) === want) {
                const now = Date.now();
                if (!window.__hiloWaitPend || window.__hiloWaitPend.gid !== want) window.__hiloWaitPend = { gid: want, at: now };
                if (now - window.__hiloWaitPend.at < 2500) {
                    reset.click();
                    return { ok: false, reason: '처리중', clicked: false, ...snap() };
                }
            }
        }
        if (game.betting_pending && remain() > 800 && !onTable() && !clickedThisRound()) {
            game.betting_pending = false;
        }
        if (button.classList.contains('result_lose') && remain() > 800 && !game.betting_pending) {
            button.classList.remove('result_lose');
        }
        if (button.classList.contains('result_lose') || game.betting_pending) {
            reset.click();
            return { ok: false, reason: button.classList.contains('result_lose') ? '잠김' : '처리중', clicked: false, ...snap() };
        }
        const rate = readRate();
        const pendingBefore = !!game.betting_pending;
        window[clickKey] = Math.floor(Number(gameID) || 0);
        try {
            button.click();
        } catch (e) { /* 눌렀는지 여부는 처리중 표시로만 본다 */ }
        finally {
            reset.click();
            if (game.betting_unit !== 0) reset.click();
        }
        const sent = !!game.betting_pending && !pendingBefore;
        const state = snap();
        if (!sent) {
            window[clickKey] = 0;
            return { ok: state.unit === 0, clicked: false, reason: '전송 안 됨', rate, ...state };
        }
        return {
            ok: state.unit === 0,
            clicked: true,
            reason: state.unit === 0 ? '' : '정정 실패',
            rate,
            ...state,
        };
    }
    return { ok: false, reason: '알 수 없음' };
}

function installMemoGuard() {
    if (window.__hiloMemoGuard) return;
    window.__hiloMemoGuard = true;
    const mark = '읽지 않은 쪽지';
    function hit(node) {
        if (!node || node.nodeType !== 1) return false;
        const text = node.textContent || '';
        if (!text.includes(mark)) return false;
        if (node.classList && node.classList.contains('confirm-dialog-overlay')) return true;
        return !!(node.getAttribute && (node.getAttribute('role') === 'dialog' || node.classList.contains('confirm-dialog-box')));
    }
    function note() {
        if (!document.querySelector('.confirm-dialog-overlay')) document.body.style.overflow = '';
        window.postMessage({ source: 'hilo-memo' }, '*');
    }
    function sweep() {
        document.querySelectorAll('.confirm-dialog-overlay, [role="dialog"], .confirm-dialog-box').forEach((el) => {
            if ((el.textContent || '').includes(mark)) {
                const box = el.classList && el.classList.contains('confirm-dialog-overlay')
                    ? el
                    : (el.closest && el.closest('.confirm-dialog-overlay')) || el;
                box.remove();
                note();
            }
        });
    }
    const append = Node.prototype.appendChild;
    Node.prototype.appendChild = function (node) {
        const out = append.call(this, node);
        if (hit(node)) {
            node.remove();
            note();
        }
        return out;
    };
    const insert = Node.prototype.insertBefore;
    Node.prototype.insertBefore = function (node, anchor) {
        const out = insert.call(this, node, anchor);
        if (hit(node)) {
            node.remove();
            note();
        }
        return out;
    };
    new MutationObserver(sweep).observe(document.documentElement, { childList: true, subtree: true });
    sweep();
}

chrome.storage.local.get({ betBuild: '' }, (saved) => {
    if (saved.betBuild !== '0.7.0') chrome.storage.local.set({ betBuild: '0.7.0' });
});

chrome.runtime.onMessage.addListener((msg, sender, sendResponse) => {
    if (!msg) return;
    if (msg.type === 'takeover') {   // [사용자 요청 2026-12-28] 여기서 이어받기
        ensureComputer().then(() => {
            emitRaw('desk_set', { takeover: { id: computerId, name: computerName }, deskActionId });
            sendResponse({ ok: true });
        });
        return true;
    }
    if (msg.type === 'computer-name') {
        computerName = String(msg.name || '').trim().slice(0, 30) || computerName;
        chrome.storage.local.set({ computerName }, () => { pushReport(); sendResponse({ ok: true }); });
        return true;
    }
    if (msg.type === 'bet-act') {
        if (!sender.tab || typeof sender.frameId !== 'number') {
            sendResponse({ ok: false, reason: '프레임 없음' });
            return;
        }
        const target = { tabId: sender.tab.id, frameIds: [sender.frameId] };
        const run = (kind, betAmount, betColor, betGameID) => chrome.scripting.executeScript({
            target,
            world: 'MAIN',
            func: betAct,
            args: [kind, betAmount, betColor, betGameID || 0],
        }).then((results) => (results && results[0] && results[0].result) || { ok: false, reason: '응답 없음' });
        if (msg.kind === 'commit') {
            const gid = Math.floor(Number(msg.gameID) || 0);
            chrome.storage.local.get({ running: false, lastBet: null, hiloLive: false }, (saved) => {
                // [2026-12-29 사용자] HL 은 자기 스위치(hiloLive)로 — 색(START)이 꺼져 있어도 HI/LO 는 누를 수 있어야 함
                const isHLBet = msg.color === 'HI' || msg.color === 'LO';
                if (isHLBet ? !saved.hiloLive : !saved.running) {
                    run('clear', 0, '').then(() => sendResponse({ ok: false, reason: '정지' }));
                    return;
                }
                if (gid && commitBusyRound === gid) {
                    sendResponse({ ok: false, clicked: false, reason: '처리중' });
                    return;
                }
                commitBusyRound = gid;
                run('commit', msg.amount, msg.color, msg.gameID).then((result) => {
                    commitBusyRound = 0;
                    sendResponse(result);
                }).catch(() => {
                    commitBusyRound = 0;
                    sendResponse({ ok: false, reason: '실행 실패' });
                });
            });
            return true;
        }
        run(msg.kind, msg.amount, msg.color, msg.gameID).then(sendResponse).catch(() => sendResponse({ ok: false, reason: '실행 실패' }));
        return true;
    }
    if (msg.type === 'session-begin') {
        beginSession().then((ok) => sendResponse({ ok: !!ok })).catch(() => sendResponse({ ok: false }));
        return true;
    }
    if (msg.type === 'session-reset') {
        resetSession(msg.saveBook !== false).then(() => sendResponse({ ok: true })).catch(() => sendResponse({ ok: false }));
        return true;
    }
    if (msg.type === 'open-menu') {
        showMenu(sender.tab);
        return;
    }
    if (msg.type === 'apply-sites') {
        applySiteScripts().then(() => injectOpenTabs()).catch(() => {});
        return;
    }
    if (msg.type === 'check-rev') {
        checkRev();
        return;
    }
    if (msg.type === 'bet-pulse') {
        betPulse();
        return;
    }
    if (msg.type === 'need-result') {
        const now = Date.now();
        if (now - needResultAt < 2000) return;
        needResultAt = now;
        if (ws && ws.readyState === 1) {
            try { ws.send('42' + JSON.stringify(['request_snapshot', { lite: true }])); } catch (e) { /* 다음 요청에서 다시 받는다 */ }
        }
        return;
    }
    if (msg.type === 'bet-log' && msg.row) {
        const row = msg.row;
        const id = String(row.id || '');
        const gameID = Math.floor(Number(row.gameID));
        const amount = Math.floor(Number(row.amount));
        const color = row.color === 'RED' || row.color === 'BLACK' ? row.color : '';
        if (row.hilo) {
            // [사용자 요청 2026-12-29] 하이로우 실전 기록은 색 채굴 기록과 섞지 않고 /api/hilo-bet 으로
            if (!id || !gameID || !amount) return;
            const hrow = { ...row, color: row.color, result: row.result || '', delta: row.delta === null || row.delta === undefined ? null : Math.floor(Number(row.delta)) };
            chrome.storage.local.get({ betLog: [] }, (saved) => {
                const list = Array.isArray(saved.betLog) ? saved.betLog : [];
                const at = list.findIndex((item) => item && item.id === id);
                if (at >= 0) { if (!(list[at].result && !hrow.result)) list[at] = hrow; } else list.push(hrow);
                chrome.storage.local.set({ betLog: list.slice(-400) });
            });
            try {
                fetch(`${origin.replace(/\/+$/, '')}/api/hilo-bet`, { method: 'POST', headers: { 'Content-Type': 'application/json' },
                    body: JSON.stringify({ gameID, pick: row.color, amount, result: hrow.result, delta: hrow.delta, at: hrow.at, sent: row.sent !== false, rate: Number(row.rate) || undefined }) }).catch(() => {});
            } catch (e) { /* 다음 기록에서 다시 */ }
            return;
        }
        if (row.kind === 'event') {
            const text = String(row.text || '').trim().slice(0, 120);
            if (!id || !text) return;
            emitRaw('bet_log', {
                id,
                kind: 'event',
                text,
                at: Math.floor(Number(row.at) || Date.now()),
                date: String(row.date || '').slice(0, 10),
                when: String(row.when || '').slice(0, 40),
                gameID: Math.max(0, gameID || 0),
            });
            return;
        }
        if (!id || !gameID || !amount || !color) return;
        const clean = {
            id,
            at: Math.floor(Number(row.at) || Date.now()),
            date: String(row.date || '').slice(0, 10),
            when: String(row.when || '').slice(0, 40),
            gameID,
            color,
            amount,
            result: row.result === 'RED' || row.result === 'BLACK' || row.result === 'JOKER' ? row.result : '',
            delta: row.delta === null || row.delta === undefined ? null : Math.floor(Number(row.delta)),
            profit: Math.floor(Number(row.profit) || 0),
            step: Math.floor(Number(row.step) || 0),
            sent: row.sent !== false,
        };
        chrome.storage.local.get({ betLog: [] }, (saved) => {
            const list = Array.isArray(saved.betLog) ? saved.betLog : [];
            const at = list.findIndex((item) => item && item.id === clean.id);
            if (at >= 0) {
                const old = list[at];
                if (!(old && old.result && !clean.result)) list[at] = clean;
            } else list.push(clean);
            chrome.storage.local.set({ betLog: list.slice(-400) });
        });
        emitRaw('bet_log', clean);
        return;
    }
    if (msg.type === 'bet-log-drop') {
        const id = String(msg.id || '');
        if (!id) return;
        chrome.storage.local.get({ betLog: [] }, (saved) => {
            const list = Array.isArray(saved.betLog) ? saved.betLog : [];
            chrome.storage.local.set({ betLog: list.filter((row) => row && row.id !== id) });
        });
        emitRaw('bet_log_drop', { id });
        return;
    }
    if (msg.type === 'telegram') {
        const kind = msg.kind;
        chrome.storage.local.get({
            telegramToken: '',
            telegramChat: '',
            telegramGoal: true,
            telegramMiss: true,
            telegramEmergency: true,
        }, (saved) => {
            const allow = kind === 'goal' ? saved.telegramGoal : kind === 'miss' ? saved.telegramMiss : saved.telegramEmergency;
            if (allow === false) return;
            // [사용자 요청] 새벽 0~7시(한국)엔 연속 실패(긴급) 알림만 보냄
            const kh = new Date(Date.now() + 9 * 3600 * 1000).getUTCHours();
            if (kh < 7 && kind !== 'emergency') return;
            telegramSend(String(saved.telegramToken || '').trim(), saved.telegramChat, msg.text).catch(() => {});
        });
        return;
    }
    if (msg.type === 'probe_hilo') {
        saveProbeMemo(msg.found);
        return;
    }
    if (msg.type === 'memo-guard' && sender.tab) {
        chrome.scripting.executeScript({
            target: { tabId: sender.tab.id },
            world: 'MAIN',
            func: installMemoGuard,
        }).catch(() => {});
        return;
    }
    if (msg.type !== 'mute' || !sender.tab) return;
    const target = { tabId: sender.tab.id };
    if (typeof sender.frameId === 'number') target.frameIds = [sender.frameId];
    chrome.scripting.executeScript({
        target,
        world: 'MAIN',
        func: installMute,
    }).catch(() => {});
});

let pulseBusy = false;
let needResultAt = 0;
let commitBusyRound = 0;

function betPulse() {
    if (pulseBusy) return;
    pulseBusy = true;
    loadSiteHosts().then((hosts) => queryTabs(siteUrlPatterns(hosts))).then((tabs) => {
        const jobs = (tabs || []).map((tab) => chrome.scripting.executeScript({
            target: { tabId: tab.id, allFrames: true },
            world: 'ISOLATED',
            func: () => {
                if (typeof globalThis.__hiloTick === 'function') globalThis.__hiloTick();
            },
        }).catch(() => {}));
        return Promise.all(jobs);
    }).catch(() => {}).finally(() => { pulseBusy = false; });
}

async function ensureOffscreen() {
    try {
        if (await chrome.offscreen.hasDocument()) return;
        await chrome.offscreen.createDocument({
            url: 'offscreen.html',
            reasons: ['AUDIO_PLAYBACK'],
            justification: '창을 내려도 배팅 시각을 놓치지 않게 짧게 깨운다',
        });
    } catch (e) { /* 이미 열려 있으면 그대로 둔다 */ }
}

function injectOpenTabs() {
    chrome.tabs.query({ url: GAME_HOST_MATCH }, (tabs) => {
        (tabs || []).forEach((tab) => {
            chrome.scripting.executeScript({
                target: { tabId: tab.id, allFrames: true },
                files: ['awake.js'],
            }).catch(() => {});
            chrome.scripting.executeScript({
                target: { tabId: tab.id, allFrames: true },
                files: ['game.js'],
            }).catch(() => {});
        });
    });
    loadSiteHosts().then((hosts) => {
        const urls = siteUrlPatterns(hosts).filter((item) => item !== GAME_HOST_MATCH);
        if (!urls.length) return;
        queryTabs(urls).then((tabs) => {
            (tabs || []).forEach((tab) => {
                chrome.scripting.executeScript({
                    target: { tabId: tab.id, allFrames: true },
                    files: ['awake.js'],
                }).catch(() => {});
                chrome.scripting.executeScript({
                    target: { tabId: tab.id, allFrames: true },
                    files: ['game.js'],
                }).catch(() => {});
                chrome.scripting.executeScript({
                    target: { tabId: tab.id },
                    files: ['site.js'],
                }).catch(() => {});
                showMenu(tab);
            });
        });
    }).catch(() => {});
}

chrome.storage.local.get({ siteHosts: null }, (saved) => {
    if (!Array.isArray(saved.siteHosts) || !saved.siteHosts.length) {
        chrome.storage.local.set({ siteHosts: DEFAULT_SITE_HOSTS.slice() });
    }
});
applySiteScripts().then(() => injectOpenTabs()).catch(() => injectOpenTabs());
ensureOffscreen();
// [2026-12-25] 깨우기를 서비스워커 시계로도 돌린다. 사무실처럼 소리 장치가 없으면 offscreen 시계가 1초/1분으로 느려져
// 게임 탭이 신호 시각을 놓친다(못 걸음 '시간 아님'). 서비스워커 시계는 탭 절전의 영향을 안 받는다.
setInterval(betPulse, 400);

chrome.tabs.onUpdated.addListener((tabId, info, tab) => {
    if (info.status !== 'complete' || !tab || !tab.url) return;
    loadSiteHosts().then((hosts) => {
        const url = String(tab.url || '');
        const game = /^https:\/\/[^/]*tgame365\.com\//i.test(url);
        const site = hosts.some((host) => urlOnHost(url, host));
        if (!game && !site) return;
        chrome.scripting.executeScript({
            target: { tabId, allFrames: true },
            files: ['awake.js'],
        }).catch(() => {});
        chrome.scripting.executeScript({
            target: { tabId, allFrames: true },
            files: ['game.js'],
        }).catch(() => {});
        if (site) {
            chrome.scripting.executeScript({
                target: { tabId },
                files: ['site.js'],
            }).catch(() => {});
        }
    }).catch(() => {});
});

chrome.storage.onChanged.addListener((changes, area) => {
    if (area !== 'local') return;
    if (changes.pickKey) {
        pickKey = changes.pickKey.newValue || 'daily_mix';
        saveState({ connected: ws && ws.readyState === 1 });
    }
    if (changes.origin && changes.origin.newValue && changes.origin.newValue !== origin) {
        origin = changes.origin.newValue;
        connect();
    }
    if (changes.sessionProfit || changes.sessionWagered || changes.hlShare) syncBook();   // HL 이 움직여도 색 장부(보유 기준)를 다시 맞춤
    const deskKeys = ['pickKey', 'betMode', 'betAmount', 'stopWin', 'stopLose', 'streakStopOn', 'streakStopN', 'winKeepOn', 'bookStart', 'sessionStart', 'running', 'paused', 'stopAfterWin', 'stopTimerOn', 'stopTimerMin', 'martinCustom', 'martinBookId', 'martinPlan', 'martinBooks', 'books', 'telegramToken', 'telegramChat', 'telegramGoal', 'telegramMiss', 'telegramEmergency'];
    // [사용자 요청 2026-12-28] 서버가 설정의 유일한 저장소: 여기서 바뀐 칸만 올린다(전체를 올리면 다른 컴퓨터 설정을 덮어씀).
    const changedDesk = deskKeys.filter((key) => changes[key]);
    if (!applyingDesk && !standbyMode && changedDesk.length) pushDesk(changedDesk);
    if (changes.tableMoney) rememberStart(changes.tableMoney.newValue);
    if (changes.betState || changes.sessionProfit || changes.hlProfit || changes.hlSince || changes.hlState || changes.bettingNow || changes.lastPick || changes.martinStep || changes.lastBet || changes.tableMoney || changes.sessionStartedAt || changes.sessionPausedAt || changes.martinCustom || changes.martinPlan || changes.memos) pushReport();
    if (changes.siteHosts) applySiteScripts().then(() => injectOpenTabs()).catch(() => {});
    if ((changes.running && changes.running.newValue === false) || (changes.paused && changes.paused.newValue === true)) {
        pullSiteMemos().catch(() => {});
    }
});

function rememberStart(value) {
    const money = readBalance({ tableMoney: value });
    if (money === null) return;
    chrome.storage.local.get({
        running: false,
        paused: false,
        sessionStart: null,
        sessionWagered: 0,
        sessionProfit: 0,
        bettingNow: false,
        books: [],
        hlProfit: 0,
    }, (saved) => {
        if (!(saved.running || saved.paused)) return;
        if (readBalance({ tableMoney: saved.sessionStart }) !== null) return;
        if (saved.bettingNow) return;
        if (Math.floor(Number(saved.sessionWagered) || 0) || Math.floor(Number(saved.sessionProfit) || 0)) return;
        const books = Array.isArray(saved.books) ? saved.books.slice() : [];
        const open = [...books].reverse().find((row) => row && row.open);
        if (open) {
            open.start = money;
            open.end = money;
            open.profit = 0;
        }
        chrome.storage.local.set({ sessionStart: money, books });
    });
}

let deskActionId = 0;
let applyingDesk = false;
let uploadedBooks = false;
let takeoverChecked = false;
let standbyMode = false;   // 다른 컴퓨터가 활성이면 true — 그동안은 이 컴퓨터 설정을 서버에 안 올린다

function emitRaw(event, payload) {
    if (!ws || ws.readyState !== 1) return;
    try { ws.send('42' + JSON.stringify([event, payload])); } catch (e) { /* 끊기면 다음 연결에서 다시 보낸다 */ }
}

function pushDesk(onlyKeys) {
    if (applyingDesk || standbyMode) return;
    const only = Array.isArray(onlyKeys) && onlyKeys.length ? new Set(onlyKeys) : null;
    chrome.storage.local.get({
        pickKey: 'daily_mix',
        betMode: 'fixed',
        betAmount: 10000,
        stopWin: 0,
        stopLose: 0,
        streakStopOn: false,
        streakStopN: 4,
        winKeepOn: false,
        bookStart: 0,
        sessionStart: null,
        sessionStartedAt: 0,
        running: false,
        paused: false,
        stopTimerOn: false,
        stopTimerMin: 60,
        martinCustom: false,
        martinBookId: '',
        martinPlan: [],
        martinBooks: [],
        books: [],
        telegramToken: '',
        telegramChat: '',
        telegramGoal: true,
        telegramMiss: true,
        telegramEmergency: true,
        deskActionId: 0,
        stopAfterWin: false,
    }, (saved) => emitRaw('desk_set', pickDesk(only, {
        pickKey: saved.pickKey || 'daily_mix',
        betMode: saved.betMode === 'martin' ? 'martin' : 'fixed',
        betAmount: Math.floor(Number(saved.betAmount) || 10000),
        stopWin: Math.floor(Number(saved.stopWin) || 0),
        stopLose: Math.floor(Number(saved.stopLose) || 0),
        streakStopOn: !!saved.streakStopOn,
        winKeepOn: !!saved.winKeepOn,
        streakStopN: Math.floor(Number(saved.streakStopN) || 4),
        bookStart: Math.floor(Number(saved.bookStart) || 0),
        sessionStart: saved.sessionStart === null || saved.sessionStart === undefined ? null : Math.max(0, Math.floor(Number(saved.sessionStart) || 0)),
        sessionStartedAt: Math.floor(Number(saved.sessionStartedAt) || 0),
        running: !!saved.running,
        paused: !!saved.paused,
        stopTimerOn: !!saved.stopTimerOn,
        stopTimerMin: Math.max(1, Math.floor(Number(saved.stopTimerMin) || 60)),
        martinCustom: !!saved.martinCustom,
        martinBookId: String(saved.martinBookId || '').slice(0, 40),
        martinPlan: cleanPlan(saved.martinPlan),
        martinBooks: cleanBooks(saved.martinBooks),
        sessions: cleanSessions(saved.books),
        telegramToken: String(saved.telegramToken || '').trim().slice(0, 120),
        telegramChat: String(saved.telegramChat || '').trim().slice(0, 32),
        telegramGoal: saved.telegramGoal !== false,
        telegramMiss: saved.telegramMiss !== false,
        telegramEmergency: saved.telegramEmergency !== false,
        deskActionId: Math.max(deskActionId, Math.floor(Number(saved.deskActionId) || 0)),
        stopAfterWin: !!saved.stopAfterWin,
    })));
}

// 바뀐 칸만 남긴다. 'books' 는 서버 이름이 'sessions'. 시작/멈춤은 deskActionId 와 같이 가야 서버가 순서를 안다.
function pickDesk(only, full) {
    if (!only) return full;
    const out = {};
    only.forEach((key) => {
        const name = key === 'books' ? 'sessions' : key;
        if (full[name] !== undefined) out[name] = full[name];
    });
    if (only.has('running') || only.has('paused') || only.has('stopAfterWin') || only.has('sessionStart')) {
        out.deskActionId = full.deskActionId;
        if (only.has('running') || only.has('paused')) { out.running = full.running; out.paused = full.paused; }
    }
    return out;
}

function cleanSessions(list) {
    if (!Array.isArray(list)) return [];
    return list.slice(-120).map((row) => {
        const startRaw = row && row.start;
        const start = startRaw === null || startRaw === undefined || startRaw === ''
            ? null
            : Math.max(0, Math.floor(Number(startRaw) || 0));
        const profit = Math.floor(Number(row && row.profit) || 0);
        const endRaw = Math.floor(Number(row && row.end));
        return {
            date: String((row && row.date) || '').slice(0, 10),
            start,
            profit,
            wagered: Math.max(0, Math.floor(Number(row && row.wagered) || 0)),
            end: Number.isFinite(endRaw) ? endRaw : (start === null ? profit : start + profit),
            elapsed: Math.max(0, Math.floor(Number(row && row.elapsed) || 0)),
            hit50: Math.max(0, Math.floor(Number(row && row.hit50) || 0)),
            hit100: Math.max(0, Math.floor(Number(row && row.hit100) || 0)),
            open: !!(row && row.open),
        };
    }).filter((row) => /^\d{4}-\d{2}-\d{2}$/.test(row.date));
}

function cleanPlan(list) {
    const raw = Array.isArray(list) ? list : [];
    const plan = [];
    for (let i = 0; i < 10; i += 1) {
        const n = Math.floor(Number(raw[i]));
        plan.push(Number.isFinite(n) && n >= 5000 && n <= 50000000 ? n : 0);
    }
    return plan;
}

function cleanBooks(list) {
    if (!Array.isArray(list)) return [];
    const out = [];
    list.slice(0, 30).forEach((item) => {
        if (!item) return;
        const id = String(item.id || '').slice(0, 40);
        const name = String(item.name || '').trim().slice(0, 20);
        if (!id || !name) return;
        out.push({ id, name, plan: cleanPlan(item.plan) });
    });
    return out;
}

function pushReport() {
    chrome.storage.local.get({
        betState: '',
        sessionProfit: 0,
        sessionWagered: 0,
        martinStep: 0,
        bettingNow: false,
        lastPick: null,
        lastBet: null,
        betMode: 'fixed',
        betAmount: 10000,
        martinCustom: false,
        martinPlan: [],
        tableMoney: null,
        sessionStartedAt: 0,
        sessionPausedAt: 0,
        memos: [],
        probeMemo: null,
        running: false,
        hlProfit: 0,
        hlSince: 0,
    }, (saved) => {
        const pick = saved.lastPick || {};
        const texts = betTexts(saved);
        const money = Math.floor(Number(saved.tableMoney));
        emitRaw('desk_report', {
            computer: computerId,
            computerName,
            running: !!saved.running && !standbyMode,
            betState: saved.betState || '',
            sessionProfit: Math.floor(Number(saved.sessionProfit) || 0),
            hlProfit: Math.floor(Number(saved.hlProfit) || 0),   // [2026-12-29] HL 만의 수익 (실전 카드 'HL 세션')
            hlSince: Math.floor(Number(saved.hlSince) || 0),     // 어느 연결부터 센 수익인지 — 서버가 색 손익 기준점을 맞추는 데 씀
            sessionWagered: Math.floor(Number(saved.sessionWagered) || 0),
            martinStep: Math.floor(Number(saved.martinStep) || 0),
            bettingNow: !!saved.bettingNow,
            color: pick.color || '',
            gameID: pick.gameID || 0,
            label: pick.label || '',
            nowBet: texts.nowBet,
            nextBet: texts.nextBet,
            sessionStartedAt: Math.floor(Number(saved.sessionStartedAt) || 0),
            sessionPausedAt: Math.floor(Number(saved.sessionPausedAt) || 0),
            tableMoney: Number.isSafeInteger(money) && money >= 0 && saved.tableMoney !== null ? money : null,
            memos: probeMemos(saved),
        });
    });
}

function cleanMemos(list) {
    if (!Array.isArray(list)) return [];
    return list.slice(0, 5).map((item) => {
        const row = {
            title: String((item && item.title) || '쪽지').slice(0, 40),
            body: String((item && item.body) || '').slice(0, 400),
            at: String((item && item.at) || '').slice(0, 40),
        };
        if (item && item.kind) row.kind = String(item.kind).slice(0, 20);
        return row;
    });
}

function probeMemos(saved) {
    const memos = cleanMemos(saved && saved.memos);
    const probe = saved && saved.probeMemo;
    if (!probe || !probe.body) return memos;
    return cleanMemos([probe]).concat(memos).slice(0, 5);
}

function probeText(found) {
    const data = found && typeof found === 'object' ? found : {};
    const buttons = Array.isArray(data.buttons) ? data.buttons.join(',') : '';
    const rates = Array.isArray(data.rates)
        ? data.rates.map((row) => `${row && row.id || ''}=${row && row.value || ''}`).join(',')
        : '';
    const cards = Array.isArray(data.cards)
        ? data.cards.map((row) => `${row && row.cls || ''}/${row && row.text || ''}/${row && row.src || ''}`).join(' | ')
        : '';
    const game = Array.isArray(data.game)
        ? data.game.map((row) => (row && row.value !== undefined ? `${row.key}=${row.value}` : (row && row.key) || '')).join(',')
        : '';
    return `버튼 ${buttons || '없음'} · 배당 ${rates || '없음'} · 카드 ${cards || '없음'} · 게임 ${data.gameSeen ? (game || '칸없음') : '안보임'}`.slice(0, 400);
}

function saveProbeMemo(found) {
    const body = probeText(found);
    if (!body) return;
    chrome.storage.local.get({ probeSig: '' }, (saved) => {
        if (saved.probeSig === body) return;
        const at = new Date();
        const stamp = `${at.getMonth() + 1}월 ${at.getDate()}일 ${String(at.getHours()).padStart(2, '0')}:${String(at.getMinutes()).padStart(2, '0')}`;
        chrome.storage.local.set({
            probeSig: body,
            probeMemo: { title: 'probe', body, at: stamp, kind: 'probe' },
        }, () => pushReport());
    });
}

// [사용자 요청 2026-12-28] 이 컴퓨터의 이름표. 한 번 만들면 유지된다(서버가 '활성 컴퓨터'를 가리는 데 씀).
let computerId = '';
let computerName = '';
function ensureComputer() {
    return chrome.storage.local.get({ computerId: '', computerName: '' }).then((saved) => {
        computerId = String(saved.computerId || '');
        computerName = String(saved.computerName || '');
        if (!computerId) {
            computerId = 'pc-' + Math.random().toString(36).slice(2, 10);
            computerName = computerName || ('컴퓨터 ' + computerId.slice(3, 7));
            return chrome.storage.local.set({ computerId, computerName }).then(() => computerId);
        }
        if (!computerName) {
            computerName = '컴퓨터 ' + computerId.slice(3, 7);
            return chrome.storage.local.set({ computerName }).then(() => computerId);
        }
        return computerId;
    });
}
ensureComputer();

// 서버가 가진 진행 상태(돌아가는 중·부스트 단계·이번 판 시작/수익)를 이 컴퓨터가 이어받는다.
function adoptProgress(data, why) {
    const n = (v, d) => (Number.isFinite(Number(v)) ? Math.floor(Number(v)) : d);
    const startRaw = data.sessionStart;
    return chrome.storage.local.set({
        running: !!data.running,
        paused: !!data.paused,
        martinStep: Math.max(0, n(data.martinStep, 0)),
        sessionProfit: n(data.sessionProfit, 0),
        sessionWagered: n(data.sessionWagered, 0),
        sessionStartedAt: Math.max(0, n(data.sessionStartedAt, 0)),
        sessionPausedAt: Math.max(0, n(data.sessionPausedAt, 0)),
        sessionStart: startRaw === null || startRaw === undefined ? null : Math.max(0, n(startRaw, 0)),
        stopAfterWin: !!data.stopAfterWin,
        bettingNow: false,
        betLock: 0,
        lastBet: null,
        betState: why || '이어받음',
    });
}

function applyDeskSettings(data) {
    applyingDesk = true;
    const patch = {};
    if (data.pickKey) patch.pickKey = String(data.pickKey);
    if (data.betMode === 'fixed' || data.betMode === 'martin') patch.betMode = data.betMode;
    ['betAmount', 'stopWin', 'stopLose', 'bookStart', 'streakStopN', 'stopTimerMin'].forEach((key) => {
        if (data[key] !== undefined && data[key] !== null && Number.isFinite(Number(data[key]))) patch[key] = Math.floor(Number(data[key]));
    });
    if (data.streakStopOn !== undefined) patch.streakStopOn = !!data.streakStopOn; if (data.winKeepOn !== undefined) patch.winKeepOn = !!data.winKeepOn;
    if (data.stopTimerOn !== undefined) patch.stopTimerOn = !!data.stopTimerOn;
    if (data.martinCustom !== undefined) patch.martinCustom = !!data.martinCustom;
    if (data.martinBookId !== undefined) patch.martinBookId = String(data.martinBookId || '').slice(0, 40);
    if (Array.isArray(data.martinPlan)) patch.martinPlan = cleanPlan(data.martinPlan);
    if (data.martinBooksSet && Array.isArray(data.martinBooks)) patch.martinBooks = cleanBooks(data.martinBooks);
    if (data.sessionsSet && Array.isArray(data.sessions)) patch.books = cleanSessions(data.sessions);
    if (data.telegramSet) {
        patch.telegramToken = String(data.telegramToken || '').trim().slice(0, 120);
        patch.telegramChat = String(data.telegramChat || '').trim().slice(0, 32);
        patch.telegramGoal = data.telegramGoal !== false;
        patch.telegramMiss = data.telegramMiss !== false;
        patch.telegramEmergency = data.telegramEmergency !== false;
    }
    patch.running = false;   // 대기 중엔 걸지 않는다
    patch.bettingNow = false;
    chrome.storage.local.set(patch, () => { applyingDesk = false; });
}

function applyDesk(data) {
    if (!data) return;
    // [사용자 요청 2026-12-28] 활성 컴퓨터가 따로 있으면 이 컴퓨터는 '대기': 신호는 보되 걸지 않고, 시작/멈춤 명령도 안 받는다.
    const active = String(data.activeComputer || '');
    const standby = !!(active && computerId && active !== computerId);
    standbyMode = standby;
    chrome.storage.local.set({ standby, activeName: String(data.activeName || ''), activeComputer: active });
    if (standby && data.action !== 'takeover') {
        applyDeskSettings(data);   // 설정(금액표·텔레그램·멈춤 조건)은 받아 두고, 명령은 무시
        return;
    }
    const actionId = Math.floor(Number(data.actionId) || 0);
    chrome.storage.local.get({ deskActionId: 0 }, (saved) => {
        const seen = Math.max(deskActionId, Math.floor(Number(saved.deskActionId) || 0));
        const fresh = !!(data.action && actionId > seen);
        if (fresh) deskActionId = actionId;
        applyingDesk = true;
        const patch = {};
        if (data.pickKey) patch.pickKey = String(data.pickKey);
        if (data.betMode === 'fixed' || data.betMode === 'martin') patch.betMode = data.betMode;
        ['betAmount', 'stopWin', 'stopLose', 'bookStart', 'streakStopN'].forEach((key) => {
            if (data[key] !== undefined && data[key] !== null && Number.isFinite(Number(data[key]))) {
                patch[key] = Math.floor(Number(data[key]));
            }
        });
        if (data.streakStopOn !== undefined) patch.streakStopOn = !!data.streakStopOn; if (data.winKeepOn !== undefined) patch.winKeepOn = !!data.winKeepOn;
        if (data.stopTimerOn !== undefined) patch.stopTimerOn = !!data.stopTimerOn;
        if (data.stopTimerMin !== undefined && Number.isFinite(Number(data.stopTimerMin))) {
            const mins = Math.floor(Number(data.stopTimerMin));
            if (mins >= 1) patch.stopTimerMin = mins;
        }
        if (data.martinCustom !== undefined) patch.martinCustom = !!data.martinCustom;
        if (data.martinBookId !== undefined) patch.martinBookId = String(data.martinBookId || '').slice(0, 40);
        if (Array.isArray(data.martinPlan)) patch.martinPlan = cleanPlan(data.martinPlan);
        if (data.martinBooksSet && Array.isArray(data.martinBooks)) patch.martinBooks = cleanBooks(data.martinBooks);
        if (data.sessionsSet && Array.isArray(data.sessions)) patch.books = cleanSessions(data.sessions);
        if (data.telegramSet) {
            patch.telegramToken = String(data.telegramToken || '').trim().slice(0, 120);
            patch.telegramChat = String(data.telegramChat || '').trim().slice(0, 32);
            patch.telegramGoal = data.telegramGoal !== false;
            patch.telegramMiss = data.telegramMiss !== false;
            patch.telegramEmergency = data.telegramEmergency !== false;
        }
        if (fresh) patch.deskActionId = actionId;
        if (fresh && data.action === 'begin' && data.sessionStart !== undefined) {
            const start = Math.floor(Number(data.sessionStart));
            patch.sessionStart = data.sessionStart === null || !Number.isSafeInteger(start) || start < 0 ? null : start;
        }
        chrome.storage.local.set(patch, async () => {
            try {
                if (fresh && data.action === 'begin') await beginSession();
                else if (fresh && data.action === 'resume') await resumeSession();
                else if (fresh && data.action === 'pause') await pauseSession();
                else if (fresh && data.action === 'reset') await resetSession(data.saveBook !== false);
                else if (fresh && data.action === 'winStop') {
                    await chrome.storage.local.set({
                        stopAfterWin: !!data.stopAfterWin,
                        betState: data.stopAfterWin ? '맞으면 멈춤 진행 중' : '진행',
                    });
                } else if (fresh && data.action === 'martinReset') {
                    await chrome.storage.local.set({ martinStep: 0, betState: '마틴을 처음으로' });
                } else if (fresh && data.action === 'takeover') {
                    if (active === computerId) await adoptProgress(data, '이어받음');
                    else await chrome.storage.local.set({ running: false, paused: !!data.paused, bettingNow: false, betState: `${data.activeName || '다른 컴퓨터'}에서 이어받음` });
                } else if (!fresh && active === computerId && !takeoverChecked) {
                    // 같은 컴퓨터에서 크롬을 다시 켠 경우: 서버가 더 새 판을 알고 있으면 그걸 따른다
                    takeoverChecked = true;
                    const loc = await chrome.storage.local.get({ sessionStartedAt: 0, running: false, paused: false });
                    const srv = Math.floor(Number(data.sessionStartedAt) || 0);
                    if (srv && srv > Math.floor(Number(loc.sessionStartedAt) || 0) && !loc.running) await adoptProgress(data, '서버 상태 이어받음');
                }
            } finally {
                applyingDesk = false;
                // 서버에 아직 없는 묶음만(최초 1회) 로컬 값으로 채운다. 서버에 이미 있으면 절대 안 올림.
                if (!uploadedBooks) {
                    uploadedBooks = true;
                    const fill = [];
                    if (!data.martinBooksSet) fill.push('martinBooks');
                    if (!data.sessionsSet) fill.push('books');
                    if (!data.telegramSet) fill.push('telegramToken', 'telegramChat', 'telegramGoal', 'telegramMiss', 'telegramEmergency');
                    if (fill.length) chrome.storage.local.get({ telegramToken: '' }, (loc) => {
                        const keys = fill.filter((k) => !k.startsWith('telegram') || String(loc.telegramToken || '').trim());
                        if (keys.length) pushDesk(keys);
                    });
                }
            }
        });
    });
}

let bookBusy = false;

function syncBook() {
    if (bookBusy) return;
    bookBusy = true;
    chrome.storage.local.get({
        books: [],
        sessionProfit: 0,
        sessionWagered: 0,
        sessionStartedAt: 0,
        sessionPausedAt: 0,
        sessionStart: null,
        tableMoney: null,
        hlShare: 0,
    }, (saved) => {
        const books = Array.isArray(saved.books) ? saved.books : [];
        const open = [...books].reverse().find((row) => row && row.open);
        if (!open) {
            bookBusy = false;
            return;
        }
        const before = [open.profit, open.wagered, open.end, open.elapsed, open.hit50, open.hit100].join(',');
        stampOpen(open, saved, Date.now());
        const after = [open.profit, open.wagered, open.end, open.elapsed, open.hit50, open.hit100].join(',');
        if (before === after) {
            bookBusy = false;
            return;
        }
        chrome.storage.local.set({ books }, () => { bookBusy = false; });
    });
}
