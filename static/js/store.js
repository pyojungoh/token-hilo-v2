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

export function apply(partial) {
    if (typeof partial.server_time === 'number') {
        state.serverOffsetSec = partial.server_time - Date.now() / 1000;
    }
    Object.assign(state, partial);
    listeners.forEach((fn) => fn(state));
}

export function serverNowSec() {
    return Date.now() / 1000 + state.serverOffsetSec;
}
