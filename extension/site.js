/* 사이트 위에 얹지 않는다. 쪽지 알림은 누르지 않고 치우고, 글만 메뉴로 가져온다. */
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
        const res = await fetch(`/app/mypage/memo?${params}`, {
            credentials: 'include',
            headers: { Accept: 'application/json', 'X-Requested-With': 'XMLHttpRequest' },
        });
        const json = await res.json();
        const items = (json && json.data && (json.data.items || json.data.list)) || [];
        const unread = items.filter((item) => item && !item.read_dt && !item.read_date);
        const picked = unread.length ? unread : items.slice(0, 1);
        const memos = picked.map((item) => ({
            idx: item.idx,
            title: plain(item.title) || '쪽지',
            body: plain(item.contents || item.content || ''),
            at: plain(item.send_dt || ''),
        })).filter((item) => item.body || item.title);
        if (memos.length) chrome.storage.local.set({ memos });
        else if (!quiet) chrome.storage.local.get({ memos: [] }, (saved) => {
            if (!saved.memos.length) {
                chrome.storage.local.set({ memos: [{ title: '쪽지', body: '새 쪽지가 왔습니다.', at: '' }] });
            }
        });
        for (const item of unread) {
            if (!item.idx) continue;
            const body = new FormData();
            body.append('idx', String(item.idx));
            await fetch('/app/mypage/memo/view', {
                method: 'POST',
                credentials: 'include',
                headers: { Accept: 'application/json', 'X-Requested-With': 'XMLHttpRequest' },
                body,
            }).catch(() => {});
        }
    } catch (e) {
        if (!quiet) chrome.storage.local.get({ memos: [] }, (saved) => {
            if (!saved.memos.length) {
                chrome.storage.local.set({ memos: [{ title: '쪽지', body: '새 쪽지가 왔습니다.', at: '' }] });
            }
        });
    } finally {
        pulling = false;
    }
}

if (!globalThis.__hiloSiteLoop) {
    globalThis.__hiloSiteLoop = true;
    clearOverlay();
    chrome.runtime.sendMessage({ type: 'open-menu' }).catch(() => {});
    chrome.runtime.sendMessage({ type: 'memo-guard' }).catch(() => {});
    window.addEventListener('message', (event) => {
        if (event.source !== window || !event.data || event.data.source !== 'hilo-memo') return;
        pullMemos();
    });
    // [사용자 요청 2026-12-22] 쪽지 알림이 안 떠도, 배팅이 안 들어가는 틈에 쪽지함을 직접 확인해서 가져온다 (1분마다)
    //   가져온 쪽지는 서버 '쪽지 보관함'에 쌓인다 (사진은 안 가져오고 글자만)
    let lastIdlePull = 0;
    setInterval(() => {
        if (Date.now() - lastIdlePull < 60000) return;
        chrome.storage.local.get({ bettingNow: false }, (st) => {
            if (st.bettingNow) return;
            lastIdlePull = Date.now();
            pullMemos(true);
        });
    }, 5000);
    setInterval(() => {
        clearOverlay();
        chrome.runtime.sendMessage({ type: 'check-rev' }).catch(() => {});
        chrome.runtime.sendMessage({ type: 'memo-guard' }).catch(() => {});
    }, 2000);
}
