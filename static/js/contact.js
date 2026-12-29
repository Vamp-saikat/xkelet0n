// Contact panel (the "Contact" button, top right of every page)
//   Opens a panel with your social links and a message form.
//   Close: ✕, the dark area, or Esc. Messages go to routes_social.py → send_feedback
//   and you read them at Admin → Inbox.
// Look: static/css/main.css (section 8)
(() => {
    const panel = document.getElementById('contactPanel');
    const openBtn = document.getElementById('contactOpen');
    if (!panel || !openBtn) return;
    const form = document.getElementById('feedbackForm');
    const done = panel.querySelector('.contact-done');
    const message = form.querySelector('textarea[name="message"]');
    const counter = document.getElementById('contactCount');
    const error = form.querySelector('.contact-error');
    const sendBtn = form.querySelector('.contact-send');
    const csrfToken = (document.querySelector('meta[name="csrf-token"]') || {}).content || '';
    let lastFocus = null;

    function open() {
        lastFocus = document.activeElement;
        panel.hidden = false;
        requestAnimationFrame(() => panel.classList.add('is-open'));
        document.body.classList.add('no-scroll');
        openBtn.setAttribute('aria-expanded', 'true');
        setTimeout(() => (form.hidden ? panel.querySelector('.contact-again') : message).focus({ preventScroll: true }), 350);
    }
    function close() {
        panel.classList.remove('is-open');
        document.body.classList.remove('no-scroll');
        openBtn.setAttribute('aria-expanded', 'false');
        setTimeout(() => { panel.hidden = true; }, 350);
        if (lastFocus) lastFocus.focus({ preventScroll: true });
    }
    openBtn.addEventListener('click', open);

    // ---- the always-visible Feedback button (+ the one-time "Enjoying the photos?" bubble) ----
    const nudge = document.getElementById('feedbackNudge');
    const NUDGE_KEY = 'xkelet0n-feedback-nudge';            // remembered in this browser
    const nudgeSeen = () => { try { return localStorage.getItem(NUDGE_KEY); } catch (e) { return '1'; } };
    const nudgeDone = () => { try { localStorage.setItem(NUDGE_KEY, '1'); } catch (e) { /* storage blocked */ } };
    function hideNudge() { if (nudge && !nudge.hidden) { nudge.classList.remove('is-shown'); setTimeout(() => { nudge.hidden = true; }, 300); } nudgeDone(); }
    document.querySelectorAll('[data-feedback-open]').forEach(btn => btn.addEventListener('click', () => {
        hideNudge();
        const choice = form.querySelector('input[name="kind"][value="Feedback"]') || form.querySelector('input[name="kind"]');
        if (choice) choice.checked = true;
        open();
    }));
    if (nudge) {
        nudge.querySelector('.feedback-nudge-close').addEventListener('click', hideNudge);
        // ✏️ show the bubble once, after 30 seconds on the site
        if (!nudgeSeen()) setTimeout(() => {
            if (!panel.hidden || document.body.classList.contains('no-scroll') || document.body.classList.contains('tour-on')) return;   // busy (viewer / panel / tour)
            nudge.hidden = false;
            requestAnimationFrame(() => nudge.classList.add('is-shown'));
            nudgeDone();
            setTimeout(() => { if (!nudge.hidden) { nudge.classList.remove('is-shown'); setTimeout(() => { nudge.hidden = true; }, 300); } }, 12000);
        }, 30000);
    }
    panel.querySelectorAll('[data-contact-close]').forEach(el => el.addEventListener('click', close));
    document.addEventListener('keydown', e => { if (e.key === 'Escape' && !panel.hidden) close(); });

    message.addEventListener('input', () => {
        counter.textContent = message.value.length;
        error.hidden = true;
    });

    form.addEventListener('submit', e => {
        e.preventDefault();
        const data = Object.fromEntries(new FormData(form).entries());
        if ((data.message || '').trim().length < 3) {
            error.textContent = 'Please write a message first.'; error.hidden = false; message.focus(); return;
        }
        sendBtn.disabled = true;
        sendBtn.classList.add('is-sending');
        fetch(form.dataset.url, {
            method: 'POST', credentials: 'same-origin',
            headers: { 'Content-Type': 'application/json', 'X-CSRFToken': csrfToken },
            body: JSON.stringify(data)
        }).then(r => r.json().catch(() => ({})).then(res => ({ status: r.status, res })))
          .then(({ status, res }) => {
              if (status === 401) { location.reload(); return; }      // logged out (inactivity)
              if (!res.ok) { error.textContent = res.error || 'Could not send. Try again.'; error.hidden = false; return; }
              form.reset();
              counter.textContent = '0';
              form.hidden = true;
              done.hidden = false;
              panel.querySelector('.contact-again').focus({ preventScroll: true });
          })
          .catch(() => { error.textContent = 'Connection problem. Try again.'; error.hidden = false; })
          .finally(() => { sendBtn.disabled = false; sendBtn.classList.remove('is-sending'); });
    });

    panel.querySelector('.contact-again').addEventListener('click', () => {
        done.hidden = true;
        form.hidden = false;
        message.focus();
    });
})();
