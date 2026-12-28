// Photo galleries (category pages, location pages, categories overview):
//   1. flip cards — tap to flip on phones; click / Enter opens the full-screen viewer
//   2. 3D tilt + light glare that follow the mouse (PC only)
//   3. cards rise in as you scroll to them
//   4. filter chips, sort and slideshow toolbar
// Styles for all of this: static/css/gallery.css
document.addEventListener('DOMContentLoaded', () => {
    const canHover = window.matchMedia('(hover: hover)').matches;
    const reduceMotion = window.matchMedia('(prefers-reduced-motion: reduce)').matches;
    const cards = Array.from(document.querySelectorAll('.photo-card'));
    const viewBtn = card => card.querySelector('[data-lightbox]');

    // ---------- 1. Flip + open ----------
    cards.forEach(card => {
        card.addEventListener('click', e => {
            if (e.target.closest('[data-lightbox]')) return;      // "View full screen" — main.js opens the viewer
            if (canHover) {
                window.Viewer && window.Viewer.open(viewBtn(card));  // PC: the back is already showing → open
            } else {
                const willFlip = !card.classList.contains('flipped');
                cards.forEach(c => c.classList.remove('flipped'));  // only one card flipped at a time
                card.classList.toggle('flipped', willFlip);
            }
        });
        card.addEventListener('keydown', e => {
            if (e.key === 'Enter' || e.key === ' ') { e.preventDefault(); window.Viewer && window.Viewer.open(viewBtn(card)); }
        });
    });
    // tapping outside any card flips them all back
    document.addEventListener('click', e => {
        if (!e.target.closest('.photo-card')) cards.forEach(c => c.classList.remove('flipped'));
    });

    // ---------- 2. Tilt toward the mouse (PC only) ----------
    // ✏️ TILT = how far the card leans, in degrees
    const TILT = 10;
    if (canHover && !reduceMotion) {
        document.querySelectorAll('.photo-card, .category-tile').forEach(el => {
            const mirrored = el.classList.contains('photo-card');   // flip cards show their back (mirror the glare)
            el.addEventListener('pointermove', e => {
                const r = el.getBoundingClientRect();
                const px = (e.clientX - r.left) / r.width, py = (e.clientY - r.top) / r.height;
                el.style.setProperty('--ry', ((px - .5) * TILT).toFixed(2) + 'deg');
                el.style.setProperty('--rx', ((.5 - py) * TILT).toFixed(2) + 'deg');
                el.style.setProperty('--gx', ((mirrored ? 1 - px : px) * 100).toFixed(1) + '%');
                el.style.setProperty('--gy', (py * 100).toFixed(1) + '%');
            });
            el.addEventListener('pointerleave', () => {
                el.style.setProperty('--rx', '0deg');
                el.style.setProperty('--ry', '0deg');
            });
        });
    }

    // ---------- 3. Rise in on scroll ----------
    if (!reduceMotion && 'IntersectionObserver' in window) {
        let batch = 0, batchTimer = null;
        const io = new IntersectionObserver(entries => {
            entries.forEach(entry => {
                if (!entry.isIntersecting) return;
                const card = entry.target;
                card.style.transitionDelay = Math.min(batch++, 6) * 70 + 'ms';   // small stagger
                card.classList.add('is-in');
                io.unobserve(card);
                setTimeout(() => { card.style.transitionDelay = ''; }, 1200);
            });
            clearTimeout(batchTimer);
            batchTimer = setTimeout(() => { batch = 0; }, 150);
        }, { rootMargin: '0px 0px -8% 0px' });
        cards.forEach(c => { c.classList.add('will-reveal'); io.observe(c); });
    }

    // ---------- 4. Toolbar: filter, sort, slideshow ----------
    document.querySelectorAll('.gallery-toolbar').forEach(bar => {
        const grid = bar.nextElementSibling;
        if (!grid || !grid.classList.contains('photo-grid')) return;
        const field = bar.dataset.filterBy;            // "state" or "category"
        const chips = Array.from(bar.querySelectorAll('.filter-chip'));
        const sortSel = bar.querySelector('select');
        const gridCards = Array.from(grid.querySelectorAll('.photo-card'));
        let filterValue = '';

        function apply() {
            gridCards.forEach(c => {
                c.classList.add('is-in');
                c.classList.toggle('is-hidden', !!filterValue && c.dataset[field] !== filterValue);
            });
            const dir = sortSel.value === 'oldest' ? 1 : -1;
            gridCards.slice().sort((a, b) => {
                const da = a.dataset.date, db = b.dataset.date;
                if (da && db && da !== db) return dir * da.localeCompare(db);
                if (!da !== !db) return da ? -1 : 1;          // photos without a date go last
                return dir * (a.dataset.id - b.dataset.id);
            }).forEach(c => grid.appendChild(c));
        }

        // Smoothly slide cards to their new places (browsers that support View Transitions)
        function animate(change) {
            if (!document.startViewTransition || reduceMotion) { change(); return; }
            gridCards.forEach(c => { c.style.viewTransitionName = 'photo-' + c.dataset.id; });
            const t = document.startViewTransition(change);
            t.finished.finally(() => gridCards.forEach(c => { c.style.viewTransitionName = ''; }));
        }

        chips.forEach(chip => chip.addEventListener('click', () => {
            filterValue = chip.dataset.value;
            chips.forEach(c => { c.classList.toggle('is-on', c === chip); c.setAttribute('aria-pressed', c === chip); });
            animate(apply);
        }));
        sortSel.addEventListener('change', () => animate(apply));

        bar.querySelector('.slideshow-btn').addEventListener('click', () => {
            const first = grid.querySelector('.photo-card:not(.is-hidden)');   // first photo in the current order
            if (first && window.Viewer) window.Viewer.open(viewBtn(first), { autoplay: true });
        });
    });
});
