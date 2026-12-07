function line(name, src) {
    if (!src) return `<li><span class="off">●</span> ${name}: 대기</li>`;
    if (src.enabled === false) return `<li><span class="off">●</span> ${name}: 사용 안 함 (UPSTREAM_SOCKET_URL 미설정)</li>`;
    if (src.ok) return `<li><span class="ok">●</span> ${name}: 정상</li>`;
    return `<li><span class="bad">●</span> ${name}: 오류 ${src.error || '연결 대기'}</li>`;
}

export function renderSources(state) {
    const s = state.sources || {};
    document.getElementById('sources').innerHTML =
        line('결과 조회 (result.json)', s.poller) + line('원본 소켓', s.socket);
}
