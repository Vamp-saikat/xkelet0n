/* TIME ON SITE — while this page is open, visible AND being used (mouse, keys, scrolling, touch in the
   last 60 seconds), tell the server "still here" every 30 seconds. See tracking.py.
   Background tabs and idle screens don't count. Nothing is sent about what you click or type. */
(() => {
    const EVERY = 30, IDLE = 60;               // seconds (EVERY must match BEAT_SECONDS in tracking.py)
    const csrf = document.querySelector('meta[name="csrf-token"]');
    let lastActive = Date.now(), tick = Date.now(), active = 0;
    ['pointermove', 'pointerdown', 'keydown', 'scroll', 'touchstart', 'wheel'].forEach(ev =>
        addEventListener(ev, () => { lastActive = Date.now(); }, { passive: true, capture: true }));
    const send = (secs) => {
        if (secs < 1) return;
        fetch('/t/beat', { method: 'POST', keepalive: true, credentials: 'same-origin',
            headers: { 'Content-Type': 'application/json', 'X-CSRFToken': csrf ? csrf.content : '' },
            body: JSON.stringify({ s: Math.round(secs) }) }).catch(() => {});
    };
    setInterval(() => {
        const now = Date.now();
        if (document.visibilityState === 'visible' && now - lastActive < IDLE * 1000) active += (now - tick) / 1000;
        tick = now;
        if (active >= EVERY) { send(active); active = 0; }
    }, 5000);
    addEventListener('visibilitychange', () => {        // leaving the tab: send what's left
        if (document.visibilityState === 'hidden') { send(active); active = 0; }
        tick = Date.now();
    });
})();
