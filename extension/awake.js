/* 창을 내리거나 가려도 게임 시계와 연결이 멈추지 않게 한다. */
if (!globalThis.__hiloAwake) {
    globalThis.__hiloAwake = true;
    const stopHide = (event) => {
        event.stopImmediatePropagation();
    };
    document.addEventListener('visibilitychange', stopHide, true);
    window.addEventListener('blur', stopHide, true);
    window.addEventListener('pagehide', stopHide, true);
    try {
        Object.defineProperty(Document.prototype, 'hidden', {
            configurable: true,
            get() { return false; },
        });
        Object.defineProperty(Document.prototype, 'visibilityState', {
            configurable: true,
            get() { return 'visible'; },
        });
    } catch (e) { /* 이미 막혀 있으면 소리로만 깨운다 */ }
    try {
        const ctx = new AudioContext();
        const osc = ctx.createOscillator();
        const gain = ctx.createGain();
        gain.gain.value = 0.00001;
        osc.frequency.value = 180;
        osc.connect(gain);
        gain.connect(ctx.destination);
        osc.start();
        setInterval(() => {
            if (ctx.state !== 'running') ctx.resume();
        }, 2000);
    } catch (e) { /* 소리를 못 켜도 바깥 깨우기는 계속한다 */ }
}
