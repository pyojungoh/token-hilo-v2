/* 블루트리 하이로우 화면 옆에 설정과 지금 픽을 띄운다. 누르지 않는다. */
const FALLBACK = [
    ['daily_mix', '오늘 6조합 종합'],
    ['daily1', '오늘1'],
    ['daily2', '오늘2'],
    ['daily3', '오늘3'],
    ['daily4', '오늘4'],
    ['daily5', '오늘5'],
    ['daily6', '오늘6'],
    ['pred', '예측픽'],
    ['leader_streak', '1순위 (연승)'],
    ['leader_rate', '1순위 (승률)'],
    ['cold', '꼴찌 픽 (15회≤39%)'],
    ['cold_all', '꼴찌 픽 (전체)'],
    ['merge6', '6종 종합'],
];

function onHiloPage() {
    return location.hostname.endsWith('bt-7979.com')
        && (location.pathname.indexOf('minigame') !== -1
            || !!document.querySelector('iframe[src*="gtype=hilo"]'));
}

function esc(text) {
    return String(text).replace(/[&<>"]/g, (ch) => ({
        '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;',
    }[ch]));
}

function ensureStyle() {
    if (document.getElementById('hilo-site-style')) return;
    const style = document.createElement('style');
    style.id = 'hilo-site-style';
    style.textContent = [
        '#hilo-panel{position:fixed;top:0;bottom:0;width:232px;z-index:2147483646;',
        'box-sizing:border-box;padding:14px 12px;background:#141820;color:#eee;',
        'font:14px/1.4 sans-serif;box-shadow:0 0 18px rgba(0,0,0,.45);overflow:auto;',
        'transition:left .2s ease,right .2s ease;}',
        '#hilo-panel.right{right:0;}',
        '#hilo-panel.left{left:0;}',
        '#hilo-panel.closed.right{right:-232px;}',
        '#hilo-panel.closed.left{left:-232px;}',
        '#hilo-panel .tab{position:absolute;top:72px;width:36px;min-height:64px;padding:8px 4px;',
        'border:0;border-radius:8px 0 0 8px;background:#1d2430;color:#fff;font:700 12px/1.2 sans-serif;cursor:pointer;}',
        '#hilo-panel.left .tab{right:-36px;border-radius:0 8px 8px 0;}',
        '#hilo-panel.right .tab{left:-36px;}',
        '#hilo-panel h2{margin:0 0 8px;font-size:14px;}',
        '#hilo-panel .color{margin:0 0 4px;font-size:32px;font-weight:700;}',
        '#hilo-panel .color.red{color:#ff8a80;}',
        '#hilo-panel .color.black{color:#f5f5f5;}',
        '#hilo-panel .color.none{color:#90a4ae;font-size:26px;}',
        '#hilo-panel .meta,#hilo-panel .status{margin:0 0 6px;color:#9aa;font-size:12px;}',
        '#hilo-panel .status.ok{color:#7dcea0;}',
        '#hilo-panel .status.bad{color:#e57373;}',
        '#hilo-panel label{display:block;margin-top:12px;color:#9aa;font-size:12px;}',
        '#hilo-panel select{width:100%;margin-top:4px;padding:6px;background:#222;color:#eee;border:1px solid #444;border-radius:6px;}',
        '#hilo-panel .sides{display:flex;gap:6px;margin-top:6px;}',
        '#hilo-panel .sides button{flex:1;padding:6px;border:1px solid #444;border-radius:6px;background:#222;color:#eee;cursor:pointer;}',
        '#hilo-panel .sides button.on{border-color:#ffd54f;color:#ffd54f;}',
        '#hilo-panel .note{margin:12px 0 0;color:#778;font-size:12px;}',
    ].join('');
    (document.head || document.documentElement).appendChild(style);
}

function ensurePanel() {
    let panel = document.getElementById('hilo-panel');
    if (panel) return panel;
    ensureStyle();
    panel = document.createElement('aside');
    panel.id = 'hilo-panel';
    panel.innerHTML = [
        '<button type="button" class="tab">픽</button>',
        '<h2>지금 들어온 픽</h2>',
        '<p class="color none">-</p>',
        '<p class="meta"></p>',
        '<p class="status">연결 중…</p>',
        '<label>어떤 칸을 받을지<select></select></label>',
        '<label>창 위치<div class="sides">',
        '<button type="button" data-side="left">왼쪽</button>',
        '<button type="button" data-side="right">오른쪽</button>',
        '</div></label>',
        '<p class="note">소리는 항상 꺼 둡니다. 배팅 버튼은 아직 누르지 않습니다.</p>',
    ].join('');
    document.documentElement.appendChild(panel);
    panel.querySelector('.tab').addEventListener('click', () => {
        const open = panel.classList.contains('closed');
        chrome.storage.local.set({ panelOpen: open });
    });
    panel.querySelector('select').addEventListener('change', (ev) => {
        chrome.storage.local.set({ pickKey: ev.target.value });
    });
    panel.querySelectorAll('[data-side]').forEach((button) => {
        button.addEventListener('click', () => {
            chrome.storage.local.set({ panelSide: button.getAttribute('data-side') });
        });
    });
    return panel;
}

function fillOptions(panel, labels, selected) {
    const select = panel.querySelector('select');
    if (document.activeElement === select) return;
    const keys = FALLBACK.map(([key]) => key);
    Object.keys(labels || {}).forEach((key) => {
        if (!keys.includes(key)) keys.push(key);
    });
    const current = keys.includes(selected) ? selected : 'daily_mix';
    select.innerHTML = keys.map((key) => {
        const name = (labels && labels[key]) || (FALLBACK.find((row) => row[0] === key) || [, key])[1];
        return `<option value="${esc(key)}">${esc(name)}</option>`;
    }).join('');
    select.value = current;
}

function paint(saved) {
    const old = document.getElementById('hilo-panel');
    if (!onHiloPage()) {
        if (old) old.remove();
        return;
    }
    const panel = ensurePanel();
    const side = saved.panelSide === 'left' ? 'left' : 'right';
    panel.className = side + (saved.panelOpen === false ? ' closed' : '');
    panel.querySelectorAll('[data-side]').forEach((button) => {
        button.classList.toggle('on', button.getAttribute('data-side') === side);
    });
    fillOptions(panel, saved.labels, saved.pickKey);
    const pick = saved.lastPick || {};
    const colorEl = panel.querySelector('.color');
    const tab = panel.querySelector('.tab');
    if (pick.color === 'RED') {
        colorEl.textContent = '빨강';
        colorEl.className = 'color red';
        tab.textContent = '빨강';
    } else if (pick.color === 'BLACK') {
        colorEl.textContent = '검정';
        colorEl.className = 'color black';
        tab.textContent = '검정';
    } else {
        colorEl.textContent = '쉼';
        colorEl.className = 'color none';
        tab.textContent = '쉼';
    }
    const round = pick.gameID ? `${pick.gameID}회차` : '회차 없음';
    panel.querySelector('.meta').textContent = pick.label ? `${pick.label} · ${round}` : round;
    const status = panel.querySelector('.status');
    if (saved.connected) {
        status.textContent = '연결됨';
        status.className = 'status ok';
    } else {
        status.textContent = saved.error || '연결 끊김';
        status.className = 'status bad';
    }
}

function load() {
    chrome.storage.local.get({
        pickKey: 'daily_mix',
        labels: {},
        lastPick: null,
        connected: false,
        error: '',
        panelSide: 'right',
        panelOpen: true,
    }, paint);
}

load();
chrome.storage.onChanged.addListener((changes, area) => {
    if (area === 'local') load();
});
setInterval(load, 1000);
setInterval(() => {
    chrome.runtime.sendMessage({ type: 'check-rev' }).catch(() => {});
}, 2000);
