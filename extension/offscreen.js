/* 창이 내려가 있어도 이 쪽 시계는 줄어들지 않는다. 게임 쪽을 짧게 깨운다. */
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
} catch (e) { /* 소리가 없어도 아래 깨우기는 돈다 */ }

setInterval(() => {
    chrome.runtime.sendMessage({ type: 'bet-pulse' }).catch(() => {});
}, 400);
