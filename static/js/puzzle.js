// Photo puzzle
//   Setup: pick a photo + size (the preview shows how it will be cut).
//   Game:  the photo appears whole → "Shuffle & play" scatters the pieces →
//          drag a piece onto another (or tap two pieces) to swap them.
//          Pieces glow when they land in the right place.
//          Hold "Peek" to see the finished photo.
//   Win:   gaps close, light sweep, confetti, stars + personal best (saved in this browser).
//   Leaderboard: the server deals the shuffle (/puzzle/start); on solving, the list of swaps goes
//          back (/puzzle/finish), the server checks it, scores it and sends the updated leaderboard.
//          If the server can't be reached the game still works, it just isn't scored.
// Look: static/css/puzzle.css
document.addEventListener('DOMContentLoaded', () => {
    const root = document.getElementById('puzzle');
    if (!root) return;
    const $ = id => document.getElementById(id);
    const reduceMotion = window.matchMedia('(prefers-reduced-motion: reduce)').matches;

    // ✏️ GAP between pieces while playing (px). 0 = no gaps.
    const GAP = 3;

    // ---------------- state ----------------
    let photo = null;        // { id, src, thumb, title }
    let n = 3;               // pieces per side
    let pieces = [];         // DOM elements, index = piece number (its correct slot)
    let slotOf = [];         // slotOf[piece] = slot it currently sits in
    let pieceAt = [];        // pieceAt[slot] = piece sitting there
    let W = 0, H = 0;        // board size in px
    let gap = GAP;
    let playing = false, moves = 0, seconds = 0, timer = null, minSwaps = 0;
    let picked = null;       // piece selected by tapping
    let swaps = [];          // every swap [slotA, slotB] — sent to the server to check the solve
    let gameToken = null;    // id of this game on the server
    let ranked = false;      // true when the server dealt this game, so it can be scored
    let starting = false;

    // ---- talking to the server (leaderboard) ----
    const lb = $('leaderboard');
    const csrfToken = (document.querySelector('meta[name="csrf-token"]') || {}).content || '';
    function api(url, body) {
        return fetch(url, {
            method: 'POST', credentials: 'same-origin',
            headers: { 'Content-Type': 'application/json', 'X-CSRFToken': csrfToken },
            body: JSON.stringify(body)
        }).then(r => r.json().catch(() => ({})).then(data => ({ status: r.status, data })));
    }

    // ================= 1. SETUP =================
    const options = Array.from(root.querySelectorAll('.pz-option'));
    const sizes = Array.from(root.querySelectorAll('.pz-size'));
    const ambient = $('pz-ambient-img');

    function selectPhoto(btn) {
        options.forEach(o => { o.classList.toggle('is-selected', o === btn); o.setAttribute('aria-checked', o === btn); });
        photo = { id: btn.dataset.id, src: btn.dataset.src, thumb: btn.dataset.thumb, title: btn.dataset.title };
        $('pz-preview-img').src = photo.thumb;
        $('pz-preview-title').textContent = photo.title;
        // cross-fade the background glow
        ambient.classList.add('is-fading');
        setTimeout(() => { ambient.src = photo.thumb; ambient.classList.remove('is-fading'); }, 250);
        new Image().src = photo.src;             // start downloading the big version now
        showBest();
    }
    function selectSize(btn) {
        sizes.forEach(s => { s.classList.toggle('is-selected', s === btn); s.setAttribute('aria-checked', s === btn); });
        n = parseInt(btn.dataset.n, 10);
        $('pz-preview-frame').style.setProperty('--n', n);
        showBest();
    }
    options.forEach(o => o.addEventListener('click', () => selectPhoto(o)));
    sizes.forEach(s => s.addEventListener('click', () => selectSize(s)));

    // personal best, saved in this browser only
    const bestKey = () => `xkelet0n-puzzle-${photo.id}-${n}`;
    function readBest() { try { return JSON.parse(localStorage.getItem(bestKey())); } catch (e) { return null; } }
    function saveBest(b) { try { localStorage.setItem(bestKey(), JSON.stringify(b)); } catch (e) { /* storage blocked */ } }
    function showBest() {
        const b = readBest(), el = $('pz-best');
        el.hidden = !b;
        if (b) el.innerHTML = `<span class="material-icons">emoji_events</span>Your best: ${b.moves} moves in ${fmt(b.seconds)}`;
    }

    $('pz-start').addEventListener('click', () => {
        $('setup').hidden = true;
        $('game').hidden = false;
        buildBoard();
        root.scrollIntoView({ behavior: reduceMotion ? 'auto' : 'smooth', block: 'start' });
    });

    // ================= 2. BOARD =================
    const board = $('pz-board');
    // the "Solved!" card + its dimmed background + confetti live at the top level of the page (see openWin)
    const winCard = $('pz-win'), winBack = document.createElement('div');
    winBack.className = 'pz-win-backdrop'; winBack.hidden = true; winBack.setAttribute('aria-hidden', 'true');
    document.body.append(winBack, winCard, $('pz-confetti'));

    function measure(ratio) {
        // as big as fits: max 680px wide, and leave room for the bar above
        const maxW = Math.min(root.clientWidth, 680);
        const maxH = Math.max(260, window.innerHeight - 260);
        W = Math.floor(Math.min(maxW, maxH * ratio));
        H = Math.floor(W / ratio);
    }

    function buildBoard() {
        clearInterval(timer);
        playing = false; moves = 0; seconds = 0; picked = null; gap = GAP;
        $('pz-moves').textContent = '0';
        $('pz-time').textContent = '00:00';
        $('pz-total').textContent = n * n;
        hideWinNow();
        board.className = 'pz-board is-locked';
        board.innerHTML = '';
        $('pz-intro').classList.remove('is-gone');
        setTools(false);

        const img = new Image();
        img.onload = () => {
            measure(img.naturalWidth / img.naturalHeight);
            board.style.width = W + 'px';
            board.style.height = H + 'px';

            const peek = document.createElement('img');
            peek.className = 'pz-peek-img'; peek.src = photo.src; peek.alt = '';
            board.appendChild(peek);

            pieces = []; slotOf = []; pieceAt = [];
            for (let p = 0; p < n * n; p++) {
                const el = document.createElement('div');
                el.className = 'pz-piece';
                el.tabIndex = -1;
                el.setAttribute('role', 'button');
                el.dataset.piece = p;
                el.style.backgroundImage = `url('${photo.src}')`;
                board.appendChild(el);
                pieces.push(el);
                slotOf[p] = p; pieceAt[p] = p;
            }
            gap = 0;                 // starts as the whole photo
            layout(true);
            $('pz-placed').textContent = '0';          // the count starts once the pieces are shuffled
            $('pz-bar-fill').style.width = '0%';
        };
        img.src = photo.src;
    }

    // put every piece where it belongs on screen
    function layout(instant) {
        const tw = W / n, th = H / n;
        pieces.forEach((el, p) => {
            const s = slotOf[p];
            const pr = Math.floor(p / n), pc = p % n;         // which part of the photo this piece shows
            const sr = Math.floor(s / n), sc = s % n;         // where it sits now
            if (instant) el.style.transition = 'none';
            el.style.width = (tw - gap) + 'px';
            el.style.height = (th - gap) + 'px';
            el.style.backgroundSize = `${W}px ${H}px`;
            el.style.backgroundPosition = `${-(pc * tw + gap / 2)}px ${-(pr * th + gap / 2)}px`;
            el.style.transform = `translate(${sc * tw + gap / 2}px, ${sr * th + gap / 2}px)`;
            if (instant) { void el.offsetWidth; el.style.transition = ''; }
        });
    }

    // use the server's shuffled order, or (offline) make a random one that isn't already (nearly) solved
    function shuffle(serverOrder) {
        const total = n * n;
        let order = serverOrder;
        if (!order) do {
            order = [...Array(total).keys()];
            for (let i = total - 1; i > 0; i--) {
                const j = Math.floor(Math.random() * (i + 1));
                [order[i], order[j]] = [order[j], order[i]];
            }
        } while (order.filter((v, i) => v === i).length > Math.max(1, Math.floor(total / 8)));
        else order = order.slice();
        order.forEach((piece, slot) => { pieceAt[slot] = piece; slotOf[piece] = slot; });
        minSwaps = fewestSwaps();
    }
    // the fewest swaps that could solve it (= pieces − cycles)
    function fewestSwaps() {
        const seen = new Array(n * n).fill(false);
        let cycles = 0;
        for (let i = 0; i < n * n; i++) {
            if (seen[i]) continue;
            cycles++;
            for (let j = i; !seen[j]; j = pieceAt[j]) seen[j] = true;
        }
        return n * n - cycles;
    }

    async function start() {
        if (starting) return;
        starting = true;
        $('pz-go').disabled = true;
        let order = null;
        gameToken = null;
        try {
            const { status, data } = await api(lb.dataset.start, { photo_id: +photo.id, n });
            if (status === 401) { location.reload(); return; }      // logged out (inactivity)
            if (data.ok) { order = data.order; gameToken = data.token; }
        } catch (e) { /* offline → unscored game */ }
        starting = false;
        $('pz-go').disabled = false;
        ranked = !!order;
        swaps = [];
        $('pz-unranked').hidden = ranked;

        $('pz-intro').classList.add('is-gone');
        board.classList.remove('is-solved', 'is-locked');
        gap = GAP;
        shuffle(order);
        // pieces fly to their shuffled spots one after another
        pieces.forEach(el => { el.style.transitionDelay = reduceMotion ? '0ms' : Math.floor(Math.random() * 350) + 'ms'; });
        layout(false);
        setTimeout(() => pieces.forEach(el => { el.style.transitionDelay = ''; el.tabIndex = 0; }), 1000);
        moves = 0; seconds = 0;
        $('pz-moves').textContent = '0';
        $('pz-time').textContent = '00:00';
        playing = true;
        setTools(true);
        updatePlaced(false);
        clearInterval(timer);
        timer = setInterval(() => { seconds++; $('pz-time').textContent = fmt(seconds); }, 1000);
    }
    $('pz-go').addEventListener('click', start);
    $('pz-reshuffle').addEventListener('click', () => { picked = null; start(); });

    function setTools(on) {
        $('pz-peek').disabled = !on;
        $('pz-reshuffle').disabled = !on;
    }

    // ================= 3. MOVING PIECES =================
    function swapSlots(a, b) {
        if (a === b) return;
        const pa = pieceAt[a], pb = pieceAt[b];
        pieceAt[a] = pb; pieceAt[b] = pa;
        swaps.push([a, b]);
        slotOf[pa] = b; slotOf[pb] = a;
        layout(false);
        moves++;
        $('pz-moves').textContent = moves;
        [pa, pb].forEach(p => {
            if (slotOf[p] === p) {                // landed in the right place → glow
                pieces[p].classList.remove('just-placed'); void pieces[p].offsetWidth;
                pieces[p].classList.add('just-placed');
            }
        });
        updatePlaced(true);
    }

    function updatePlaced(checkWin) {
        const placed = pieceAt.filter((p, s) => p === s).length;
        $('pz-placed').textContent = placed;
        $('pz-bar-fill').style.width = (placed / (n * n) * 100) + '%';
        if (checkWin && playing && placed === n * n) win();
    }

    function slotFromPoint(x, y) {
        const r = board.getBoundingClientRect();
        const c = Math.floor((x - r.left) / (r.width / n)), rr = Math.floor((y - r.top) / (r.height / n));
        return (c < 0 || rr < 0 || c >= n || rr >= n) ? -1 : rr * n + c;
    }

    // drag (mouse + touch) and tap-to-swap
    let drag = null;
    board.addEventListener('pointerdown', e => {
        const el = e.target.closest('.pz-piece');
        if (!el || !playing) return;
        e.preventDefault();
        drag = { el, piece: +el.dataset.piece, x: e.clientX, y: e.clientY, moved: false, target: -1, id: e.pointerId };
        el.setPointerCapture(e.pointerId);
    });
    board.addEventListener('pointermove', e => {
        if (!drag || e.pointerId !== drag.id) return;
        const dx = e.clientX - drag.x, dy = e.clientY - drag.y;
        if (!drag.moved && Math.hypot(dx, dy) < 6) return;
        if (!drag.moved) { drag.moved = true; drag.el.classList.add('is-dragging'); clearPick(); }
        const tw = W / n, th = H / n, s = slotOf[drag.piece];
        drag.el.style.transform = `translate(${(s % n) * tw + gap / 2 + dx}px, ${Math.floor(s / n) * th + gap / 2 + dy}px) scale(1.06)`;
        // highlight the piece we're over
        const t = slotFromPoint(e.clientX, e.clientY);
        if (t !== drag.target) {
            if (drag.target >= 0) pieces[pieceAt[drag.target]].classList.remove('is-target');
            drag.target = t;
            if (t >= 0 && t !== s) pieces[pieceAt[t]].classList.add('is-target');
        }
    });
    function endDrag(e) {
        if (!drag || e.pointerId !== drag.id) return;
        const d = drag; drag = null;
        d.el.classList.remove('is-dragging');
        pieces.forEach(p => p.classList.remove('is-target'));
        if (d.moved) {
            const t = slotFromPoint(e.clientX, e.clientY);
            if (t >= 0 && t !== slotOf[d.piece]) swapSlots(slotOf[d.piece], t);
            else layout(false);                       // dropped outside → glide back
        } else {
            tap(d.el);
        }
    }
    board.addEventListener('pointerup', endDrag);
    board.addEventListener('pointercancel', endDrag);

    function tap(el) {
        if (!playing) return;
        if (!picked) { picked = el; el.classList.add('is-picked'); return; }
        const a = slotOf[+picked.dataset.piece], b = slotOf[+el.dataset.piece];
        clearPick();
        if (a !== b) swapSlots(a, b);
    }
    function clearPick() { if (picked) picked.classList.remove('is-picked'); picked = null; }

    // keyboard: Tab to a piece, Enter/Space to pick it, then Enter/Space on another to swap
    board.addEventListener('keydown', e => {
        const el = e.target.closest('.pz-piece');
        if (el && (e.key === 'Enter' || e.key === ' ')) { e.preventDefault(); tap(el); }
    });

    // ---- peek: hold the button (or the P key) to see the finished photo ----
    const peekBtn = $('pz-peek');
    const peekOn = () => { if (playing) { board.classList.add('is-peeking'); peekBtn.classList.add('is-held'); } };
    const peekOff = () => { board.classList.remove('is-peeking'); peekBtn.classList.remove('is-held'); };
    peekBtn.addEventListener('pointerdown', e => { e.preventDefault(); peekOn(); });
    ['pointerup', 'pointerleave', 'pointercancel'].forEach(t => peekBtn.addEventListener(t, peekOff));
    document.addEventListener('keydown', e => { if ((e.key === 'p' || e.key === 'P') && !e.repeat) peekOn(); });
    document.addEventListener('keyup', e => { if (e.key === 'p' || e.key === 'P') peekOff(); });

    // ================= 4. WIN =================
    function win() {
        playing = false;
        clearInterval(timer);
        clearPick();
        setTools(false);
        board.classList.add('is-locked');
        pieces.forEach(el => { el.tabIndex = -1; });
        // close the gaps → the photo becomes whole again
        setTimeout(() => { gap = 0; layout(false); board.classList.add('is-solved'); }, 350);

        const stars = moves <= minSwaps ? 3 : moves <= Math.ceil(minSwaps * 1.5) ? 2 : 1;
        $('pz-stars').innerHTML = [1, 2, 3].map(i => `<span class="material-icons${i <= stars ? ' is-earned' : ''}">star</span>`).join('');
        $('pz-win-stats').textContent = `${moves} moves in ${fmt(seconds)}`;

        const best = readBest();
        const isBest = !best || moves < best.moves || (moves === best.moves && seconds < best.seconds);
        if (isBest) saveBest({ moves, seconds });
        $('pz-win-note').textContent = (moves <= minSwaps ? 'Perfect — the fewest moves possible. ' : `Fewest possible: ${minSwaps} moves. `) +
            (isBest && best ? 'New personal best!' : isBest ? '' : `Your best: ${best.moves} moves in ${fmt(best.seconds)}.`);

        submitScore();

        setTimeout(() => {
            confetti();
            openWin();
            $('pz-again').focus({ preventScroll: true });
        }, 1500);
    }
    // send the solved game to the server; show the score and refresh the leaderboard
    function submitScore() {
        const out = $('pz-win-score');
        out.hidden = false;
        out.classList.remove('is-best');
        if (!ranked) { out.textContent = 'Not scored: the server couldn’t be reached.'; return; }
        out.textContent = 'Scoring…';
        api(lb.dataset.finish, { token: gameToken, swaps })
            .then(({ status, data }) => {
                if (status === 401) { out.textContent = 'You were logged out, so this game wasn’t scored.'; return; }
                if (!data.ok) { out.textContent = 'This game couldn’t be scored.'; return; }
                if (data.guest) {           // not logged in: show the score and how to keep it
                    out.innerHTML = `<b>${data.score}</b> points · <span class="pz-guest-note">Not saved yet: ` +
                        `<a href="${data.login_url}">log in</a> or <a href="${data.register_url}">create a free account</a> ` +
                        `in the next ${data.minutes} minutes to put it on the leaderboard.</span>`;
                    return;
                }
                const rank = data.rank ? ` · Rank #${data.rank}` : '';
                const note = data.first_game ? ' · You’re on the leaderboard!'
                    : data.new_best ? ' · New best score!' : ` · Your best: ${data.best}`;
                out.innerHTML = `<b>${data.score}</b> points${rank}${note}`;
                out.classList.toggle('is-best', data.new_best);
                lb.innerHTML = data.html;
                const mine = lb.querySelector('.lb-row.is-me');
                if (mine) mine.classList.add('is-updated');
            })
            .catch(() => { out.textContent = 'This game couldn’t be scored (connection problem).'; });
    }

    // "How scoring works" (the leaderboard is re-drawn after each game, so listen on the section)
    lb.addEventListener('click', e => {
        const btn = e.target.closest('.lb-info');
        if (!btn) return;
        const rules = $('lb-rules'), open = rules.hidden;
        rules.hidden = !open;
        btn.setAttribute('aria-expanded', open);
    });

    // ---- the "Solved!" pop-up ----
    // The card, its dimmed background and the confetti are moved to the top level of the page, so no box
    // on the page (like the leaderboard) can ever be drawn over them — on iPhone Safari too. While the card
    // is open the page behind it can't scroll.
    function openWin() {
        winBack.hidden = false; winCard.hidden = false;
        document.body.classList.add('no-scroll');
        requestAnimationFrame(() => { winBack.classList.add('is-shown'); winCard.classList.add('is-shown'); });
    }
    function hideWinNow() {
        winCard.classList.remove('is-shown'); winBack.classList.remove('is-shown');
        winCard.hidden = true; winBack.hidden = true;
        document.body.classList.remove('no-scroll');
    }
    function closeWin() {
        winCard.classList.remove('is-shown'); winBack.classList.remove('is-shown');
        document.body.classList.remove('no-scroll');
        setTimeout(() => { if (!winCard.classList.contains('is-shown')) { winCard.hidden = true; winBack.hidden = true; } }, 400);
    }
    $('pz-again').addEventListener('click', () => { closeWin(); board.classList.remove('is-solved'); start(); });
    function backToSetup() {
        clearInterval(timer); playing = false; closeWin();
        $('game').hidden = true; $('setup').hidden = false; showBest();
    }
    $('pz-new').addEventListener('click', backToSetup);
    $('pz-quit').addEventListener('click', backToSetup);

    // a small burst of confetti in the site's colours
    function confetti() {
        if (reduceMotion) return;
        const cv = $('pz-confetti'), ctx = cv.getContext('2d');
        const dpr = window.devicePixelRatio || 1;
        cv.width = innerWidth * dpr; cv.height = innerHeight * dpr; ctx.scale(dpr, dpr);
        const colors = ['#b5a499', '#2d2a28', '#c9a227', '#ffffff', '#004a8d'];   // ✏️ confetti colours
        const bits = Array.from({ length: 150 }, () => ({
            x: innerWidth / 2 + (Math.random() - .5) * 200, y: innerHeight * .45,
            vx: (Math.random() - .5) * 14, vy: -Math.random() * 14 - 4,
            w: 6 + Math.random() * 6, h: 3 + Math.random() * 4,
            r: Math.random() * Math.PI, vr: (Math.random() - .5) * .3,
            c: colors[Math.floor(Math.random() * colors.length)]
        }));
        const startT = performance.now();
        (function frame(t) {
            const age = t - startT;
            ctx.clearRect(0, 0, innerWidth, innerHeight);
            bits.forEach(b => {
                b.vy += .35; b.vx *= .99; b.x += b.vx; b.y += b.vy; b.r += b.vr;
                ctx.save(); ctx.translate(b.x, b.y); ctx.rotate(b.r);
                ctx.globalAlpha = Math.max(0, 1 - age / 2600);
                ctx.fillStyle = b.c; ctx.fillRect(-b.w / 2, -b.h / 2, b.w, b.h);
                ctx.restore();
            });
            if (age < 2600) requestAnimationFrame(frame); else ctx.clearRect(0, 0, innerWidth, innerHeight);
        })(startT);
    }

    // ---------------- helpers ----------------
    function fmt(s) { return String(Math.floor(s / 60)).padStart(2, '0') + ':' + String(s % 60).padStart(2, '0'); }

    // resize: re-measure the board (keeps the current arrangement)
    let rt = null;
    window.addEventListener('resize', () => {
        clearTimeout(rt);
        rt = setTimeout(() => {
            if ($('game').hidden || !pieces.length) return;
            measure(W / H);
            board.style.width = W + 'px'; board.style.height = H + 'px';
            layout(true);
        }, 150);
    });

    // start with the first photo selected
    if (options.length) selectPhoto(options[0]);
});
