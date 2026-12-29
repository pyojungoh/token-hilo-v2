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

const select = document.getElementById('pick');
const statusEl = document.getElementById('status');
const colorEl = document.getElementById('color');
const metaEl = document.getElementById('meta');

function fillOptions(labels, selected) {
    const keys = FALLBACK.map(([k]) => k);
    Object.keys(labels || {}).forEach((k) => {
        if (!keys.includes(k)) keys.push(k);
    });
    select.innerHTML = keys.map((k) => {
        const name = (labels && labels[k]) || (FALLBACK.find((x) => x[0] === k) || [, k])[1];
        return `<option value="${k}">${name}</option>`;
    }).join('');
    select.value = keys.includes(selected) ? selected : 'daily_mix';
}

function show(saved) {
    const pick = saved.lastPick || {};
    const color = pick.color;
    if (color === 'RED') {
        colorEl.textContent = '빨강';
        colorEl.className = 'color red';
    } else if (color === 'BLACK') {
        colorEl.textContent = '검정';
        colorEl.className = 'color black';
    } else if (color === 'HI' || color === 'LO') {
        colorEl.textContent = `${color} ${pick.prev || ''} ${pick.rate || ''}배 ${pick.amount ? Math.floor(pick.amount / 10000 * 10) / 10 + 'C' : ''}`;   // [2026-12-29] 하이로우 실전
        colorEl.className = 'color none';
    } else {
        colorEl.textContent = pick.hilo ? `하이로우 쉼 · ${pick.why || ''}` : '쉼';
        colorEl.className = 'color none';
    }
    const round = pick.gameID ? `${pick.gameID}회차` : '회차 없음';
    metaEl.textContent = pick.label ? `${pick.label} · ${round}` : round;
    if (saved.connected) {
        statusEl.textContent = '연결됨';
        statusEl.className = 'ok';
    } else {
        statusEl.textContent = saved.error || '연결 끊김';
        statusEl.className = 'bad';
    }
}

chrome.storage.local.get({ pickKey: 'daily_mix', labels: {}, lastPick: null, connected: false, error: '' }, (saved) => {
    fillOptions(saved.labels, saved.pickKey);
    show(saved);
});

select.addEventListener('change', () => {
    chrome.storage.local.set({ pickKey: select.value });
});

chrome.storage.onChanged.addListener((changes, area) => {
    if (area !== 'local') return;
    chrome.storage.local.get({ pickKey: 'daily_mix', labels: {}, lastPick: null, connected: false, error: '' }, (saved) => {
        if (changes.labels || changes.pickKey) fillOptions(saved.labels, saved.pickKey);
        show(saved);
    });
});
