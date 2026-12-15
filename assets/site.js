// Newsletter sign-up: posts to Netlify Forms without leaving the page.
{
  for (const form of document.querySelectorAll('form.signup')) {
    const note = form.querySelector('.note');
    form.addEventListener('submit', async (e) => {
      e.preventDefault();
      note.textContent = 'Signing you up…';
      try {
        const res = await fetch('/', {
          method: 'POST',
          headers: { 'Content-Type': 'application/x-www-form-urlencoded' },
          body: new URLSearchParams(new FormData(form)).toString(),
        });
        if (!res.ok) throw new Error(res.status);
        form.reset();
        note.textContent = "Thank you, you're on the list.";
      } catch (err) {
        note.textContent = "Sign-up isn't available on this preview. It will work once the site is live.";
      }
    });
  }
}

// Research library: search, topic and type filters, sorting.
{
  const list = document.getElementById('lib-list');
  if (list) {
    const items = [...list.children];
    const q = document.getElementById('lib-q');
    const count = document.getElementById('lib-count');
    const empty = document.getElementById('lib-empty');
    const clear = document.getElementById('lib-clear');
    const sort = document.getElementById('lib-sort');
    const chips = [...document.querySelectorAll('.chip')];
    const slug = (s) => s.toLowerCase().replace(/[^a-z0-9]+/g, '-').replace(/^-|-$/g, '');
    const picked = (attr) => chips.filter((c) => c.dataset[attr] && c.getAttribute('aria-pressed') === 'true').map((c) => c.dataset[attr]);

    const apply = () => {
      const words = q.value.toLowerCase().trim().split(/\s+/).filter(Boolean);
      const topics = picked('topic');
      const types = picked('type');
      let shown = 0;
      for (const li of items) {
        const t = li.dataset.topics.split('|');
        const ok = (!topics.length || topics.some((x) => t.includes(x)))
          && (!types.length || types.includes(li.dataset.type))
          && words.every((w) => li.dataset.text.includes(w));
        li.hidden = !ok;
        if (ok) shown++;
      }
      const filtered = words.length || topics.length || types.length;
      count.textContent = filtered ? `Showing ${shown} of ${items.length} sources` : `Showing all ${items.length} sources`;
      empty.hidden = shown > 0;
      clear.hidden = !filtered;
    };

    const order = () => {
      const by = sort.value;
      const sorted = [...items].sort((a, b) => {
        if (by === 'az') return a.dataset.text.localeCompare(b.dataset.text);
        const ya = +a.dataset.year, yb = +b.dataset.year;
        if (!ya) return 1; if (!yb) return -1;
        return by === 'new' ? yb - ya : ya - yb;
      });
      for (const li of sorted) list.appendChild(li);
    };

    for (const c of chips) {
      c.addEventListener('click', () => {
        c.setAttribute('aria-pressed', c.getAttribute('aria-pressed') === 'true' ? 'false' : 'true');
        apply();
      });
    }
    q.addEventListener('input', apply);
    sort.addEventListener('change', order);
    clear.addEventListener('click', () => {
      q.value = '';
      for (const c of chips) c.setAttribute('aria-pressed', 'false');
      apply();
    });

    // Open with a topic chosen, e.g. research.html#topic-phthalates
    const fromHash = () => {
      const h = location.hash.replace('#topic-', '');
      if (!location.hash.startsWith('#topic-')) return;
      for (const c of chips) if (c.dataset.topic) c.setAttribute('aria-pressed', slug(c.dataset.topic) === h ? 'true' : 'false');
      apply();
    };
    window.addEventListener('hashchange', fromHash);
    fromHash();
    apply();
  }
}

