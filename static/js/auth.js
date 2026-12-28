// Login + sign-up pages ("contact sheet" design)
//   1. the wall of prints tilts with the mouse; prints near the cursor lift + turn colour
//      Phones: tilt or wave the phone and the wall follows (motion sensor); a finger on the
//      screen takes over for a moment; with no sensor it drifts slowly by itself.
//      iPhone asks for permission first: the "Move with your phone" button appears for that.
//   2. form helpers: show/hide password, Caps Lock warning, button ripple + spinner,
//      friendly checks before sending (the card shakes if something's missing)
// Look: static/css/auth.css
document.addEventListener('DOMContentLoaded', () => {
    const reduceMotion = window.matchMedia('(prefers-reduced-motion: reduce)').matches;

    // ---------- 1. the wall ----------
    const scene = document.getElementById('authScene');
    const prints = Array.from(document.querySelectorAll('.print'));
    // ✏️ LIFT_RADIUS = how far (px) from the cursor prints start to lift
    const LIFT_RADIUS = 260;

    if (scene && prints.length && !reduceMotion) {
        let tx = innerWidth * .35, ty = innerHeight * .45, x = tx, y = ty, lastMove = 0;
        const follow = (cx, cy) => { tx = cx; ty = cy; lastMove = performance.now(); };
        addEventListener('pointermove', e => { if (e.pointerType === 'mouse') follow(e.clientX, e.clientY); });
        addEventListener('touchmove', e => follow(e.touches[0].clientX, e.touches[0].clientY), { passive: true });
        addEventListener('touchstart', e => follow(e.touches[0].clientX, e.touches[0].clientY), { passive: true });

        // ---- phones: tilt or wave the phone and the wall follows (motion sensor) ----
        // ✏️ TILT_RANGE = how many degrees of tilt move the light from the centre to the edge
        const TILT_RANGE = 22;
        // ✏️ SHAKE = how strongly waving the phone pushes the wall (0 = off)
        const SHAKE = 9;
        const tilt = { on: false, gx: 0, gy: 0, bx: null, by: null, lastSensor: 0 };
        let vx = 0, vy = 0;                       // the springy push from waving the phone

        // which way is "right" and "down" depends on how the phone is held
        function screenAngle() {
            if (screen.orientation && typeof screen.orientation.angle === 'number') return screen.orientation.angle;
            return window.orientation || 0;
        }
        function onOrientation(e) {
            if (e.beta === null || e.gamma === null) return;
            const a = ((screenAngle() % 360) + 360) % 360;
            // turn the phone's left/right + forward/back tilt into screen x/y
            let sx = e.gamma, sy = e.beta;
            if (a === 90) { sx = e.beta; sy = -e.gamma; }
            else if (a === 270) { sx = -e.beta; sy = e.gamma; }
            else if (a === 180) { sx = -e.gamma; sy = -e.beta; }
            if (tilt.bx === null) { tilt.bx = sx; tilt.by = sy; }     // the way you hold it now = centre
            tilt.gx = sx; tilt.gy = sy;
            tilt.on = true; tilt.lastSensor = performance.now();
        }
        function onMotion(e) {
            const acc = e.acceleration;                 // movement without gravity (m/s²)
            if (!acc || acc.x === null || !SHAKE) return;
            const a = ((screenAngle() % 360) + 360) % 360;
            let ax = acc.x, ay = -acc.y;
            if (a === 90) { ax = -acc.y; ay = -acc.x; } else if (a === 270) { ax = acc.y; ay = acc.x; }
            else if (a === 180) { ax = -acc.x; ay = acc.y; }
            vx -= ax * SHAKE; vy -= ay * SHAKE;          // the wall lags behind the phone, like a real object
        }
        function startSensors() {
            addEventListener('deviceorientation', onOrientation);
            addEventListener('devicemotion', onMotion);
        }
        const isTouch = window.matchMedia('(pointer: coarse)').matches;
        const askBtn = document.getElementById('tiltAsk');
        if (isTouch && 'DeviceOrientationEvent' in window) {
            startSensors();                              // Android: works straight away (needs https)
            if (typeof DeviceOrientationEvent.requestPermission === 'function' && askBtn) {
                // iPhone / iPad: Safari only sends movement after you allow it with a tap.
                // Show the button only if nothing has arrived after a moment.
                setTimeout(() => {
                    if (tilt.on) return;
                    askBtn.hidden = false;
                    askBtn.addEventListener('click', () => {
                        const asks = [DeviceOrientationEvent.requestPermission()];
                        if (window.DeviceMotionEvent && typeof DeviceMotionEvent.requestPermission === 'function')
                            asks.push(DeviceMotionEvent.requestPermission());
                        Promise.all(asks).catch(() => {}).finally(() => { askBtn.hidden = true; });
                    });
                }, 1200);
            }
        }
        // when the phone turns sideways, the old centre no longer makes sense
        const recentre = () => { tilt.bx = tilt.by = null; };
        if (screen.orientation) screen.orientation.addEventListener('change', recentre);
        else addEventListener('orientationchange', recentre);

        // print centres are measured once (and on resize), not every frame
        let centres = [];
        const measure = () => {
            centres = prints.map(p => { const r = p.getBoundingClientRect(); return [r.left + r.width / 2, r.top + r.height / 2]; });
        };

        let frame = 0;
        (function tick(t) {
            const fingerActive = t - lastMove < 2500;
            if (tilt.on && t - tilt.lastSensor < 1000 && !fingerActive) {
                // slowly treat the current angle as the new centre, so it always feels natural
                tilt.bx += (tilt.gx - tilt.bx) * .004;
                tilt.by += (tilt.gy - tilt.by) * .004;
                const clamp = v => Math.max(-1, Math.min(1, v));
                const nx = clamp((tilt.gx - tilt.bx) / TILT_RANGE), ny = clamp((tilt.gy - tilt.by) / TILT_RANGE);
                tx = innerWidth * (.5 + nx * .48);
                ty = innerHeight * (.5 + ny * .48);
            } else if (!fingerActive) {                 // idle → wander slowly so the page feels alive
                tx = innerWidth * (.35 + .22 * Math.sin(t / 2600));
                ty = innerHeight * (.5 + .25 * Math.sin(t / 3700));
            }
            // spring from waving: the push fades out quickly
            vx *= .86; vy *= .86;
            x += (tx - x) * .1 + vx * .016; y += (ty - y) * .1 + vy * .016;
            x = Math.max(-innerWidth * .2, Math.min(innerWidth * 1.2, x));
            y = Math.max(-innerHeight * .2, Math.min(innerHeight * 1.2, y));
            scene.style.setProperty('--px', ((x / innerWidth - .5) * 2).toFixed(3));
            scene.style.setProperty('--py', ((y / innerHeight - .5) * 2).toFixed(3));
            if (frame++ % 20 === 0) measure();         // the wall moves, so re-measure now and then
            // ✏️ on phones the "lift" circle is a bit bigger (smaller screen, bigger fingers)
            const radius = isTouch ? Math.max(LIFT_RADIUS, Math.min(innerWidth, innerHeight) * .55) : LIFT_RADIUS;
            prints.forEach((p, i) => {
                const c = centres[i]; if (!c) return;
                const lift = Math.max(0, 1 - Math.hypot(c[0] - x, c[1] - y) / radius);
                p.style.setProperty('--lift', lift.toFixed(2));
            });
            requestAnimationFrame(tick);
        })(performance.now());
        addEventListener('resize', measure);
    }

    // ---------- 2. the form ----------
    const card = document.getElementById('authCard');
    const form = card && card.querySelector('.auth-form');
    if (!form) return;

    // show / hide password
    form.querySelectorAll('.pw-toggle').forEach(btn => btn.addEventListener('click', () => {
        const input = btn.parentElement.querySelector('input');
        const show = input.type === 'password';
        input.type = show ? 'text' : 'password';
        btn.querySelector('.material-icons').textContent = show ? 'visibility_off' : 'visibility';
        btn.setAttribute('aria-label', show ? 'Hide password' : 'Show password');
        input.focus();
    }));

    // Caps Lock warning on password fields
    const caps = form.querySelector('.caps-warning');
    form.querySelectorAll('input[type=password]').forEach(input => {
        ['keyup', 'keydown'].forEach(ev => input.addEventListener(ev, e => {
            if (caps && e.getModifierState) caps.hidden = !e.getModifierState('CapsLock');
        }));
        input.addEventListener('blur', () => { if (caps) caps.hidden = true; });
    });

    // ripple where you press the button
    const submit = form.querySelector('.auth-submit');
    submit.addEventListener('pointerdown', e => {
        const r = submit.getBoundingClientRect(), s = document.createElement('span'), size = r.width;
        s.className = 'ripple';
        s.style.width = s.style.height = size + 'px';
        s.style.left = (e.clientX - r.left - size / 2) + 'px';
        s.style.top = (e.clientY - r.top - size / 2) + 'px';
        submit.appendChild(s);
        setTimeout(() => s.remove(), 650);
    });

    // friendly checks before sending (the server checks everything again)
    function showError(input, message) {
        input.classList.add('is-invalid');
        let p = input.parentElement.nextElementSibling;
        if (!p || !p.classList.contains('field-error')) {
            p = document.createElement('p'); p.className = 'field-error';
            input.parentElement.after(p);
        }
        p.textContent = message;
    }
    function clearError(input) {
        input.classList.remove('is-invalid');
        const p = input.parentElement.nextElementSibling;
        if (p && p.classList.contains('field-error')) p.remove();
    }
    form.querySelectorAll('input').forEach(i => i.addEventListener('input', () => clearError(i)));

    form.addEventListener('submit', e => {
        let firstBad = null;
        form.querySelectorAll('.auth-field input').forEach(input => {
            clearError(input);
            const v = input.value.trim();
            let msg = '';
            if (!v) msg = 'This field is required.';
            else if (input.type === 'email' && !/^[^@\s]+@[^@\s]+\.[^@\s]+$/.test(v)) msg = 'Enter a valid email address.';
            else if (input.pattern && !new RegExp('^(?:' + input.pattern + ')$').test(v)) msg = input.dataset.hint || 'Check this field.';
            else if (input.minLength > 0 && input.value.length < input.minLength) msg = `At least ${input.minLength} characters.`;
            else if (input.name === 'confirm' && input.value !== form.querySelector('[name=password]').value) msg = "The passwords don't match.";
            if (msg) { showError(input, msg); firstBad = firstBad || input; }
        });
        if (firstBad) {
            e.preventDefault();
            card.classList.remove('shake', 'shake-again'); void card.offsetWidth; card.classList.add('shake-again');
            firstBad.focus();
            return;
        }
        submit.classList.add('is-sending');                         // spinner while the page loads
        submit.querySelector('.material-icons').textContent = 'autorenew';
    });
    card.addEventListener('animationend', e => { if (e.animationName === 'shake') card.classList.remove('shake', 'shake-again'); });
});
