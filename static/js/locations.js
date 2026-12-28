// Locations page — "Atlas"
//   • shades states by photo count and adds a pin with the number
//   • hover a state (or a card in the panel) → both light up; a card fans out 3 of its photos
//   • click a state → the map zooms in and the panel shows its photos (no page reload;
//     the address bar updates to ?state=… so Back/Forward and sharing work)
//   • category chips filter the photos; photos open in the full-screen viewer (main.js)
// Look: static/css/locations.css   ·   Data: locations() in routes_public.py
document.addEventListener('DOMContentLoaded', () => {
    const atlas = document.getElementById('atlas');
    if (!atlas) return;
    const svg = document.getElementById('india-map');
    const mapBox = document.getElementById('atlasMap');
    const panel = document.getElementById('atlasPanel');
    const hover = document.getElementById('atlasHover');
    const summary = JSON.parse(atlas.dataset.summary || '{}');
    const baseUrl = atlas.dataset.url;
    const reduceMotion = window.matchMedia('(prefers-reduced-motion: reduce)').matches;
    const NS = 'http://www.w3.org/2000/svg';
    const FULL_VIEW = svg.getAttribute('viewBox').split(/[ ,]+/).map(Number);
    const paths = Array.from(svg.querySelectorAll('path[data-state]'));
    const pathsOf = st => paths.filter(p => p.dataset.state === st);

    // ---------- shading + pins ----------
    const max = Math.max(1, ...Object.values(summary).map(s => s.count));
    const heatClass = n => n / max > .66 ? 'heat-3' : n / max > .33 ? 'heat-2' : 'heat-1';

    function bbox(st) {
        let b = null;
        pathsOf(st).forEach(p => {
            const r = p.getBBox();
            b = b ? { x1: Math.min(b.x1, r.x), y1: Math.min(b.y1, r.y), x2: Math.max(b.x2, r.x + r.width), y2: Math.max(b.y2, r.y + r.height) }
                  : { x1: r.x, y1: r.y, x2: r.x + r.width, y2: r.y + r.height };
        });
        return b && { x: b.x1, y: b.y1, w: b.x2 - b.x1, h: b.y2 - b.y1, cx: (b.x1 + b.x2) / 2, cy: (b.y1 + b.y2) / 2 };
    }

    Object.entries(summary).forEach(([st, info]) => {
        pathsOf(st).forEach(p => p.classList.add(heatClass(info.count)));
        const b = bbox(st);
        if (!b) return;
        const g = document.createElementNS(NS, 'g');
        g.setAttribute('class', 'atlas-pin');
        g.dataset.state = st;
        g.dataset.cx = b.cx; g.dataset.cy = b.cy;
        g.innerHTML = `<circle class="pin-pulse" cx="${b.cx}" cy="${b.cy}" r="14"/>` +
                      `<circle class="pin-core" cx="${b.cx}" cy="${b.cy}" r="14"/>` +
                      `<text x="${b.cx}" y="${b.cy}">${info.count}</text>`;
        svg.appendChild(g);
    });

    // ---------- smooth zoom (animates the map's viewBox) ----------
    // pins are shrunk by the zoom amount so they stay the same size on screen
    const pins = Array.from(svg.querySelectorAll('.atlas-pin'));
    function setViewBox(vb) {
        svg.setAttribute('viewBox', vb.join(' '));
        const k = vb[2] / FULL_VIEW[2];
        pins.forEach(g => {
            const cx = +g.dataset.cx, cy = +g.dataset.cy;
            g.setAttribute('transform', `translate(${cx} ${cy}) scale(${k}) translate(${-cx} ${-cy})`);
        });
    }
    let zoomAnim = 0;
    function zoomTo(box, instant) {
        const from = svg.getAttribute('viewBox').split(/[ ,]+/).map(Number);
        if (instant || reduceMotion) { setViewBox(box); return; }
        const id = ++zoomAnim, t0 = performance.now(), ms = 700;   // ✏️ zoom speed (ms)
        (function step(t) {
            if (id !== zoomAnim) return;
            const k = Math.min(1, (t - t0) / ms), e = 1 - Math.pow(1 - k, 3);
            setViewBox(from.map((v, i) => v + (box[i] - v) * e));
            if (k < 1) requestAnimationFrame(step);
        })(t0);
    }
    function zoomToState(st, instant) {
        const b = bbox(st);
        if (!b) return;
        const pad = Math.max(b.w, b.h) * .55;                    // ✏️ space around the state when zoomed (bigger = less zoom)
        zoomTo([b.cx - b.w / 2 - pad, b.cy - b.h / 2 - pad, b.w + pad * 2, b.h + pad * 2], instant);
    }

    // ---------- panel views ----------
    const views = Array.from(panel.querySelectorAll('.atlas-view'));
    function showView(name) {
        let view = views.find(v => v.dataset.view === name);
        if (!view) {                                             // a state with no photos
            view = views.find(v => v.dataset.view === 'empty');
            view.querySelector('.atlas-empty-name').textContent = name;
        }
        views.forEach(v => { v.hidden = v !== view; });
        view.style.animation = 'none'; void view.offsetWidth; view.style.animation = '';   // replay the fade-in
        panel.scrollTop = 0;
        if (window.watchImages) window.watchImages(view);
    }

    function select(st, { push = true, instant = false } = {}) {
        hideHover();
        atlas.classList.add('is-zoomed');
        paths.forEach(p => p.classList.toggle('is-selected', p.dataset.state === st));
        zoomToState(st, instant);
        showView(st);
        if (push) history.pushState({ state: st }, '', baseUrl + '?state=' + encodeURIComponent(st));
        // on phones the panel is below the map: bring it into view
        if (!instant && window.innerWidth <= 992) panel.scrollIntoView({ behavior: reduceMotion ? 'auto' : 'smooth', block: 'start' });
    }
    function overview({ push = true } = {}) {
        atlas.classList.remove('is-zoomed');
        paths.forEach(p => p.classList.remove('is-selected'));
        zoomTo(FULL_VIEW);
        showView('overview');
        if (push) history.pushState({ state: '' }, '', baseUrl);
    }
    window.addEventListener('popstate', e => {
        const st = (e.state && e.state.state) || new URLSearchParams(location.search).get('state') || '';
        st ? select(st, { push: false }) : overview({ push: false });
    });

    // ---------- linking map ↔ panel ----------
    function highlight(st, on) {
        paths.forEach(p => p.classList.toggle('is-hl', on && p.dataset.state === st));
        panel.querySelectorAll('.state-card').forEach(c => c.classList.toggle('is-hl', on && c.dataset.state === st));
    }

    // hover card that fans out 3 photos of the state
    function showHover(st, e) {
        const info = summary[st], r = mapBox.getBoundingClientRect();
        hover.style.left = (e.clientX - r.left) + 'px';
        hover.style.top = (e.clientY - r.top) + 'px';
        if (hover.dataset.state !== st) {
            hover.dataset.state = st;
            const fan = info ? `<div class="fan">${info.thumbs.map((src, i, a) => {
                const k = i - (a.length - 1) / 2;
                return `<img src="${src}" alt="" style="transform: translateX(-50%) rotate(${k * 9}deg) translateX(${k * 22}px)">`;
            }).join('')}</div>` : '';
            hover.innerHTML = fan + `<h4></h4><p></p>`;
            hover.querySelector('h4').textContent = st;
            hover.querySelector('p').textContent = info
                ? `${info.count} photo${info.count > 1 ? 's' : ''} — click to open` : 'No photos yet';
        }
        hover.classList.add('is-shown');
    }
    function hideHover() { hover.classList.remove('is-shown'); }

    svg.querySelectorAll('path[data-state], .atlas-pin').forEach(el => {
        const st = el.dataset.state;
        el.addEventListener('click', () => select(st));
        el.addEventListener('mousemove', e => { showHover(st, e); highlight(st, true); });
        el.addEventListener('mouseleave', () => { hideHover(); highlight(st, false); });
    });
    // keyboard: states with photos can be reached with Tab and opened with Enter
    Object.keys(summary).forEach(st => pathsOf(st).forEach((p, i) => {
        if (i) return;
        p.setAttribute('tabindex', '0');
        p.setAttribute('role', 'button');
        p.setAttribute('aria-label', `${st}, ${summary[st].count} photos`);
        p.addEventListener('keydown', e => { if (e.key === 'Enter' || e.key === ' ') { e.preventDefault(); select(st); } });
    }));

    panel.querySelectorAll('.state-card').forEach(card => {
        const st = card.dataset.state;
        card.addEventListener('click', e => { e.preventDefault(); select(st); });
        card.addEventListener('mouseenter', () => highlight(st, true));
        card.addEventListener('mouseleave', () => highlight(st, false));
    });
    panel.querySelectorAll('.atlas-back').forEach(b => b.addEventListener('click', () => overview()));

    // ---------- category chips ----------
    panel.querySelectorAll('.atlas-chips').forEach(group => {
        const thumbs = Array.from(group.parentElement.querySelectorAll('.atlas-thumb'));
        group.querySelectorAll('.atlas-chip').forEach(chip => chip.addEventListener('click', () => {
            group.querySelectorAll('.atlas-chip').forEach(c => c.classList.toggle('is-on', c === chip));
            let i = 0;
            thumbs.forEach(t => {
                const show = !chip.dataset.cat || t.dataset.cat === chip.dataset.cat;
                t.classList.toggle('is-hidden', !show);
                if (show) { t.style.setProperty('--i', i++); t.style.animation = 'none'; void t.offsetWidth; t.style.animation = ''; }
            });
        }));
    });

    // ---------- opened with ?state=… ----------
    const initial = atlas.dataset.selected;
    if (initial) {
        history.replaceState({ state: initial }, '', location.href);
        select(initial, { push: false, instant: true });
    } else {
        history.replaceState({ state: '' }, '', location.href);
    }
});
