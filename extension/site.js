/* 사이트 위에 얹지 않는다. 겹친 칸이 남아 있으면 지우고, 메뉴는 따로 연다. */
function clearOverlay() {
    ['hilo-panel', 'hilo-site-style', 'hilo-site-badge'].forEach((id) => {
        const el = document.getElementById(id);
        if (el) el.remove();
    });
}

clearOverlay();
chrome.runtime.sendMessage({ type: 'open-menu' }).catch(() => {});
setInterval(() => {
    clearOverlay();
    chrome.runtime.sendMessage({ type: 'check-rev' }).catch(() => {});
}, 2000);
