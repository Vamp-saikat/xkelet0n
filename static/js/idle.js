// Inactivity logout
//   Moving the mouse, typing, scrolling or touching the screen counts as activity.
//   While you're active, the server is told so (a tiny /ping) at most once a minute —
//   that way reading a page or playing the puzzle doesn't log you out.
//   One minute before the limit a small card asks "Still there?".
//   At the limit the page reloads; the server sees the time is up, logs you out and shows
//   the login page. After logging in you come straight back to the same page.
// The limit (minutes) is IDLE_TIMEOUT_MINUTES in config.py. Look: .idle-warn in static/css/main.css
(() => {
    const me = document.currentScript;
    const minutes = parseFloat(me.dataset.minutes);
    if (!minutes) return;
    const LIMIT = minutes * 60 * 1000;
    const WARN = Math.min(60 * 1000, LIMIT / 2);   // ✏️ warn this long before (max 1 minute)
    const PING_EVERY = Math.min(60 * 1000, LIMIT / 4); // ✏️ tell the server at most once a minute
    const pingUrl = me.dataset.ping;

    let lastActive = Date.now();
    let lastPing = Date.now();                     // loading this page already counted
    const warn = document.getElementById('idleWarn');
    const count = document.getElementById('idleCount');

    function ping() {
        lastPing = Date.now();
        fetch(pingUrl, { credentials: 'same-origin', cache: 'no-store' })
            .then(r => { if (r.status === 401) location.reload(); })   // already logged out on the server
            .catch(() => { /* offline: try again on the next activity */ });
    }

    function activity() {
        lastActive = Date.now();
        if (!warn.hidden) warn.hidden = true;
        if (Date.now() - lastPing > PING_EVERY) ping();
    }
    ['pointerdown', 'pointermove', 'keydown', 'wheel', 'scroll', 'touchstart'].forEach(type =>
        window.addEventListener(type, activity, { passive: true, capture: true }));
    document.getElementById('idleStay').addEventListener('click', () => { activity(); ping(); });

    // At the limit the page reloads. If you've been busy in another tab of the site, the server
    // knows (that tab pinged it), so the reload simply shows the page again — still logged in.
    function check() {
        const idle = Date.now() - lastActive;
        if (idle >= LIMIT + 3000) {
            location.reload();
            return;
        }
        if (idle >= LIMIT - WARN) {
            warn.hidden = false;
            count.textContent = Math.max(0, Math.ceil((LIMIT - idle) / 1000));
        }
    }
    setInterval(check, 1000);
    // coming back to a tab after a long time: check straight away
    document.addEventListener('visibilitychange', () => { if (!document.hidden) check(); });
})();
