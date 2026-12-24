// 서버에서 받은 상태 보관. 브라우저는 계산하지 않고 표시만 한다.
const state = {
    results: [],
    latest_round: null,
    next_round: null,
    latest_at: null,
    round_sec: 21.03,
    timing: null,
    status: null,
    totals: null,
    sources: null,
    serverOffsetSec: 0,
};

const listeners = new Set();

export function getState() {
    return state;
}

export function subscribe(fn) {
    listeners.add(fn);
    return () => listeners.delete(fn);
}

// [2026-12-24] 서버 시계 맞춤: 받을 때마다 그대로 덮으면 전송·처리 지연만큼 초가 뚝뚝 튐.
// 지연은 늘 '서버 시각이 옛날로 보이게'만 하므로, 최근 60초 표본 중 가장 큰 값(= 지연이 가장 적었던 것)을 쓴다.
const offSamples = [];
function noteOffset(serverTime) {
    const nowMs = Date.now();
    offSamples.push({ at: nowMs, off: serverTime - nowMs / 1000 });
    while (offSamples.length && nowMs - offSamples[0].at > 60000) offSamples.shift();
    if (offSamples.length > 200) offSamples.splice(0, offSamples.length - 200);
    state.serverOffsetSec = Math.max(...offSamples.map((x) => x.off));
}

export function apply(partial) {
    if (typeof partial.server_time === 'number') {
        noteOffset(partial.server_time);
    }
    Object.assign(state, partial);
    listeners.forEach((fn) => fn(state));
}

export function serverNowSec() {
    return Date.now() / 1000 + state.serverOffsetSec;
}
