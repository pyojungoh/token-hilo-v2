// 상단: AI 가 지금 도는지, 무엇을 하는지. 계산은 서버 상태를 그대로 보여 준다.
const HOW = '3연패면 자리를 다시 앉힙니다. 최근 30판에 반복되면 방법을 빨리 바꿉니다. 2연패 뒤 한 판은 쉽니다.';

function busyText(p) {
    const bits = [];
    if (p?.llm_status?.busy) bits.push('자리를 다시 앉히는 중');
    if (p?.research?.status?.busy) bits.push('패턴을 연구하는 중');
    if (p?.review?.status?.busy) bits.push('연패 원인을 보는 중');
    return bits.join(' · ');
}

function senseText(p) {
    const r = p?.next?.regime;
    if (!r || r.name === '보통' || !r.why) return '';
    return `감지: ${r.why}`;
}

export function renderAiLive(state) {
    const el = document.getElementById('ai-live');
    if (!el) return;
    const p = state.prediction;
    const llm = p?.llm_status;
    const work = busyText(p);
    const sense = senseText(p);
    if (!p || !llm) {
        el.innerHTML = '<b>AI 확인 중</b><small>예측이 오면 상태를 표시합니다.</small>';
        return;
    }
    if (!llm.enabled) {
        el.innerHTML = `<b class="off">AI 꺼짐</b><small>${llm.reason || '호출할 수 없음'}</small>`;
        return;
    }
    const how = sense ? `${sense} ${HOW}` : HOW;
    if (work) {
        el.innerHTML = `<b class="busy">AI 돌아가는 중</b><small>${work}. ${how}</small>`;
        return;
    }
    el.innerHTML = `<b class="on">AI 대기</b><small>${how}</small>`;
}
