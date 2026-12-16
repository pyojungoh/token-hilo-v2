/* 블루트리 하이로우 페이지 위에 고른 색만 띄운다. 누르지 않는다. */
function onHiloPage() {
    return location.hostname.endsWith('bt-7979.com')
        && (location.pathname.indexOf('minigame') !== -1
            || !!document.querySelector('iframe[src*="gtype=hilo"]'));
}

function ensureStyle() {
    if (document.getElementById('hilo-site-style')) return;
    const style = document.createElement('style');
    style.id = 'hilo-site-style';
    style.textContent = [
        '#hilo-site-badge{position:fixed;z-index:2147483646;left:8px;bottom:78px;',
        'padding:6px 10px;border-radius:999px;font:700 13px/1.2 sans-serif;color:#fff;',
        'background:#222;box-shadow:0 1px 4px rgba(0,0,0,.45);}',
        '#hilo-site-badge.red{background:#c62828;}',
        '#hilo-site-badge.black{background:#212121;border:1px solid #eee;}',
        '#hilo-site-badge.none{background:#455a64;}',
    ].join('');
    (document.head || document.documentElement).appendChild(style);
}

function paint(saved) {
    let el = document.getElementById('hilo-site-badge');
    if (!onHiloPage()) {
        if (el) el.remove();
        return;
    }
    ensureStyle();
    if (!el) {
        el = document.createElement('div');
        el.id = 'hilo-site-badge';
        document.documentElement.appendChild(el);
    }
    const pick = (saved && saved.lastPick) || {};
    const round = pick.gameID ? ` ${pick.gameID}` : '';
    const link = saved && saved.connected ? '' : ' · 끊김';
    if (pick.color === 'RED') {
        el.textContent = '받을 픽 빨강' + round + link;
        el.className = 'red';
    } else if (pick.color === 'BLACK') {
        el.textContent = '받을 픽 검정' + round + link;
        el.className = 'black';
    } else {
        el.textContent = '받을 픽 쉼' + round + link;
        el.className = 'none';
    }
}

function load() {
    chrome.storage.local.get({ lastPick: null, connected: false }, paint);
}

load();
chrome.storage.onChanged.addListener((changes, area) => {
    if (area === 'local' && (changes.lastPick || changes.connected)) load();
});
setInterval(load, 1000);
