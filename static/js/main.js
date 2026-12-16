import { getState, subscribe } from './store.js';
import { connect } from './realtime.js';
import { renderConnection } from './views/connection-view.js';
import { renderRound, renderCountdown } from './views/round-view.js';
import { renderCards } from './views/cards-view.js';
import { renderMatchStrip } from './views/match-strip-view.js';
import { renderColorStrip } from './views/color-strip-view.js';
import { renderOxPanels, renderTopCold } from './views/ox-panels-view.js';
import { renderTotals } from './views/totals-view.js';
import { renderSources } from './views/sources-view.js';
import { renderCalibration, setupCalibration } from './views/calibration-view.js';
import { renderSegments } from './views/segments-view.js';
import { renderGroupFlow } from './views/group-flow-view.js';
import { renderHeights } from './views/heights-view.js';
import { renderRunImpact } from './views/run-impact-view.js';
import { renderPatterns } from './views/patterns-view.js';
import { renderPostPong } from './views/post-pong-view.js';
import { renderShapes } from './views/shapes-view.js';
import { renderPictures } from './views/pictures-view.js';
import { renderBalance } from './views/balance-view.js';
import { renderRotation } from './views/rotation-view.js';
import { renderAgreement } from './views/agreement-view.js';
import { renderPrediction } from './views/prediction-view.js';
import { renderAiLive } from './views/ai-live-view.js';
import { renderPredictionDetail } from './views/prediction-detail-view.js';
import { renderBetRecord } from './views/bet-record-view.js';
import { setupFolds } from './ui/folds.js';
import { setupTabs } from './ui/tabs.js';
import { renderLossReview } from './views/loss-review-view.js';
import { renderLlmLog } from './views/llm-log-view.js';
import { renderResearch, setupResearch } from './views/research-view.js';
import { renderAnalyzerStats, renderAnalyzer15, renderColdBox } from './views/analyzer-stats-view.js';
import { renderPredictionHistory, setupPredictionHistory } from './views/prediction-history-view.js';
import { renderPictureNotes, setupPictureNotes } from './views/picture-notes-view.js';
import { renderCashLedger, setupCashLedger } from './views/cash-ledger-view.js';
import { setupBetLog } from './views/bet-log-view.js';

let lastResultsRef = null;
let lastTimingRef = null;
let lastPredictionRef;

subscribe((state) => {
    renderRound(state);
    if (state.results !== lastResultsRef) {
        lastResultsRef = state.results;
        renderCards(state);
        renderColorStrip(state);
        renderMatchStrip(state);
        renderSegments(state);
        renderGroupFlow(state);
        renderHeights(state);
        renderRunImpact(state);
        renderPatterns(state);
        renderPostPong(state);
        renderShapes(state);
        renderPictures(state);
        renderBalance(state);
        renderRotation(state);
    }
    if (state.prediction !== lastPredictionRef) {
        lastPredictionRef = state.prediction;
        renderBalance(state);
        renderPrediction(state);
        renderOxPanels(state);
        renderAiLive(state);
        renderBetRecord(state);
        renderPredictionDetail(state);
        renderLossReview(state);
        renderAnalyzerStats(state);
        renderAnalyzer15(state);
        renderColdBox(state);
        renderTopCold(state);
        renderPredictionHistory(state);
        renderLlmLog(state);
        renderResearch(state);
        renderAgreement(state);
    }
    if (state.timing !== lastTimingRef) {
        lastTimingRef = state.timing;
        renderCalibration(state);
    }
    renderPictureNotes(state);
    renderCashLedger(state);
    renderTotals(state);
    renderSources(state);
});

setupFolds();
setupTabs();
setupPredictionHistory();
setupResearch();
setupPictureNotes();
setupCashLedger();
setupBetLog();
renderConnection('connecting');
const socket = connect({ onConnectionChange: renderConnection });
setupCalibration(socket);
setInterval(() => renderCountdown(getState()), 100);
