/* 하이로우 게임 화면에서 고른 색 버튼만 테두리로 보여 준다. 누르지 않는다. */
const MARK = 'hilo-pick-mark';

function ensureStyle() {
    if (document.getElementById('hilo-pick-style')) return;
    const style = document.createElement('style');
    style.id = 'hilo-pick-style';
    style.textContent = [
        '.' + MARK + '{outline:3px solid #ffd54f !important;outline-offset:2px;}',
        '#hilo-pick-badge{position:fixed;z-index:2147483646;top:6px;right:6px;',
        'padding:4px 8px;border-radius:999px;font:700 12px/1.2 sans-serif;color:#fff;',
        'background:#222;box-shadow:0 1px 4px rgba(0,0,0,.45);}',
        '#hilo-pick-badge.red{background:#c62828;}',
        '#hilo-pick-badge.black{background:#212121;border:1px solid #eee;}',
        '#hilo-pick-badge.none{background:#455a64;}',
    ].join('');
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

function badge() {
    let el = document.getElementById('hilo-pick-badge');
    if (!el) {
        el = document.createElement('div');
        el.id = 'hilo-pick-badge';
        document.documentElement.appendChild(el);
    }
    return el;
}

function paint(saved) {
    if (!isHilo()) return;
    ensureStyle();
    document.querySelectorAll('.' + MARK).forEach((el) => el.classList.remove(MARK));
    const pick = (saved && saved.lastPick) || {};
    const color = pick.color;
    const box = badge();
    const round = pick.gameID ? ` ${pick.gameID}` : '';
    const link = saved && saved.connected ? '' : ' · 끊김';
    if (color === 'RED') {
        box.textContent = '빨강' + round + link;
        box.className = 'red';
        const button = colorButton('RED');
        if (button) button.classList.add(MARK);
    } else if (color === 'BLACK') {
        box.textContent = '검정' + round + link;
        box.className = 'black';
        const button = colorButton('BLACK');
        if (button) button.classList.add(MARK);
    } else {
        box.textContent = '쉼' + round + link;
        box.className = 'none';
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
