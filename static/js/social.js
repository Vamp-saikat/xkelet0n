// Likes + comments in the full-screen photo viewer
//   ♥ button (or double-tap the photo) = like / unlike.
//   💬 button = open the comments panel (right side on computers, bottom sheet on phones).
//     The panel stays open while you go to the next/previous photo.
//   Enter posts a comment, Shift+Enter makes a new line. You can delete your own comments;
//   the admin can delete any comment.
// The server side is routes_social.py. Look: static/css/gallery.css (section "likes + comments").
(() => {
    const box = document.getElementById('lightbox');
    const panel = document.getElementById('lbComments');
    if (!box || !panel) return;
    const q = sel => box.querySelector(sel);
    const csrfToken = (document.querySelector('meta[name="csrf-token"]') || {}).content || '';
    const loggedIn = panel.dataset.loggedIn === '1';

    const likeBtn = q('.lb-like'), talkBtn = q('.lb-talk');
    const list = q('#lbcList'), empty = q('#lbcEmpty'), countEl = q('#lbcCount');
    const form = q('#lbcForm'), text = q('#lbcText'), errorEl = q('#lbcError');
    const burst = q('.lb-burst');

    let current = null;            // the photo on screen: { id, likes, comments, ... }
    const cache = new Map();       // photo id → { likes, liked, comments: [...] }
    let loading = null;

    function api(url, body) {
        return fetch(url, {
            method: body === undefined ? 'GET' : 'POST', credentials: 'same-origin',
            headers: body === undefined ? {} : { 'Content-Type': 'application/json', 'X-CSRFToken': csrfToken },
            body: body === undefined ? undefined : JSON.stringify(body),
            signal: body === undefined && loading ? loading.signal : undefined
        }).then(r => r.json().catch(() => ({})).then(data => {
            if (r.status === 401 && loggedIn) location.reload();          // logged out (inactivity)
            return { status: r.status, data };
        }));
    }

    // ---------- showing the numbers ----------
    function paintLike(likes, liked) {
        likeBtn.classList.toggle('is-liked', liked);
        likeBtn.setAttribute('aria-pressed', liked);
        likeBtn.setAttribute('aria-label', liked ? 'Unlike this photo' : 'Like this photo');
        likeBtn.querySelector('.material-icons').textContent = liked ? 'favorite' : 'favorite_border';
        likeBtn.querySelector('.lb-like-count').textContent = likes;
    }
    function paintCount(n) {
        talkBtn.querySelector('.lb-talk-count').textContent = n;
        countEl.textContent = n ? `· ${n}` : '';
    }
    // keep the counts on the photo cards (and the viewer's data) in step
    function updatePage(id, likes, comments) {
        document.querySelectorAll(`[data-social-for="${id}"]`).forEach(el => {
            if (likes !== null) el.querySelector('.js-likes').textContent = likes;
            if (comments !== null) el.querySelector('.js-comments').textContent = comments;
        });
        document.querySelectorAll(`[data-lightbox][data-photo-id="${id}"]`).forEach(el => {
            if (likes !== null) el.dataset.likes = likes;
            if (comments !== null) el.dataset.comments = comments;
        });
    }

    // ---------- the comments list ----------
    function commentEl(c) {
        const li = document.createElement('li');
        li.className = 'lbc-item';
        li.dataset.id = c.id;
        const avatar = document.createElement('span');
        avatar.className = 'lbc-avatar';
        avatar.textContent = c.user.charAt(0).toUpperCase();
        const bodyEl = document.createElement('div');
        bodyEl.className = 'lbc-body';
        const top = document.createElement('p');
        top.className = 'lbc-meta';
        const name = document.createElement('b');
        name.textContent = c.user;
        top.appendChild(name);
        if (c.is_owner) {
            const badge = document.createElement('span');
            badge.className = 'lbc-owner'; badge.textContent = 'photographer';
            top.appendChild(badge);
        }
        const when = document.createElement('span');
        when.className = 'lbc-when'; when.textContent = c.when;
        top.appendChild(when);
        const msg = document.createElement('p');
        msg.className = 'lbc-text';
        msg.textContent = c.text;              // plain text only — nobody can inject HTML
        bodyEl.append(top, msg);
        li.append(avatar, bodyEl);
        if (c.can_delete) {
            const del = document.createElement('button');
            del.type = 'button'; del.className = 'lbc-delete'; del.title = 'Delete comment';
            del.setAttribute('aria-label', `Delete comment by ${c.user}`);
            del.innerHTML = '<span class="material-icons">delete_outline</span>';
            li.appendChild(del);
        }
        return li;
    }
    function paintComments(comments) {
        list.replaceChildren(...comments.map(commentEl));
        empty.hidden = comments.length > 0;
        list.scrollTop = list.scrollHeight;
    }

    // ---------- a new photo is on screen ----------
    const buyLink = q('.lb-buy');
    box.addEventListener('viewer:show', e => {
        current = e.detail;
        const id = current.id;
        if (buyLink && id) buyLink.href = `${buyLink.dataset.shop}?tab=buy&photo=${id}`;
        const known = cache.get(id);
        paintLike(known ? known.likes : current.likes, known ? known.liked : false);
        paintCount(known ? known.comments.length : current.comments);
        if (known) paintComments(known.comments);
        else { list.replaceChildren(); empty.hidden = true; }
        if (errorEl) errorEl.hidden = true;
        if (!id) return;
        if (loading) loading.abort();
        loading = new AbortController();
        api(`/photos/${id}/social`).then(({ data }) => {
            if (!data.ok || !current || current.id !== id) return;
            cache.set(id, { likes: data.likes, liked: data.liked, comments: data.comments });
            paintLike(data.likes, data.liked);
            paintCount(data.comments.length);
            paintComments(data.comments);
            updatePage(id, data.likes, data.comments.length);
        }).catch(() => { /* aborted or offline */ });
    });
    box.addEventListener('viewer:close', () => setPanel(false));

    // ---------- share (the photo's own page: /photo/<id>) ----------
    const shareBtn = q('.lb-share');
    if (shareBtn) shareBtn.addEventListener('click', e => {
        e.stopPropagation();
        if (current && current.id) window.xkShare(`${shareBtn.dataset.shareBase}${current.id}`, current.title, shareBtn);
    });

    // ---------- like ----------
    function needLogin() {
        if (loggedIn) return false;
        setPanel(true);                         // the panel says "Log in to like and comment"
        return true;
    }
    function like(wanted) {
        if (!current || !current.id || needLogin()) return;
        const id = current.id;
        const state = cache.get(id) || { likes: current.likes, liked: false, comments: [] };
        const liked = wanted === undefined ? !state.liked : wanted;
        if (liked === state.liked) return;
        // show it straight away, then confirm with the server
        state.liked = liked; state.likes += liked ? 1 : -1;
        cache.set(id, state);
        paintLike(state.likes, state.liked);
        if (liked) pop(likeBtn);
        api(`/photos/${id}/like`, { liked }).then(({ data }) => {
            if (!data.ok) return;
            state.liked = data.liked; state.likes = data.likes;
            if (current && current.id === id) paintLike(data.likes, data.liked);
            updatePage(id, data.likes, null);
        }).catch(() => {});
    }
    function pop(el) { el.classList.remove('pop'); void el.offsetWidth; el.classList.add('pop'); }
    likeBtn.addEventListener('click', e => { e.stopPropagation(); like(); });

    // double-tap / double-click the photo = like (with a big heart)
    let lastTap = 0;
    q('#lb-img').addEventListener('click', () => {
        const now = Date.now();
        if (now - lastTap < 320) {
            lastTap = 0;
            if (needLogin()) return;
            like(true);
            pop(burst);
        } else lastTap = now;
    });

    // ---------- comments panel ----------
    function setPanel(open) {
        box.classList.toggle('comments-open', open);
        talkBtn.setAttribute('aria-expanded', open);
        if (open && text && window.matchMedia('(min-width: 769px)').matches) text.focus({ preventScroll: true });
    }
    talkBtn.addEventListener('click', e => { e.stopPropagation(); setPanel(!box.classList.contains('comments-open')); });
    q('.lbc-close').addEventListener('click', () => setPanel(false));
    // Esc closes the comments first, then (on the next press) the viewer
    window.addEventListener('keydown', e => {
        if (e.key === 'Escape' && box.classList.contains('open') && box.classList.contains('comments-open')) {
            e.stopPropagation();
            setPanel(false);
        }
    }, true);

    if (form) {
        const send = form.querySelector('.lbc-send');
        const grow = () => {
            text.style.height = 'auto';
            text.style.height = Math.min(text.scrollHeight, 120) + 'px';
            send.disabled = !text.value.trim();
        };
        text.addEventListener('input', grow);
        text.addEventListener('keydown', e => {
            if (e.key === 'Enter' && !e.shiftKey) { e.preventDefault(); form.requestSubmit(); }
        });
        form.addEventListener('submit', e => {
            e.preventDefault();
            const value = text.value.trim();
            if (!value || !current || !current.id) return;
            const id = current.id;
            send.disabled = true;
            errorEl.hidden = true;
            api(`/photos/${id}/comments`, { text: value }).then(({ data }) => {
                if (!data.ok) { errorEl.textContent = data.error || 'Could not post that.'; errorEl.hidden = false; grow(); return; }
                const state = cache.get(id) || { likes: current.likes, liked: false, comments: [] };
                state.comments.push(data.comment);
                cache.set(id, state);
                text.value = ''; grow();
                if (current && current.id === id) {
                    const li = commentEl(data.comment);
                    li.classList.add('is-new');
                    list.appendChild(li);
                    empty.hidden = true;
                    list.scrollTop = list.scrollHeight;
                    paintCount(data.comments);
                }
                updatePage(id, null, data.comments);
            }).catch(() => { errorEl.textContent = 'Connection problem. Try again.'; errorEl.hidden = false; grow(); });
        });
    }

    // delete a comment
    list.addEventListener('click', e => {
        const btn = e.target.closest('.lbc-delete');
        if (!btn || !current) return;
        const li = btn.closest('.lbc-item'), cid = +li.dataset.id, id = current.id;
        if (!confirm('Delete this comment?')) return;
        api(`/comments/${cid}/delete`, {}).then(({ data }) => {
            if (!data.ok) return;
            const state = cache.get(id);
            if (state) state.comments = state.comments.filter(c => c.id !== cid);
            li.classList.add('is-leaving');
            setTimeout(() => { li.remove(); empty.hidden = list.children.length > 0; }, 250);
            paintCount(data.comments);
            updatePage(id, null, data.comments);
        });
    });
})();
