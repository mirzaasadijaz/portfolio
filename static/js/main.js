(() => {
  // Mobile menu
  const bar = document.querySelector('.bar'), menu = bar && bar.querySelector('.menu');
  const setMenu = on => { bar.classList.toggle('open', on); menu.setAttribute('aria-expanded', on); menu.setAttribute('aria-label', on ? 'Close menu' : 'Open menu'); };
  if (menu) {
    menu.addEventListener('click', () => setMenu(!bar.classList.contains('open')));
    bar.querySelectorAll('nav a').forEach(a => a.addEventListener('click', () => setMenu(false)));
    addEventListener('keydown', e => { if (e.key === 'Escape' && bar.classList.contains('open')) { setMenu(false); menu.focus(); } });
    matchMedia('(min-width: 901px)').addEventListener('change', e => { if (e.matches) setMenu(false); });
  }

  // Current section in the nav
  const links = [...document.querySelectorAll('.bar nav ul a')];
  const io = new IntersectionObserver(es => es.forEach(e => {
    if (e.isIntersecting) links.forEach(a => a.setAttribute('aria-current', a.hash === '#' + e.target.id ? 'true' : 'false'));
  }), { rootMargin: '-45% 0px -50% 0px' });
  links.forEach(a => { const s = a.hash && document.querySelector(a.hash); if (s) io.observe(s); });

  // Hero canvas: a quiet particle field
  const cv = document.getElementById('field');
  if (!cv) return;
  const ctx = cv.getContext('2d'), still = matchMedia('(prefers-reduced-motion: reduce)').matches;
  const seeds = [[.58, .14], [.72, .80], [.90, .22], [.52, .88], [.96, .62]]; // kept clear of the headline
  let W, H, pts = [], mouse = null, live = true;
  const rnd = (a, b) => a + Math.random() * (b - a);

  function size() {
    const r = cv.getBoundingClientRect(), d = devicePixelRatio || 1;
    W = r.width; H = r.height; cv.width = W * d; cv.height = H * d; ctx.setTransform(d, 0, 0, d, 0, 0);
    pts = [];
    seeds.forEach((s, k) => { for (let i = 0; i < 18; i++) {
      const a = rnd(0, 6.283), rad = Math.abs(rnd(-1, 1) * rnd(20, 90));
      pts.push({ k, cx: s[0] * W, cy: s[1] * H, a, rad, sp: rnd(.0004, .0012), x: 0, y: 0 });
    } });
  }
  function draw(t) {
    ctx.clearRect(0, 0, W, H);
    for (const p of pts) {
      const ang = p.a + t * p.sp;
      let x = p.cx + Math.cos(ang) * p.rad, y = p.cy + Math.sin(ang * 1.3) * p.rad * .7, hot = 0;
      if (mouse) {
        const dx = mouse.x - x, dy = mouse.y - y, d = Math.hypot(dx, dy);
        if (d < 170) { hot = 1 - d / 170; x += dx * hot * .35; y += dy * hot * .35; }
      }
      p.x = x; p.y = y;
      ctx.fillStyle = hot ? `rgba(143,155,255,${.45 + hot * .55})` : 'rgba(255,255,255,.22)';
      ctx.beginPath(); ctx.arc(x, y, hot ? 2.6 : 1.9, 0, 6.283); ctx.fill();
      if (hot > .25) { ctx.strokeStyle = `rgba(143,155,255,${hot * .5})`; ctx.beginPath(); ctx.moveTo(x, y); ctx.lineTo(mouse.x, mouse.y); ctx.stroke(); }
    }
    ctx.strokeStyle = '#8f9bff'; ctx.lineWidth = 1.5;
    for (const s of seeds) { const x = s[0] * W, y = s[1] * H; ctx.beginPath(); ctx.moveTo(x - 6, y); ctx.lineTo(x + 6, y); ctx.moveTo(x, y - 6); ctx.lineTo(x, y + 6); ctx.stroke(); }
    ctx.lineWidth = 1;
  }
  function loop(t) { if (live && !document.hidden) draw(t); if (!still) requestAnimationFrame(loop); }

  size();
  addEventListener('resize', () => { size(); if (still) draw(0); });
  const hero = cv.parentElement;
  hero.addEventListener('pointermove', e => { const r = cv.getBoundingClientRect(); mouse = { x: e.clientX - r.left, y: e.clientY - r.top }; });
  hero.addEventListener('pointerleave', () => { mouse = null; });
  new IntersectionObserver(([e]) => { live = e.isIntersecting; }).observe(hero);
  still ? draw(0) : requestAnimationFrame(loop);
})();