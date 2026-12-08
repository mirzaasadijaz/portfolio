// Service CTAs, project inquiry form, chat assistant
(() => {
  const f = document.getElementById('contact-form');

  // Service buttons scroll to the form and preselect the matching project type.
  function pickService(id, focus = true) {
    if (!f) { location.href = '/#contact'; return; }
    const sel = f.elements.project_type;
    if (id && [...sel.options].some(o => o.value === id)) sel.value = id;
    document.getElementById('contact').scrollIntoView({ behavior: matchMedia('(prefers-reduced-motion: reduce)').matches ? 'auto' : 'smooth' });
    if (focus) setTimeout(() => f.elements.name.focus({ preventScroll: true }), 600);
  }
  window.pickService = pickService;
  document.querySelectorAll('.js-service').forEach(a => a.addEventListener('click', e => { e.preventDefault(); pickService(a.dataset.service); }));
  // Booking CTAs without a booking URL point at #contact: focus the form for them too.
  document.querySelectorAll('.js-book[href$="#contact"]').forEach(a => a.addEventListener('click', e => { e.preventDefault(); pickService(null); }));

  if (!f) return;
  const st = f.querySelector('.status'), btn = f.querySelector('button[type=submit]'), d = f.dataset, started = Date.now();
  const say = (t, c) => { st.textContent = t; st.className = 'status ' + (c || ''); };
  const fieldErr = (name, msg) => {
    const el = f.elements[name], out = document.getElementById('e-' + name);
    if (!el || !out) return;
    out.textContent = msg || ''; el.setAttribute('aria-invalid', msg ? 'true' : 'false');
  };
  const rules = {
    name: v => v.trim().length >= 2 ? '' : 'Please enter your name.',
    email: v => /^[^@\s]{1,64}@[^@\s]+\.[^@\s]{2,}$/.test(v.trim()) ? '' : 'Please enter a valid email address.',
    company: v => !v.trim() || /^(https?:\/\/)?[\w.-]+\.[a-z]{2,}(\/\S*)?$/i.test(v.trim()) ? '' : 'Please enter a website address such as example.com, or leave it empty.',
    project_type: v => v ? '' : 'Please choose a project type.',
    budget: v => !v.trim() || (Number(v) > 0 && Number(v) <= 1e8) ? '' : 'Please enter the budget as a number, or leave it empty.',
    details: v => v.trim().length >= 20 ? '' : 'Please describe your project in at least 20 characters.'
  };
  // Currency picker: USD by default, and the symbol in the budget box follows the choice.
  const cur = f.elements.currency, sym = document.getElementById('budget-sym');
  if (cur && sym) cur.addEventListener('change', () => { sym.textContent = cur.selectedOptions[0].dataset.symbol || cur.value; });
  Object.keys(rules).forEach(k => f.elements[k].addEventListener('blur', () => { if (f.elements[k].value) fieldErr(k, rules[k](f.elements[k].value)); }));

  let busy = false;
  f.addEventListener('submit', async e => {
    e.preventDefault();
    if (busy) return;
    const v = Object.fromEntries(new FormData(f));
    let first = null;
    Object.keys(rules).forEach(k => { const m = rules[k](v[k] || ''); fieldErr(k, m); if (m && !first) first = k; });
    if (first) { say('Please check the highlighted fields.', 'err'); f.elements[first].focus(); return; }
    busy = true; btn.disabled = true; btn.textContent = 'Sending...'; say('');
    try {
      const r = await fetch('/api/inquiry', { method: 'POST', headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ ...v, elapsed: (Date.now() - started) / 1000 }) });
      const res = await r.json().catch(() => ({}));
      if (!r.ok || !res.ok) {
        Object.entries(res.errors || {}).forEach(([k, m]) => fieldErr(k, m));
        throw new Error(res.error || 'Sorry, that did not send. Please try again or email me directly.');
      }
      if (!res.sent) { // server validated; the browser sends through EmailJS with the public key
        if (!d.service || !d.template || !d.key) throw new Error('The form is not connected yet. Please email me directly using the address on this page.');
        const m = await fetch('https://api.emailjs.com/api/v1.0/email/send', { method: 'POST', headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ service_id: d.service, template_id: d.template, user_id: d.key, template_params: res.params }) });
        if (!m.ok) throw new Error('Sorry, that did not send. Please try again or email me directly.');
      }
      f.reset(); if (cur && sym) sym.textContent = cur.selectedOptions[0].dataset.symbol; Object.keys(rules).forEach(k => fieldErr(k, ''));
      say('Thank you. Your inquiry was sent and I will reply by email soon.', 'ok');
    } catch (err) {
      say(err.message && !/fetch|network/i.test(err.message) ? err.message : 'Sorry, that did not send. Please try again or email me directly.', 'err');
    }
    busy = false; btn.disabled = false; btn.textContent = 'Send Project Inquiry';
  });
})();

(() => {
  const $ = id => document.getElementById(id);
  const box = $('chat'), log = $('chat-log'), input = $('chat-input'), open = $('chat-open'), tips = $('chat-tips');
  if (!box) return;
  const hist = [];
  let busy = false;

  function toggle(on) {
    box.hidden = !on; open.hidden = on; open.setAttribute('aria-expanded', on);
    if (on) { if (!log.children.length) hello(); input.focus(); } else open.focus();
  }
  function goContact(service) {
    toggle(false);
    if (window.pickService) window.pickService(service || null);
    else location.href = '/#contact';
  }
  function add(role, text, d = {}) {
    const m = document.createElement('div'), p = document.createElement('p');
    m.className = 'msg ' + role; p.textContent = text; m.append(p);
    if (d.sources && d.sources.length) {
      const s = document.createElement('div'); s.className = 'src';
      d.sources.forEach(x => {
        if (!/^(https:\/\/|\/)/.test(x.url)) return; // only our own pages and https links
        const a = document.createElement('a'); a.href = x.url; a.textContent = x.title;
        if (/^https:/.test(x.url)) { a.target = '_blank'; a.rel = 'noopener'; } else a.onclick = () => { if (innerWidth <= 560) toggle(false); };
        s.append(a);
      });
      if (s.children.length) m.append(s);
    }
    if (d.action === 'contact') {
      const b = document.createElement('button'); b.type = 'button'; b.className = 'go'; b.textContent = 'Start a project inquiry'; b.onclick = () => goContact(d.service); m.append(b);
    }
    log.append(m); log.scrollTop = log.scrollHeight; return m;
  }
  function hello() {
    add('bot', "Hi, I'm Asad's AI assistant. Tell me what you'd like to build or automate, and I'll point you to the right service and a related project. I understand English and Urdu.");
    ['Can Asad build a chatbot for my online store?', 'What services do you offer?', 'Show me a document assistant project', 'How do I book a call?'].forEach(t => {
      const b = document.createElement('button'); b.type = 'button'; b.textContent = t; b.onclick = () => send(t); tips.append(b);
    });
  }
  async function send(text) {
    text = text.trim();
    if (!text || busy) return;
    busy = true; tips.hidden = true; input.value = '';
    add('user', text); const wait = add('bot typing', 'Thinking...');
    try {
      const r = await fetch('/api/chat', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ message: text, history: hist.slice(-6) }) });
      const d = await r.json(); wait.remove();
      add('bot', d.reply || 'Something went wrong. Please try again.', d);
      hist.push({ role: 'user', content: text }, { role: 'assistant', content: d.reply || '' });
    } catch (e) { wait.remove(); add('bot', 'I could not reach the server. Please try again, or use the project inquiry form.', { action: 'contact' }); }
    busy = false; input.focus();
  }
  // On phones, keep the launcher away from the hero CTAs; it appears once the visitor scrolls on.
  const hero = document.querySelector('.hero'), small = matchMedia('(max-width: 560px)');
  if (hero) new IntersectionObserver(([e]) => open.classList.toggle('away', small.matches && e.intersectionRatio > .35),
    { threshold: [0, .35, 1] }).observe(hero);
  open.onclick = () => toggle(true);
  $('chat-close').onclick = () => toggle(false);
  $('chat-form').onsubmit = e => { e.preventDefault(); send(input.value); };
  addEventListener('keydown', e => { if (e.key === 'Escape' && !box.hidden) toggle(false); });
})();
