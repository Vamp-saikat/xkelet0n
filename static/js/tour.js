/* FIRST-VISIT TOUR — a short guided tour the first time someone opens the home page.
   • Runs once per browser (remembered in localStorage). "Skip" ends it at any step.
   • "Take the tour" in the footer (any element with data-tour-start) replays it.
   • Steps whose target isn't on screen (e.g. Shop switched off, or already logged in) are left out.
   ✏️ Change the words in STEPS below. Look: static/css/main.css ("First-visit tour"). */
(() => {
    const KEY = 'xkelet0n-tour-done';
    const isPhone = () => matchMedia('(max-width: 768px)').matches;
    const STEPS = [
        { title: 'Welcome to lens_n_liners', text: 'Wildlife, landscapes and travel, one frame at a time. Here’s a 20-second look around.' },
        { el: '.sidebar .nav-items', title: 'The menu', text: () => isPhone()
            ? 'Everything lives in this bar at the bottom. Swipe it sideways to see every page.'
            : 'Everything lives here. Hover the menu to see the names of the pages.' },
        { el: '.sidebar a[href$="/categories"]', title: 'Browse by subject', text: 'Birds, wildlife, landscapes and more. Tap any photo to see it full screen.' },
        { el: '.sidebar a[href$="/locations"]', title: 'Explore the map', text: 'See where each photo was taken, state by state.' },
        { el: '.sidebar a[href$="/puzzle"]', title: 'Play the puzzle', text: 'Turn any photo into a puzzle. Anyone can play; log in to save your score on the leaderboard.' },
        { el: '.sidebar a[href$="/shop"]', title: 'Shop', text: 'License a photo as a digital file, or see the gear I shoot with.' },
        { el: '#recentCarousel .cf-slide.is-active', title: 'Full screen, like, comment, share', text: 'Open any photo to view it large. ♥ to like, 💬 to comment, and share its link with friends.' },
        { el: '.topbar-login', title: 'Log in (optional)', text: 'You can browse without an account. Log in only to like, comment and save puzzle scores.' },
        { el: '#contactOpen', title: 'Say hello', text: 'Questions, collaborations or print enquiries: send a message any time.' },
        { el: '.feedback-tab', title: 'Feedback', text: 'Spotted a bug or have an idea? This button is always here.' },
    ];

    let steps = [], i = 0, layer, hole, card, follow;
    const visible = el => { if (!el) return false; const r = el.getBoundingClientRect(); const cs = getComputedStyle(el);
        return r.width > 0 && r.height > 0 && cs.visibility !== 'hidden' && cs.display !== 'none'; };

    function build() {
        layer = document.createElement('div');
        layer.className = 'tour';
        layer.innerHTML = `<div class="tour-hole" aria-hidden="true"></div>
            <div class="tour-card" role="dialog" aria-modal="true" aria-labelledby="tourTitle" aria-describedby="tourText">
                <p class="tour-count"></p><h2 id="tourTitle"></h2><p id="tourText"></p>
                <div class="tour-btns"><button type="button" class="tour-skip">Skip tour</button>
                    <span><button type="button" class="tour-back">Back</button>
                    <button type="button" class="tour-next">Next</button></span></div></div>`;
        document.body.appendChild(layer);
        hole = layer.querySelector('.tour-hole');
        card = layer.querySelector('.tour-card');
        layer.querySelector('.tour-skip').addEventListener('click', end);
        layer.querySelector('.tour-back').addEventListener('click', () => go(i - 1));
        layer.querySelector('.tour-next').addEventListener('click', () => (i >= steps.length - 1 ? end() : go(i + 1)));
        layer.addEventListener('click', e => { if (e.target === layer) go(i + 1 >= steps.length ? i : i + 1); });
    }

    function place() {
        const s = steps[i], el = s.el && document.querySelector(s.el);
        const vw = innerWidth, vh = innerHeight, pad = 8;
        if (!el) {                                 // welcome step: card in the middle, no spotlight
            hole.style.cssText = `left:${vw / 2}px;top:${vh / 2}px;width:0;height:0`;
            card.style.left = `${Math.max(12, (vw - card.offsetWidth) / 2)}px`;
            card.style.top = `${Math.max(12, (vh - card.offsetHeight) / 2)}px`;
            return;
        }
        const r = el.getBoundingClientRect();
        const box = { l: Math.max(4, r.left - pad), t: Math.max(4, r.top - pad) };
        box.w = Math.min(vw - 4, r.right + pad) - box.l; box.h = Math.min(vh - 4, r.bottom + pad) - box.t;
        hole.style.cssText = `left:${box.l}px;top:${box.t}px;width:${box.w}px;height:${box.h}px`;
        const cw = card.offsetWidth, ch = card.offsetHeight, gap = 14;
        let left = box.l + box.w / 2 - cw / 2, top;
        if (box.t + box.h + gap + ch < vh) top = box.t + box.h + gap;            // room below the target
        else if (box.t - gap - ch > 0) top = box.t - gap - ch;                   // room above
        else {                                                                   // tall target (side menu): beside it
            top = box.t + box.h / 2 - ch / 2;
            left = box.l + box.w + gap + cw < vw ? box.l + box.w + gap : box.l - gap - cw;
        }
        card.style.left = `${Math.min(vw - cw - 12, Math.max(12, left))}px`;
        card.style.top = `${Math.min(vh - ch - 12, Math.max(12, top))}px`;
    }

    function go(n) {
        if (n < 0 || n >= steps.length) return;
        i = n;
        const s = steps[i];
        layer.querySelector('.tour-count').textContent = `${i + 1} of ${steps.length}`;
        layer.querySelector('#tourTitle').textContent = s.title;
        layer.querySelector('#tourText').textContent = typeof s.text === 'function' ? s.text() : s.text;
        layer.querySelector('.tour-back').hidden = i === 0;
        layer.querySelector('.tour-next').textContent = i === 0 ? 'Show me around' : i === steps.length - 1 ? 'Done' : 'Next';
        const el = s.el && document.querySelector(s.el);
        if (el) {
            const r = el.getBoundingClientRect();
            if (r.top < 0 || r.bottom > innerHeight) {
                el.scrollIntoView({ block: 'center', behavior: matchMedia('(prefers-reduced-motion: reduce)').matches ? 'auto' : 'smooth' });
                setTimeout(place, 450);
            }
            if (el.closest('.sidebar') && el !== document.querySelector('.sidebar .nav-items')) el.scrollIntoView({ inline: 'center', block: 'nearest' });
        }
        place();
        layer.querySelector('.tour-next').focus({ preventScroll: true });
    }

    function start() {
        if (document.querySelector('.tour') || document.body.classList.contains('no-scroll')) return;
        steps = STEPS.filter(s => !s.el || visible(document.querySelector(s.el)));
        build();
        document.body.classList.add('tour-on');
        requestAnimationFrame(() => layer.classList.add('is-shown'));
        go(0);
        addEventListener('resize', place);
        addEventListener('scroll', place, { passive: true });
        follow = setInterval(place, 400);          // keeps up with things that move (the photo carousel)
        document.addEventListener('keydown', onKey);
    }
    function onKey(e) {
        if (e.key === 'Escape') end();
        else if (e.key === 'ArrowRight') go(i + 1);
        else if (e.key === 'ArrowLeft') go(i - 1);
    }
    function end() {
        try { localStorage.setItem(KEY, '1'); } catch (e) { /* storage blocked */ }
        clearInterval(follow);
        removeEventListener('resize', place);
        removeEventListener('scroll', place);
        document.removeEventListener('keydown', onKey);
        document.body.classList.remove('tour-on');
        if (layer) { layer.classList.remove('is-shown'); const l = layer; setTimeout(() => l.remove(), 250); layer = null; }
        window.scrollTo({ top: 0, behavior: 'smooth' });
    }

    document.addEventListener('click', e => { if (e.target.closest('[data-tour-start]')) { e.preventDefault(); window.scrollTo(0, 0); setTimeout(start, 50); } });
    window.xkTour = { start, end };

    // first visit to the home page → start after a moment
    const auto = document.currentScript && document.currentScript.dataset.auto === '1';
    let done = '1';
    try { done = localStorage.getItem(KEY); } catch (e) { /* storage blocked: never auto-start */ }
    if (auto && !done) addEventListener('load', () => setTimeout(start, 900));
})();
