/* 모바일 페이지와 같은 소켓을 듣고, 사용자가 고른 칸의 색만 저장한다. 클릭은 하지 않는다. */
const DEFAULT_ORIGIN = 'https://web-production-e9925121.up.railway.app';

let origin = DEFAULT_ORIGIN;
let pickKey = 'daily_mix';
let ws = null;
let retryMs = 1000;
let retryTimer = null;
let lastPanels = null;
let lastGameID = null;

function saveState(extra) {
    const current = (lastPanels && lastPanels.current) || {};
    const labels = (lastPanels && lastPanels.labels) || {};
    const color = current[pickKey];
    chrome.storage.local.set({
        origin,
        pickKey,
        labels,
        lastPick: {
            key: pickKey,
            label: labels[pickKey] || '',
            color: color === 'RED' || color === 'BLACK' ? color : null,
            gameID: lastGameID,
            at: Date.now(),
        },
        ...extra,
    });
}

function onPacket(text) {
    if (text.startsWith('0')) {
        ws.send('40');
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
    if (!Array.isArray(msg) || msg[0] !== 'prediction' || !msg[1]) return;
    const data = msg[1];
    lastPanels = data.ox_panels || null;
    lastGameID = (data.next && data.next.gameID) || null;
    retryMs = 1000;
    saveState({ connected: true, error: '' });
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
        if (!res.ok) return;
        const rev = (await res.text()).trim();
        if (!rev) return;
        if (seenRev === null) {
            seenRev = rev;
            return;
        }
        if (rev !== seenRev) {
            reloading = true;
            chrome.runtime.reload();
        }
    } catch (e) { /* 새로고침 도우미가 꺼져 있으면 그냥 둔다 */ }
}

chrome.alarms.create('ext-rev', { periodInMinutes: 1 });
chrome.alarms.onAlarm.addListener((alarm) => {
    if (alarm.name === 'ext-rev') checkRev();
});

async function openMenuWindow(tab) {
    const win = await chrome.windows.get(tab.windowId);
    const width = 360;
    const height = Math.max(640, Math.min(win.height || 800, 900));
    const left = (win.left || 0) + (win.width || 800);
    const top = win.top || 40;
    const place = { left, top, width, height, state: 'normal', focused: false };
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
        width,
        height,
        left,
        top,
        focused: false,
    });
    if (created && created.id) {
        await chrome.storage.local.set({ menuWindowId: created.id });
        await chrome.windows.update(created.id, place);
    }
}

async function showMenu(tab) {
    if (!tab || !tab.windowId) return;
    try { await openMenuWindow(tab); } catch (e) { /* 창을 못 열면 다음 로드에 다시 시도한다 */ }
}

chrome.runtime.onMessage.addListener((msg, sender) => {
    if (!msg) return;
    if (msg.type === 'open-menu') {
        showMenu(sender.tab);
        return;
    }
    if (msg.type === 'check-rev') {
        checkRev();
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

chrome.tabs.query({ url: 'https://bt-7979.com/*' }, (tabs) => {
    (tabs || []).forEach((tab) => showMenu(tab));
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
});
