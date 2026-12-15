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

// Label decoder: matches pasted label text against Gaia's ingredient notes.
{
  const box = document.getElementById('dec-text');
  const dataEl = document.getElementById('decoder-data');
  if (box && dataEl) {
    const entries = JSON.parse(dataEl.textContent).map((e) => ({ ...e, rx: new RegExp(e.match, 'i') }));
    const rank = { watch: 0, allergen: 1, aware: 2, good: 3 };
    const label = { watch: 'Worth watching', allergen: 'Known allergen', aware: 'Good to know', good: 'Gentler choice' };
    const $ = (id) => document.getElementById(id);
    const el = (tag, cls, text) => { const n = document.createElement(tag); if (cls) n.className = cls; if (text != null) n.textContent = text; return n; };

    const decode = () => {
      const text = box.value.trim();
      $('dec-empty').hidden = !!text;
      $('dec-results').hidden = !text;
      if (!text) return;

      // Split the label into ingredients (commas, semicolons, new lines, sentence ends).
      const parts = text.split(/[,;\n]+|\.\s+|\.$/).map((s) => s.trim()).filter(Boolean);
      const found = new Map();
      const view = $('dec-view');
      view.replaceChildren();
      for (const part of parts) {
        const hits = entries.filter((e) => e.rx.test(part));
        const chip = el('span', 'ing', part);
        if (hits.length) {
          hits.sort((a, b) => rank[a.level] - rank[b.level]);
          chip.classList.add(hits[0].level);
          chip.title = hits.map((h) => h.name).join(', ');
          for (const h of hits) {
            if (!found.has(h.name)) found.set(h.name, { e: h, seen: [] });
            found.get(h.name).seen.push(part);
          }
        }
        view.append(chip);
      }

      const items = [...found.values()].sort((a, b) => rank[a.e.level] - rank[b.e.level]);
      const counts = items.reduce((c, { e }) => (c[e.level] = (c[e.level] || 0) + 1, c), {});
      const bits = Object.keys(rank).filter((k) => counts[k]).map((k) => `${counts[k]} ${label[k].toLowerCase()}`);
      $('dec-summary').textContent = items.length
        ? `${parts.length} ingredient${parts.length === 1 ? '' : 's'} read, ${items.length} covered by Gaia: ${bits.join(', ')}.`
        : `${parts.length} ingredient${parts.length === 1 ? '' : 's'} read.`;

      const cards = $('dec-cards');
      cards.replaceChildren();
      for (const { e, seen } of items) {
        const li = el('li', `dec-card ${e.level}`);
        const top = el('div', 'dec-top');
        top.append(el('span', `lvl ${e.level}`, label[e.level]), el('h3', null, e.name));
        const where = el('p', 'dec-found', `On your label: ${[...new Set(seen)].join(', ')}`);
        const note = el('p', 'dec-note', e.note);
        const a = el('a', 'dec-more', `Read more in “${e.articleTitle}” →`);
        a.href = e.href;
        li.append(top, where, note, a);
        cards.append(li);
      }
      $('dec-none').hidden = items.length > 0;
    };

    let t;
    box.addEventListener('input', () => { clearTimeout(t); t = setTimeout(decode, 150); });
    for (const b of document.querySelectorAll('.chip.ex')) {
      b.addEventListener('click', () => {
        box.value = b.dataset.example;
        decode();
        if (window.matchMedia('(max-width: 860px)').matches) $('dec-results').scrollIntoView({ behavior: 'smooth', block: 'start' });
      });
    }
    decode();
  }
}
