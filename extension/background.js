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
