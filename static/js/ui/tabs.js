// 하단 탭으로 페이지를 바꾼다. 이 기기에 마지막 탭을 기억한다.
const KEY = 'thv2.tab';

export function setupTabs() {
    const nav = document.getElementById('tab-nav');
    const pages = document.getElementById('tab-pages');
    if (!nav || !pages) return;

    const buttons = [...nav.querySelectorAll('[data-tab]')];
    const panels = [...pages.querySelectorAll('[data-tab-panel]')];

    function show(id) {
        buttons.forEach((b) => b.classList.toggle('on', b.dataset.tab === id));
        panels.forEach((p) => {
            const on = p.dataset.tabPanel === id;
            p.hidden = !on;
            p.classList.toggle('on', on);
        });
        try {
            localStorage.setItem(KEY, id);
        } catch (_) { /* ignore */ }
    }

    let start = 'stats';
    try {
        start = localStorage.getItem(KEY) || start;
    } catch (_) { /* ignore */ }
    if (!buttons.some((b) => b.dataset.tab === start)) start = buttons[0]?.dataset.tab || 'stats';
    show(start);

    nav.addEventListener('click', (ev) => {
        const btn = ev.target.closest('[data-tab]');
        if (!btn) return;
        ev.preventDefault();
        show(btn.dataset.tab);
    });
}
