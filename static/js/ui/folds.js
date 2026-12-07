// 접는 패널(<details data-fold>) 열림 상태를 이 기기에 기억한다.
const KEY = 'thv2.folds';

function load() {
    try {
        return JSON.parse(localStorage.getItem(KEY)) || {};
    } catch {
        return {};
    }
}

export function setupFolds() {
    const saved = load();
    document.querySelectorAll('details[data-fold]').forEach((el) => {
        const id = el.dataset.fold;
        if (id in saved) el.open = saved[id];
        el.addEventListener('toggle', () => {
            const cur = load();
            cur[id] = el.open;
            localStorage.setItem(KEY, JSON.stringify(cur));
        });
    });
}
