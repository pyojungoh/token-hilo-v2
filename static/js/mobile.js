// 모바일 간단 보기(/m): 상단바 · 시간 막대 · 카드 그래프 · 정/꺽 그래프 · 예측기 4종 OX만.
import { getState, subscribe } from './store.js';
import { connect } from './realtime.js';
import { renderConnection } from './views/connection-view.js';
import { renderRound, renderCountdown } from './views/round-view.js';
import { renderMatchStrip } from './views/match-strip-view.js';
import { renderColorStrip } from './views/color-strip-view.js';
import { renderOxList } from './views/ox-panels-view.js';
import { renderAiLive } from './views/ai-live-view.js';
import { renderMiniTop } from './views/prediction-view.js';

const TOP_KEYS = [];

// 이 페이지는 화면 폭과 상관없이 고정바 실제 높이만큼 본문을 내린다
function fitTopbar() {
    const bar = document.querySelector('.topbar');
    if (bar) document.documentElement.style.setProperty('--topbar-h', `${bar.offsetHeight}px`);
}
const OX_KEYS = ['combo_d', 'merge3', 'merge4', 'combo_a', 'combo_b', 'combo_c'];
let lastResultsRef = null;
let lastPredictionRef;

// 예측이 이미 결과가 나온 회차를 가리키면(새 예측 도착 전) 낡은 픽
function isStale(state) {
    const g = Number(state.prediction?.next?.gameID);
    const latest = Number(state.latest_round);
    return !g || (Number.isFinite(latest) && g <= latest);
}

subscribe((state) => {
    renderRound(state);
    if (state.results !== lastResultsRef) {
        lastResultsRef = state.results;
        renderColorStrip(state);
        renderMatchStrip(state);
        renderOxList(state, 'ox-mobile', OX_KEYS, isStale(state));
        renderOxList(state, 'm-top-ox', TOP_KEYS, isStale(state));
    }
    if (state.prediction !== lastPredictionRef) {
        lastPredictionRef = state.prediction;
        renderMiniTop(state);
        renderAiLive(state);
        renderOxList(state, 'ox-mobile', OX_KEYS, isStale(state));
        renderOxList(state, 'm-top-ox', TOP_KEYS, isStale(state));
    }
    fitTopbar();
});

renderConnection('connecting');
connect({ onConnectionChange: renderConnection });
setInterval(() => renderCountdown(getState()), 100);
window.addEventListener('resize', fitTopbar);
