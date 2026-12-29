// Shared behaviour for every page:
//   1. photos fade in when loaded
//   2. full-screen photo viewer (previous/next, swipe, keyboard)
//   3. pop-up messages fade away
//   4. "Are you sure?" before deleting

// ---------- 1. Fade photos in once they've downloaded ----------
function markLoaded(img) { img.classList.add('is-loaded'); }
function watchImages(root) {
    (root || document).querySelectorAll('img.fade-img:not(.is-loaded)').forEach(img => {
        if (img.complete && img.naturalWidth) markLoaded(img);
        else {
            img.addEventListener('load', () => markLoaded(img), { once: true });
            img.addEventListener('error', () => markLoaded(img), { once: true });
        }
    });
}
document.addEventListener('DOMContentLoaded', () => watchImages());


// ---------- 2. Full-screen photo viewer ----------
// Also usable from other scripts: Viewer.open(element, { autoplay: true }) starts a slideshow.
// Any element with data-lightbox opens it. Photos in the same [data-gallery]
// container (or the whole page if there isn't one) become previous/next.
window.Viewer = (() => {
    const box = document.getElementById('lightbox');
    if (!box) return null;
    const img = box.querySelector('#lb-img');
    const $ = id => box.querySelector(id);
    let items = [], index = 0, lastFocus = null, playing = false;
    const playBtn = box.querySelector('.lb-play');
    const progress = box.querySelector('.lb-progress');

    // ---- slideshow: the thin bar fills up, then the next photo shows ----
    function restartProgress() {
        progress.classList.remove('run');
        if (playing) { void progress.offsetWidth; progress.classList.add('run'); }
    }
    function setPlaying(on) {
        playing = on && items.length > 1;
        box.classList.toggle('playing', playing);
        playBtn.querySelector('.material-icons').textContent = playing ? 'pause' : 'play_arrow';
        playBtn.setAttribute('aria-label', playing ? 'Pause slideshow' : 'Play slideshow');
        restartProgress();
    }
    progress.addEventListener('animationend', () => { if (playing) show(index + 1, 1); });
    playBtn.addEventListener('click', e => { e.stopPropagation(); setPlaying(!playing); });

    function read(el) {
        let meta = [];
        try { meta = JSON.parse(el.dataset.meta || '[]'); } catch (e) { /* ignore */ }
        return { full: el.dataset.full, thumb: el.dataset.thumb, title: el.dataset.title || '', place: el.dataset.place || '', meta,
                 id: el.dataset.photoId, likes: +el.dataset.likes || 0, comments: +el.dataset.comments || 0 };
    }

    function show(i, direction) {
        index = (i + items.length) % items.length;
        const it = items[index];

        // slide the old photo out a little, then bring the new one in
        img.classList.remove('ready');
        if (direction) img.classList.add(direction > 0 ? 'slide-left' : 'slide-right');

        const swap = () => {
            img.classList.remove('slide-left', 'slide-right');
            img.src = it.thumb;                 // small version shows instantly…
            img.alt = it.title;
            requestAnimationFrame(() => img.classList.add('ready'));
            const big = new Image();            // …then the large version replaces it
            big.onload = () => { if (items[index] === it) img.src = it.full; };
            big.src = it.full;
        };
        direction ? setTimeout(swap, 160) : swap();

        $('#lb-title').textContent = it.title;
        $('#lb-place').textContent = it.place;
        $('#lb-meta').innerHTML = '';
        it.meta.forEach(m => {
            const li = document.createElement('li');
            li.className = 'chip'; li.textContent = m;
            $('#lb-meta').appendChild(li);
        });
        $('#lb-count').textContent = `${index + 1} / ${items.length}`;
        restartProgress();
        // tell static/js/social.js which photo is showing (likes + comments)
        box.dispatchEvent(new CustomEvent('viewer:show', { detail: it }));

        // download the neighbours in the background so next/previous is instant
        [index + 1, index - 1].forEach(n => { const p = items[(n + items.length) % items.length]; if (p) new Image().src = p.full; });
    }

    function open(trigger, options) {
        if (!trigger) return;
        const group = trigger.closest('[data-gallery]') || document;
        // photos hidden by a filter are skipped; order = order on the page
        const els = Array.from(group.querySelectorAll('[data-lightbox]')).filter(el => !el.closest('.is-hidden'));
        items = els.map(read);
        const start = Math.max(0, els.indexOf(trigger));
        lastFocus = document.activeElement;
        box.classList.toggle('single', items.length < 2);
        box.classList.remove('chrome-hidden');
        box.classList.add('open');
        box.setAttribute('aria-hidden', 'false');
        document.body.classList.add('no-scroll');
        show(start, 0);
        setPlaying(!!(options && options.autoplay));
        box.querySelector('.lb-close').focus({ preventScroll: true });
    }

    function close() {
        setPlaying(false);
        box.classList.remove('open');
        box.setAttribute('aria-hidden', 'true');
        document.body.classList.remove('no-scroll');
        img.classList.remove('ready');
        box.dispatchEvent(new CustomEvent('viewer:close'));
        if (lastFocus) lastFocus.focus({ preventScroll: true });
    }

    // buttons
    box.querySelector('.lb-close').addEventListener('click', close);
    box.querySelector('.lb-prev').addEventListener('click', e => { e.stopPropagation(); show(index - 1, -1); });
    box.querySelector('.lb-next').addEventListener('click', e => { e.stopPropagation(); show(index + 1, 1); });
    // click the dark area = close · click the photo = hide/show the controls
    box.querySelector('.lb-stage').addEventListener('click', e => {
        if (e.target === img) box.classList.toggle('chrome-hidden');
        else close();
    });
    // keyboard
    document.addEventListener('keydown', e => {
        if (!box.classList.contains('open')) return;
        if (e.target.closest && e.target.closest('input, textarea')) return;   // typing a comment
        if (e.key === 'Escape') close();
        if (e.key === 'ArrowRight') show(index + 1, 1);
        if (e.key === 'ArrowLeft') show(index - 1, -1);
        if (e.key === ' ') { e.preventDefault(); setPlaying(!playing); }   // space = play/pause slideshow
    });
    // swipe left/right = next/previous · swipe down = close
    let sx = null, sy = null;
    box.addEventListener('touchstart', e => {
        if (e.target.closest('.lb-comments')) { sx = null; return; }   // scrolling the comments isn't a swipe
        sx = e.touches[0].clientX; sy = e.touches[0].clientY;
    }, { passive: true });
    box.addEventListener('touchend', e => {
        if (sx === null) return;
        const dx = e.changedTouches[0].clientX - sx, dy = e.changedTouches[0].clientY - sy;
        if (Math.abs(dx) > 50 && Math.abs(dx) > Math.abs(dy)) show(index + (dx < 0 ? 1 : -1), dx < 0 ? 1 : -1);
        else if (dy > 90 && Math.abs(dy) > Math.abs(dx)) close();
        sx = sy = null;
    });

    // open from anywhere on the page
    document.addEventListener('click', e => {
        const trigger = e.target.closest('[data-lightbox]');
        if (trigger && !box.contains(trigger)) { e.preventDefault(); open(trigger); }
    });

    return { open, close };
})();


// ---------- 3. Pop-up messages fade away ----------
setTimeout(() => {
    document.querySelectorAll('.flash').forEach(f => {
        f.style.transition = 'opacity .5s, transform .5s';
        f.style.opacity = '0';
        f.style.transform = 'translateY(-8px)';
        setTimeout(() => f.remove(), 600);
    });
}, 5000);   // ✏️ how long pop-up messages stay (ms)


// ---------- 4. Ask before deleting ----------
document.addEventListener('submit', e => {
    const msg = e.target.dataset.confirm;
    if (msg && !confirm(msg)) e.preventDefault();
});


// ---------- Admin counters count up from 0 when the hub opens ----------
document.addEventListener('DOMContentLoaded', () => {
    if (window.matchMedia('(prefers-reduced-motion: reduce)').matches) return;
    document.querySelectorAll('.counter-value[data-count]').forEach(el => {
        const target = parseInt(el.dataset.count, 10) || 0;
        if (!target) return;
        const t0 = performance.now(), dur = 900;
        (function step(t) {
            const k = Math.min(1, (t - t0) / dur), eased = 1 - Math.pow(1 - k, 3);
            el.textContent = Math.round(target * eased).toLocaleString('en-IN');
            if (k < 1) requestAnimationFrame(step);
        })(t0);
    });
});


// ---------- Admin tables become cards on phones ----------
// Each cell gets its column name (data-label) so static/css/admin.css can show "CATEGORY  Wildlife"
// on small screens instead of a squashed table.
document.querySelectorAll('table.stack-table').forEach(table => {
    const heads = Array.from(table.querySelectorAll('thead th')).map(th => th.textContent.trim());
    table.querySelectorAll('tbody tr').forEach(tr => {
        Array.from(tr.children).forEach((td, i) => {
            if (!td.hasAttribute('data-label')) td.setAttribute('data-label', td.colSpan > 1 ? '' : (heads[i] || ''));
        });
    });
});


// ---------- 5. Share a link (phone: the share sheet · computer: copy to clipboard) ----------
window.xkShare = (url, title, btn) => {
    const note = text => {
        let t = document.querySelector('.xk-toast');
        if (!t) { t = document.createElement('div'); t.className = 'xk-toast'; t.setAttribute('role', 'status'); document.body.appendChild(t); }
        t.textContent = text;
        t.classList.add('is-shown');
        clearTimeout(t._h);
        t._h = setTimeout(() => t.classList.remove('is-shown'), 2400);
    };
    const copy = () => {
        const done = () => note('Link copied — paste it anywhere to share');
        if (navigator.clipboard && window.isSecureContext) navigator.clipboard.writeText(url).then(done, () => window.prompt('Copy this link:', url));
        else window.prompt('Copy this link:', url);
    };
    if (navigator.share && matchMedia('(pointer: coarse)').matches) {
        navigator.share({ title: title || document.title, url }).catch(err => { if (err && err.name !== 'AbortError') copy(); });
    } else copy();
};
document.addEventListener('click', e => {
    const b = e.target.closest('[data-share-url]');
    if (b) window.xkShare(b.dataset.shareUrl, b.dataset.shareTitle, b);
});
