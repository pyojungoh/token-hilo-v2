/* 하이로우 게임에서 고른 색 버튼에 테두리를 치고, 소리는 계속 끈다. 누르지 않는다. */
const MARK = 'hilo-pick-mark';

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

function load() {
    chrome.storage.local.get({ lastPick: null }, paint);
}

load();
chrome.storage.onChanged.addListener((changes, area) => {
    if (area === 'local' && changes.lastPick) load();
});
setInterval(load, 1000);
