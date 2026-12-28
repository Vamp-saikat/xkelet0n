// Home page "Recent Work" carousel.
//   • centre photo large, neighbours smaller and turned slightly (3D)
//   • click a side photo → it moves to the centre; click the centre photo → full-screen viewer
//   • drag with the mouse or swipe with a finger; ← → keys when the carousel is focused
//   • moves on by itself; pauses while hovered/touched/focused or when the tab is hidden
//   • a blurred copy of the centre photo glows behind it
// Look and sizes: static/css/home.css (".cf" section)
document.addEventListener('DOMContentLoaded', () => {
    const root = document.getElementById('recentCarousel');
    if (!root) return;

    const stage = root.querySelector('.cf-stage');
    const slides = Array.from(root.querySelectorAll('.cf-slide'));
    const dots = Array.from(root.querySelectorAll('.cf-dot'));
    const glows = Array.from(root.querySelectorAll('.cf-ambient-img'));
    const n = slides.length;
    const reduceMotion = window.matchMedia('(prefers-reduced-motion: reduce)').matches;

    let index = 0;          // which photo is in the centre
    let pos = 0;            // current position (can be "between" photos while dragging)
    let glowLayer = 0;

    if (n < 2) { root.querySelector('.cf-dock').hidden = true; }

    // distance of photo i from the centre, wrapping around so the carousel is endless
    function distance(i, p) {
        let d = ((i - p) % n + n) % n;
        if (d > n / 2) d -= n;
        return d;
    }

    function render() {
        slides.forEach((s, i) => {
            const d = distance(i, pos);
            s.style.setProperty('--d', d.toFixed(3));
            s.style.setProperty('--ad', Math.abs(d).toFixed(3));
            s.style.zIndex = String(100 - Math.round(Math.abs(d) * 10));
            s.style.visibility = Math.abs(d) > 2.6 ? 'hidden' : 'visible';   // far-away photos hidden
            s.tabIndex = Math.round(d) === 0 ? 0 : -1;
        });
    }

    function setActive(i) {
        index = (i + n) % n;
        pos = index;
        slides.forEach((s, k) => {
            s.classList.toggle('is-active', k === index);
            s.setAttribute('aria-current', k === index ? 'true' : 'false');
        });
        // restart the timer bar on the new active dot
        dots.forEach((d, k) => {
            d.classList.remove('is-active');
            if (k === index) { void d.offsetWidth; d.classList.add('is-active'); }
        });
        // cross-fade the background glow
        const src = slides[index].dataset.thumb;
        if (glows.length === 2 && glows[glowLayer].getAttribute('src') !== src) {
            glowLayer = 1 - glowLayer;
            glows[glowLayer].src = src;
            glows[glowLayer].classList.add('is-on');
            glows[1 - glowLayer].classList.remove('is-on');
        }
        render();
    }

    const next = () => setActive(index + 1);
    const prev = () => setActive(index - 1);

    // ---- buttons ----
    root.querySelector('.cf-next').addEventListener('click', next);
    root.querySelector('.cf-prev').addEventListener('click', prev);
    dots.forEach((d, k) => d.addEventListener('click', () => setActive(k)));

    // ---- autoplay: when the active dot's bar finishes filling, move on ----
    dots.forEach(d => d.querySelector('.cf-fill').addEventListener('animationend', () => {
        if (!root.classList.contains('paused')) next();
    }));
    if (reduceMotion) root.classList.add('no-autoplay', 'paused');
    const pause = () => root.classList.add('paused');
    const resume = () => { if (!reduceMotion && !root.matches(':hover') && !root.contains(document.activeElement)) root.classList.remove('paused'); };
    root.addEventListener('mouseenter', pause);
    root.addEventListener('mouseleave', resume);
    root.addEventListener('focusin', pause);
    root.addEventListener('focusout', () => setTimeout(resume, 0));
    document.addEventListener('visibilitychange', () => document.hidden ? pause() : resume());
    // pause while the full-screen viewer is open
    const viewer = document.getElementById('lightbox');
    if (viewer) new MutationObserver(() => viewer.classList.contains('open') ? pause() : resume())
        .observe(viewer, { attributes: true, attributeFilter: ['class'] });

    // ---- keyboard ----
    root.addEventListener('keydown', e => {
        moved = false;
        if (e.key === 'ArrowRight') { e.preventDefault(); next(); }
        if (e.key === 'ArrowLeft') { e.preventDefault(); prev(); }
    });

    // ---- drag / swipe ----
    let startX = null, startPos = 0, moved = false, pointerId = null;
    stage.addEventListener('pointerdown', e => {
        if (e.button !== 0) return;
        startX = e.clientX; startPos = pos; moved = false; pointerId = e.pointerId;
        pause();
    });
    stage.addEventListener('pointermove', e => {
        if (startX === null || e.pointerId !== pointerId) return;
        const dx = e.clientX - startX;
        if (!moved && Math.abs(dx) > 6) {
            moved = true;
            stage.classList.add('dragging');
            stage.setPointerCapture(pointerId);
        }
        if (moved) {
            const step = slides[0].offsetWidth * parseFloat(getComputedStyle(root).getPropertyValue('--cf-spacing') || .6);
            pos = startPos - dx / step;
            render();
        }
    });
    function endDrag() {
        if (startX === null) return;
        stage.classList.remove('dragging');
        if (moved) setActive(Math.round(pos));
        startX = null;
        if (!stage.matches(':hover')) resume();
    }
    stage.addEventListener('pointerup', endDrag);
    stage.addEventListener('pointercancel', endDrag);

    // ---- clicks: side photo → centre it; centre photo → let the viewer open (main.js) ----
    stage.addEventListener('click', e => {
        const slide = e.target.closest('.cf-slide');
        if (!slide) return;
        if (moved) { e.preventDefault(); e.stopPropagation(); moved = false; return; }   // it was a drag
        const k = slides.indexOf(slide);
        if (k !== index) { e.preventDefault(); e.stopPropagation(); setActive(k); }
    }, true);   // "true" = runs before main.js's viewer click handler

    // keep the viewer's previous/next order starting from the clicked photo
    setActive(0);
    if (!reduceMotion && !root.matches(':hover')) root.classList.remove('paused');
});
