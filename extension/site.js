/* 사이트 위에 얹지 않는다. 쪽지 알림은 누르지 않고 치우고, 글만 메뉴로 가져온다. */
(() => {
if (globalThis.__hiloSiteFile) return;
globalThis.__hiloSiteFile = true;
function clearOverlay() {
    ['hilo-panel', 'hilo-site-style', 'hilo-site-badge'].forEach((id) => {
        const el = document.getElementById(id);
        if (el) el.remove();
    });
}

function plain(value) {
    const box = document.createElement('div');
    box.innerHTML = String(value || '');
    return (box.textContent || '').replace(/\s+/g, ' ').trim().slice(0, 400);
}

function day(date) {
    const m = String(date.getMonth() + 1).padStart(2, '0');
    const d = String(date.getDate()).padStart(2, '0');
    return `${date.getFullYear()}-${m}-${d}`;
}

let pulling = false;
let lastPull = 0;

async function fetchSiteJson(path, options) {
    const prefixes = ['/_', ''];
    let lastError = null;
    for (const prefix of prefixes) {
        try {
            const res = await fetch(`${prefix}${path}`, options);
            const text = await res.text();
            const trimmed = String(text || '').trim();
            if (!res.ok || !trimmed || trimmed.startsWith('<')) continue;
            return JSON.parse(trimmed);
        } catch (e) {
            lastError = e;
        }
    }
    throw lastError || new Error('쪽지 응답이 없습니다.');
}

async function pullMemos(quiet = false) {
    const now = Date.now();
    if (pulling || now - lastPull < 3000) return;
    pulling = true;
    lastPull = now;
    try {
        const end = new Date();
        const start = new Date(end.getTime() - 30 * 24 * 60 * 60 * 1000);
        const params = new URLSearchParams({
            page: '1',
            rowCount: '20',
            start_at: `${day(start)} 00:00:00`,
            end_at: `${day(end)} 23:59:59`,
        });
        const json = await fetchSiteJson(`/app/mypage/memo?${params}`, {
            credentials: 'include',
            headers: { Accept: 'application/json', 'X-Requested-With': 'XMLHttpRequest' },
        });
        if (!json || json.success === false) return;
        const items = (json && json.data && (json.data.items || json.data.list)) || json.items || [];
        const unread = items.filter((item) => item && !item.read_dt && !item.read_date);
        const picked = unread.length ? unread : items.slice(0, 1);
        const memos = picked.map((item) => ({
            idx: item.idx,
            title: plain(item.title) || '쪽지',
            body: plain(item.contents || item.content || ''),
            at: plain(item.send_dt || ''),
        })).filter((item) => item.body || item.title);
        if (memos.length) chrome.storage.local.set({ memos });
        for (const item of unread) {
            if (!item.idx) continue;
            const body = new FormData();
            body.append('idx', String(item.idx));
            await fetchSiteJson('/app/mypage/memo/view', {
                method: 'POST',
                credentials: 'include',
                headers: { Accept: 'application/json', 'X-Requested-With': 'XMLHttpRequest' },
                body,
            }).catch(() => {});
        }
    } catch (e) {
        if (!quiet) { /* 로그인 전이거나 주소가 아직 안 맞으면 다음 확인에서 다시 가져온다 */ }
    } finally {
        pulling = false;
    }
}

function idlePull() {
    chrome.storage.local.get({ bettingNow: false, running: false }, (st) => {
        if (st.running && st.bettingNow) return;
        pullMemos(true);
    });
}

if (!globalThis.__hiloSiteLoop) {
    globalThis.__hiloSiteLoop = true;
    globalThis.__hiloPullMemos = pullMemos;
    clearOverlay();
    chrome.runtime.sendMessage({ type: 'open-menu' }).catch(() => {});
    chrome.runtime.sendMessage({ type: 'memo-guard' }).catch(() => {});
    window.addEventListener('message', (event) => {
        if (event.source !== window || !event.data || event.data.source !== 'hilo-memo') return;
        pullMemos();
    });
    // 쪽지 알림이 안 떠도, 배팅이 멈춘 동안 쪽지함을 직접 확인해서 가져온다
    let lastIdlePull = 0;
    idlePull();
    setInterval(() => {
        if (Date.now() - lastIdlePull < 60000) return;
        chrome.storage.local.get({ bettingNow: false, running: false }, (st) => {
            if (st.running && st.bettingNow) return;
            lastIdlePull = Date.now();
            pullMemos(true);
        });
    }, 5000);
    chrome.storage.onChanged.addListener((changes, area) => {
        if (area !== 'local') return;
        if (changes.running && changes.running.newValue === false) pullMemos(true);
        if (changes.paused && changes.paused.newValue === true) pullMemos(true);
        if (changes.bettingNow && changes.bettingNow.newValue === false) idlePull();
    });
    setInterval(() => {
        clearOverlay();
        chrome.runtime.sendMessage({ type: 'check-rev' }).catch(() => {});
        chrome.runtime.sendMessage({ type: 'memo-guard' }).catch(() => {});
    }, 2000);
}
})();
