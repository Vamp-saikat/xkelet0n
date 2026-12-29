// SHOP PAGE (templates/public/shop.html)
//   Tabs: Buy a photo / My gear (the dark pill slides to the chosen tab; the URL keeps ?tab=…).
//   "Buy" on a photo opens the order sheet: 1 choose licence + file + amount → 2 contact details → 3 done.
//   The request is sent to routes_shop.py → send_request. Nothing is paid on the site.
// Look: static/css/shop.css
(() => {
    const root = document.getElementById('shop');
    if (!root) return;
    const csrfToken = (document.querySelector('meta[name="csrf-token"]') || {}).content || '';

    // ---------- tabs ----------
    const ink = document.querySelector('.shop-tab-ink');
    const tabs = Array.from(document.querySelectorAll('.shop-tab'));
    function placeInk() {
        const btn = document.querySelector('.shop-tab.is-active');
        if (!ink || !btn) return;
        ink.style.width = btn.offsetWidth + 'px';
        ink.style.transform = `translateX(${btn.offsetLeft - 5}px)`;
    }
    tabs.forEach(b => b.addEventListener('click', () => {
        tabs.forEach(x => { x.classList.toggle('is-active', x === b); x.setAttribute('aria-selected', x === b); });
        document.querySelectorAll('.shop-pane').forEach(p => p.classList.toggle('is-active', p.id === 'pane-' + b.dataset.tab));
        placeInk();
        history.replaceState(null, '', '?tab=' + b.dataset.tab);
    }));
    placeInk();
    addEventListener('resize', placeInk);
    if (document.fonts) document.fonts.ready.then(placeInk);   // the icon font changes the tab widths

    // ---------- order sheet ----------
    const order = document.getElementById('order');
    if (!order) return;                                      // "Buy a photo" is switched off
    const form = document.getElementById('orderForm');
    const offer = document.getElementById('offer'), suggest = document.getElementById('suggest');
    const badge = document.querySelector('#licBadge span:last-child');
    let photoId = null, lastFocus = null;

    const textOf = name => {
        const input = form.querySelector(`input[name="${name}"]:checked`);
        if (!input) return '';
        const label = input.closest('.chip-opt').cloneNode(true);
        label.querySelectorAll('small, .material-icons, input').forEach(n => n.remove());
        return label.textContent.trim();
    };
    function paintBadge() { badge.textContent = `${textOf('resolution')} · ${textOf('usage')} licence`; }
    form.addEventListener('change', e => {
        if (e.target.name === 'usage' || e.target.name === 'resolution') paintBadge();
        if (e.target === suggest) {
            form.querySelector('.offer').classList.toggle('is-unsure', suggest.checked);
            if (suggest.checked) offer.value = '';
        }
        hideErrors();
    });
    // amount: digits only, shown with Indian commas (12,500)
    offer.addEventListener('input', () => {
        const digits = offer.value.replace(/\D/g, '').slice(0, 7);
        offer.value = digits ? Number(digits).toLocaleString('en-IN') : '';
        if (digits) { suggest.checked = false; form.querySelector('.offer').classList.remove('is-unsure'); }
        hideErrors();
    });

    function step(n) {
        form.querySelectorAll('.order-step').forEach(s => s.classList.toggle('is-on', +s.dataset.step === n));
        form.querySelectorAll('.order-progress li').forEach((li, i) => li.classList.toggle('is-on', i < n));
        form.scrollTop = 0;
    }
    function showError(n, text) {
        const box = form.querySelector(`.order-step[data-step="${n}"] .order-error`);
        box.textContent = text; box.hidden = false;
    }
    function hideErrors() { form.querySelectorAll('.order-error').forEach(b => { b.hidden = true; }); }

    function openSheet(btn) {
        lastFocus = document.activeElement;
        photoId = +btn.dataset.photo;
        document.getElementById('orderImg').src = btn.dataset.img;
        document.getElementById('orderImg').alt = btn.dataset.title;
        document.getElementById('orderTitle').textContent = btn.dataset.title;
        document.getElementById('orderPlace').textContent = btn.dataset.place;
        form.reset();
        form.querySelector('.offer').classList.remove('is-unsure');
        hideErrors(); paintBadge(); step(1);
        order.hidden = false;
        document.body.classList.add('no-scroll');
        requestAnimationFrame(() => order.classList.add('is-open'));
        setTimeout(() => order.querySelector('.order-close').focus({ preventScroll: true }), 300);
    }
    function closeSheet() {
        order.classList.remove('is-open');
        document.body.classList.remove('no-scroll');
        setTimeout(() => { order.hidden = true; }, 450);
        if (lastFocus) lastFocus.focus({ preventScroll: true });
    }
    root.addEventListener('click', e => { const b = e.target.closest('.p-buy'); if (b) openSheet(b); });
    order.querySelectorAll('[data-close]').forEach(b => b.addEventListener('click', closeSheet));
    document.addEventListener('keydown', e => { if (e.key === 'Escape' && !order.hidden) closeSheet(); });

    document.getElementById('toDetails').addEventListener('click', () => {
        const amount = offer.value.replace(/\D/g, '');
        if (!suggest.checked && !amount) {
            showError(1, 'Enter the amount you’d like to pay, or tick “suggest a price”.');
            offer.focus(); return;
        }
        const what = `${textOf('usage')} licence · ${textOf('resolution').toLowerCase()}`;
        const ask = suggest.checked ? 'Asks you to suggest a price' : 'Your offer ₹' + Number(amount).toLocaleString('en-IN');
        const sum = document.getElementById('orderSummary');
        sum.replaceChildren();
        const a = document.createElement('span'); a.textContent = what;
        const b = document.createElement('b'); b.textContent = ask;
        sum.append(a, b);
        step(2);
        const first = form.querySelector('.order-step[data-step="2"] input:not(.hp)');
        if (first) setTimeout(() => first.focus({ preventScroll: true }), 50);
    });
    document.getElementById('backToChoose').addEventListener('click', () => step(1));

    form.addEventListener('submit', e => {
        e.preventDefault();
        const data = Object.fromEntries(new FormData(form).entries());
        data.photo_id = photoId;
        data.suggest = suggest.checked;
        data.offer = (data.offer || '').replace(/\D/g, '');
        const btn = document.getElementById('sendReq');
        btn.disabled = true;
        fetch(root.dataset.requestUrl, {
            method: 'POST', credentials: 'same-origin',
            headers: { 'Content-Type': 'application/json', 'X-CSRFToken': csrfToken },
            body: JSON.stringify(data)
        }).then(r => r.json().catch(() => ({})).then(res => ({ status: r.status, res })))
          .then(({ status, res }) => {
              if (status === 401) { location.reload(); return; }            // logged out (inactivity)
              if (!res.ok) { showError(2, res.error || 'Could not send. Please try again.'); return; }
              document.getElementById('doneRef').textContent = res.ref;
              step(3);
          })
          .catch(() => showError(2, 'Connection problem. Please try again.'))
          .finally(() => { btn.disabled = false; });
    });

    // opened from a photo's "License this photo" button: /shop?photo=12
    const want = root.dataset.openPhoto;
    if (want) {
        const btn = root.querySelector(`.p-buy[data-photo="${want}"]`);
        if (btn) { btn.closest('.p-card').scrollIntoView({ block: 'center' }); openSheet(btn); }
    }
})();
