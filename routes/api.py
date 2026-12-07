from flask import Blueprint, jsonify, request

from services.game_state import state
from services.prediction import service as prediction_service

bp = Blueprint('api', __name__)


def _no_store(data):
    resp = jsonify(data)
    resp.headers['Cache-Control'] = 'no-store'
    return resp


@bp.get('/api/state')
def get_state():
    return _no_store(state.snapshot())


@bp.get('/api/prediction-history')
def prediction_history():
    """?before=회차(이 회차보다 이전) &limit=행 수 &live=1(실시간 예측만)."""
    return _no_store(prediction_service.history(
        before=request.args.get('before', type=int),
        limit=request.args.get('limit', type=int),
        live_only=request.args.get('live') == '1',
    ))


@bp.post('/api/research/run')
def research_run():
    return _no_store(prediction_service.research_now())


@bp.get('/health')
def health():
    return jsonify({'ok': True})
