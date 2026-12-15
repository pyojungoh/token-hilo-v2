// 모바일 간단 보기(/m): 상단바 · 시간 막대 · 카드 그래프 · 정/꺽 그래프 · 예측기 4종 OX만.
import { getState, subscribe } from './store.js';
import { connect } from './realtime.js';
import { renderConnection } from './views/connection-view.js';
import { renderRound, renderCountdown } from './views/round-view.js';
import { fitTopbar } from './views/cards-view.js';
import { renderMatchStrip } from './views/match-strip-view.js';
import { renderColorStrip } from './views/color-strip-view.js';
import { renderOxList } from './views/ox-panels-view.js';
import { renderAiLive } from './views/ai-live-view.js';
import { renderMiniTop } from './views/prediction-view.js';

const OX_KEYS = ['combo_a', 'combo_b', 'combo_c', 'combo_d'];
let lastResultsRef = null;
let lastPredictionRef;

subscribe((state) => {
    renderRound(state);
    if (state.results !== lastResultsRef) {
        lastResultsRef = state.results;
        renderColorStrip(state);
        renderMatchStrip(state);
    }
    if (state.prediction !== lastPredictionRef) {
        lastPredictionRef = state.prediction;
        renderMiniTop(state);
        renderAiLive(state);
        renderOxList(state, 'ox-mobile', OX_KEYS);
    }
    fitTopbar();
});

renderConnection('connecting');
connect({ onConnectionChange: renderConnection });
setInterval(() => renderCountdown(getState()), 100);
window.addEventListener('resize', fitTopbar);
