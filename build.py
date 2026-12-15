#!/usr/bin/env python3
"""Build the Gaia site.

Articles live in content/articles/*.md (a small Markdown subset with a
front-matter block). Running `python3 build.py` writes the finished static
site to public/, ready for any static host (Netlify, GitHub Pages).

Uses only the Python standard library, so it runs anywhere.

Editorial rules the build enforces:
  * A sentence containing [REF needed] is left out of the published page
    until it has a source.
  * Notes to self such as [YOUR VIEW: ...] or [NOTE: ...] are left out.
  The build prints a warning for each so nothing is forgotten.
"""
import html
import json
import math
import pathlib
import re
import shutil
from datetime import date

import research

ROOT = pathlib.Path(__file__).parent
OUT = ROOT / 'public'
SITE = json.loads((ROOT / 'site.json').read_text())
WORDMARK = (ROOT / 'assets' / 'wordmark.svg').read_text().replace('<svg ', '<svg class="wordmark" aria-hidden="true" focusable="false" ', 1)
MONOGRAM = (ROOT / 'assets' / 'monogram.svg').read_text().replace('<svg ', '<svg class="monogram" aria-hidden="true" focusable="false" ', 1)
FONTS = ('<link rel="preconnect" href="https://fonts.googleapis.com">'
         '<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>'
         '<link href="https://fonts.googleapis.com/css2?family=Cormorant+Garamond:wght@500;600&family=DM+Sans:opsz,wght@9..40,400;9..40,500&display=swap" rel="stylesheet">')

LEAF = ('<svg viewBox="0 0 32 32" aria-hidden="true"><path d="M5 27C9 15 17 8 28 5c-2 11-9 19-21 22z" fill="currentColor" opacity=".9"/>'
        '<path d="M6 26C12 19 18 13 25 8" stroke="var(--bg)" stroke-width="1.2" fill="none" stroke-linecap="round"/></svg>')

ICONS = {
    'source': '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M4 5.5A2.5 2.5 0 0 1 6.5 3H20v15H6.5A2.5 2.5 0 0 0 4 20.5z"/><path d="M4 20.5A2.5 2.5 0 0 0 6.5 23H20v-5"/><path d="M8 8h8M8 12h6"/></svg>',
    'scale': '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M12 3v18M7 21h10M5 7h14"/><path d="M5 7l-3 7a3.5 3.5 0 0 0 6 0zM19 7l-3 7a3.5 3.5 0 0 0 6 0z"/></svg>',
    'renew': '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M20 11a8 8 0 0 0-14.7-4.4L3 9"/><path d="M3 4v5h5"/><path d="M4 13a8 8 0 0 0 14.7 4.4L21 15"/><path d="M21 20v-5h-5"/></svg>',
}




# ---------- content ----------

def parse(path):
    text = path.read_text()
    m = re.match(r'---\n(.*?)\n---\n(.*)', text, re.S)
    meta, updates = {}, []
    for line in m.group(1).splitlines():
        if ': ' not in line:
            continue
        key, val = line.split(': ', 1)
        if key == 'glance':  # glance: Strong|Mixed|Emerging|Limited | takeaway
            lvl, _, what = val.partition('|')
            meta.setdefault('glance', []).append((lvl.strip(), what.strip()))
            continue
        if key == 'update':  # update: YYYY-MM-DD | what changed and why
            when, _, what = val.partition('|')
            updates.append((when.strip(), what.strip()))
        else:
            meta[key] = val
    updates.sort(reverse=True)
    meta['updates'] = updates
    meta['version'] = len(updates) + 1
    if updates:
        meta['updated'] = updates[0][0]
    body, _, sources = m.group(2).partition('\n## Sources\n')
    meta['body'] = body.strip()
    meta['sources'] = [s[2:].strip() for s in sources.strip().splitlines() if s.startswith('- ')]
    return meta


def clean(text, slug, warn):
    """Apply the editorial rules: hold back unsourced sentences and notes to self."""
    def drop_sentence(m):
        warn.append(f'{slug}: held back unsourced sentence: "{m.group(0).strip()[:90]}..."')
        return ''
    text = re.sub(r'[^.!?\n]*\[REF needed\][.!?]?', drop_sentence, text)

    def drop_note(m):
        warn.append(f'{slug}: left out note to self: {m.group(0)[:90]}...')
        return ''
    text = re.sub(r'\s*\[(?:YOUR VIEW|NOTE|TODO)[^\]]*\]', drop_note, text)
    return re.sub(r'[ \t]+\n', '\n', text)


def inline(s):
    s = html.escape(s, quote=False)
    s = re.sub(r'\*\*(.+?)\*\*', r'<strong>\1</strong>', s)
    s = re.sub(r'(?<![\w*])\*(?!\s)(.+?)(?<!\s)\*(?![\w*])', r'<em>\1</em>', s)
    s = re.sub(r'\[([^\]]+)\]\((https?://[^)\s]+)\)', r'<a href="\2">\1</a>', s)
    return s


def slugify(s):
    return re.sub(r'[^a-z0-9]+', '-', s.lower()).strip('-')


def render(body):
    out, toc = [], []
    for block in re.split(r'\n\s*\n', body):
        block = block.strip()
        if not block:
            continue
        if block.startswith('## '):
            title = block[3:].strip()
            hid = slugify(title)
            toc.append((hid, title))
            out.append(f'<h2 id="{hid}">{inline(title)}</h2>')
        elif all(l.startswith('- ') for l in block.splitlines()):
            items = ''.join(f'<li>{inline(l[2:])}</li>' for l in block.splitlines())
            out.append(f'<ul>{items}</ul>')
        else:
            out.append(f'<p>{inline(" ".join(block.splitlines()))}</p>')
    return '\n'.join(out), toc


def source_item(s):
    m = re.search(r'(https?://\S+)$', s)
    if not m:
        return f'<li>{inline(s)}</li>'
    url = m.group(1)
    label = re.sub(r'^www\.', '', url.split('/')[2])
    return f'<li>{inline(s[:m.start()].strip())} <a href="{html.escape(url)}" rel="noopener">{html.escape(label)}&nbsp;↗</a></li>'


def nice_date(iso):
    d = date.fromisoformat(iso)
    return f'{d.day} {d.strftime("%B %Y")}'


# ---------- page shell ----------

def page(*, title, description, body, path, depth, current='', extra_head='', share='site', kind='website'):
    up = '../' * depth
    full_title = title if title == SITE['name'] else f'{title} | {SITE["name"]}'
    canonical = f'<link rel="canonical" href="{SITE["site_url"].rstrip("/")}/{path}">' if SITE['site_url'] else ''
    nav = [('Articles', 'articles/index.html', 'articles'), ('Research', 'research.html', 'research'), ('Decoder', 'decoder.html', 'decoder'), ('About', 'about.html', 'about')]
    nav_html = ''.join(f'<a href="{up}{href}"{" aria-current=page" if key == current else ""}>{label}</a>' for label, href, key in nav)
    return f'''<!DOCTYPE html>
<html lang="en-GB">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{html.escape(full_title)}</title>
<meta name="claude:search" content="Gaia, an evidence-based women's health and holistic nutrition blog. Readers browse researched articles on everyday chemical exposures and nutrition with evidence ratings and full source lists, search a tagged research library, paste product labels into an ingredient decoder, and sign up to a newsletter. Calm sage and olive design with rippling-water imagery.">
<meta name="description" content="{html.escape(description)}">
{canonical}
<meta property="og:site_name" content="{SITE['name']}">
<meta property="og:title" content="{html.escape(title)}">
<meta property="og:description" content="{html.escape(description)}">
<meta property="og:type" content="{kind}">
<meta property="og:image" content="{share_url(share, up)}">
<meta property="og:image:width" content="1200"><meta property="og:image:height" content="630">
<meta name="twitter:card" content="summary_large_image">
<meta name="twitter:image" content="{share_url(share, up)}">
<meta name="theme-color" content="#4c583e">
<link rel="icon" href="{up}favicon.svg" type="image/svg+xml">
{FONTS}
<link rel="stylesheet" href="{up}assets/style.css">
{extra_head}
</head>
<body>
<a class="skip" href="#main">Skip to content</a>
<header class="top"><div class="wrap">
<a class="brand" href="{up}index.html" aria-label="{SITE['name']} home">{MONOGRAM}</a>
<nav class="nav" aria-label="Main">{nav_html}</nav>
</div></header>
<main id="main">
{body}
</main>
<footer class="foot"><div class="wrap">
<div class="fbrand">{WORDMARK}<p>{SITE['name']} is for education and isn't medical advice. Please speak to your GP or a qualified practitioner about your own health, especially in pregnancy.</p></div>
<nav aria-label="Footer"><a href="{up}articles/index.html">Articles</a><a href="{up}research.html">Research library</a><a href="{up}decoder.html">Label decoder</a><a href="{up}about.html">About</a><a href="{up}index.html#newsletter">Newsletter</a></nav>
</div></footer>
<script src="{up}assets/site.js" defer></script>
</body>
</html>
'''


def share_url(name, up):
    """Share images need a full web address; until site_url is set they fall back to a relative path."""
    if not (ROOT / 'assets' / 'share' / f'{name}.jpg').exists():
        name = 'site'
    rel = f'assets/share/{name}.jpg'
    return f"{SITE['site_url'].rstrip('/')}/{rel}" if SITE['site_url'] else f'{up}{rel}'


def image_info(a):
    """An article's photo is assets/articles/<slug>.jpg (plus <slug>-800.jpg for phones), if present."""
    big = ROOT / 'assets' / 'articles' / f"{a['slug']}.jpg"
    if not big.exists():
        return None
    small = big.with_name(f"{a['slug']}-800.jpg")
    return {'big': f"assets/articles/{a['slug']}.jpg",
            'small': f"assets/articles/{a['slug']}-800.jpg" if small.exists() else None,
            'alt': a.get('image_alt', '')}


def img_tag(info, up, cls, sizes):
    srcset = f' srcset="{up}{info["small"]} 800w, {up}{info["big"]} 1600w" sizes="{sizes}"' if info['small'] else ''
    return f'<img class="{cls}" src="{up}{info["big"]}"{srcset} alt="{html.escape(info["alt"])}" loading="lazy" decoding="async">'


def card(a, up):
    info = image_info(a)
    pic = f'<div class="card-img">{img_tag(info, up, "", "(max-width: 700px) 92vw, 380px")}</div>' if info else ''
    return f'''<a class="card{' has-img' if info else ''}" href="{up}articles/{a['slug']}.html">
{pic}<div class="card-body"><span class="cat">{html.escape(a['category'])}</span>
<h3>{html.escape(a['title'])}</h3>
<p>{html.escape(a['description'])}</p>
<div class="meta"><span>{a['minutes']} min read</span><span>{len(a['sources'])} sources</span>{f'<span class="upd">Updated {nice_date(a["updated"])}</span>' if a.get('updated') else ''}</div>
</div></a>'''


SIGNUP = '''<section class="band alt" id="newsletter"><div class="wrap sign">
<div><h2>The Gaia newsletter</h2><p>New articles and research updates, straight to your inbox. No spam, and you can leave whenever you like.</p></div>
<form class="signup" name="newsletter" method="POST" data-netlify="true" netlify-honeypot="company">
<input type="hidden" name="form-name" value="newsletter">
<p hidden><label>Leave this empty <input name="company"></label></p>
<label class="skip" for="email">Email address</label>
<input id="email" type="email" name="email" placeholder="Your email address" autocomplete="email" required>
<button class="btn" type="submit">Subscribe</button>
<p class="privacy">I'll only use your email to send the Gaia newsletter. You can unsubscribe at any time, and I'll never share or sell your details.</p>
<p class="note" role="status"></p>
</form>
</div></section>'''


GLANCE_LEVELS = {
    'Strong': 'Consistent findings from several studies, reviews or official bodies.',
    'Mixed': 'Studies disagree, or the effect depends on how something is used.',
    'Emerging': 'Early, small or single studies, or a question not yet measured.',
    'Limited': 'Little good evidence for the claim.',
}


def glance_box(a):
    note = '<p class="glance-note">Every claim in this article comes from a source listed at the end, and I update articles as the research moves on.</p>'
    if not a.get('glance'):
        return f'<div class="evidence">{ICONS["source"]}<p>Every claim here comes from a source listed at the end. Where the evidence is mixed or still emerging, I say so, and I update articles as the research moves on.</p></div>'
    items = ''.join(f'<li><span class="ev {lvl.lower()}" title="{html.escape(GLANCE_LEVELS.get(lvl, ""))}">{html.escape(lvl)}</span><span>{inline(w)}</span></li>' for lvl, w in a['glance'])
    key = ''.join(f'<span><b class="ev {k.lower()}">{k}</b> {html.escape(v)}</span>' for k, v in GLANCE_LEVELS.items())
    return f'''<aside class="glance" aria-labelledby="glance-h"><h2 id="glance-h">Evidence at a glance</h2>
<ul>{items}</ul>
<details class="glance-key"><summary>What the labels mean</summary><div>{key}</div></details>
{note}</aside>'''


# ---------- research library ----------

def write_research(articles):
    cat = research.build_catalogue(articles)
    topics = {}
    types = {}
    for r in cat:
        for tp in r['topics']:
            topics[tp] = topics.get(tp, 0) + 1
        types[r['type']] = types.get(r['type'], 0) + 1
    topic_order = sorted(topics, key=lambda k: (k == 'General', -topics[k], k))
    type_order = [k for k in research.TYPE_ORDER if k in types]
    years = [r['year'] for r in cat if r['year']]
    papers = types.get('Research paper', 0) + types.get('Review', 0)
    def chip(group, name, n):
        return f'<button type="button" class="chip" data-{group}="{html.escape(name)}" aria-pressed="false">{html.escape(name)} <span>{n}</span></button>'
    rows = []
    for r in cat:
        link = ''
        if r['url']:
            host = re.sub(r'^www\.', '', r['url'].split('/')[2])
            link = f'<a class="src-link" href="{html.escape(r["url"])}" rel="noopener">{html.escape(host)}&nbsp;↗</a>'
        cited = ', '.join(f'<a href="articles/{c["slug"]}.html">{html.escape(c["title"])}</a>' for c in r['cited'])
        tags = ''.join(f'<span class="tag">{html.escape(tp)}</span>' for tp in r['topics'])
        year = f'<span class="yr">{r["year"]}</span>' if r['year'] else ''
        search_text = ' '.join([r['text'], r['type'], ' '.join(r['topics']), ' '.join(c['title'] for c in r['cited'])]).lower()
        rows.append(f'''<li class="src" data-topics="{html.escape('|'.join(r['topics']))}" data-type="{html.escape(r['type'])}" data-year="{r['year'] or 0}" data-text="{html.escape(search_text)}">
<div class="src-main"><p class="src-title">{inline(r['text'])}</p>
<div class="src-meta"><span class="badge">{html.escape(r['type'])}</span>{year}{tags}</div>
<p class="cited">Cited in {cited}</p></div>{link}</li>''')
    body = f'''<header class="article-head"><div class="wrap"><div class="inner">
<h1>Research library</h1>
<p class="dek">Every source behind every Gaia article, in one place: {len(cat)} references across {len(articles)} articles, tagged by topic and type. Search it, filter it, and read the originals.</p>
</div>
<dl class="stats"><div><dt>Sources</dt><dd>{len(cat)}</dd></div><div><dt>Studies and reviews</dt><dd>{papers}</dd></div><div><dt>Regulators and official bodies</dt><dd>{types.get('Regulator & official', 0)}</dd></div><div><dt>Years covered</dt><dd>{min(years)}–{max(years)}</dd></div></dl>
</div></header>
<section class="band lib"><div class="wrap">
<div class="controls">
<label class="search"><span class="skip">Search the library</span><input id="lib-q" type="search" placeholder="Search by author, organisation, chemical or article" autocomplete="off"></label>
<div class="chips" role="group" aria-label="Filter by topic"><b>Topic</b>{''.join(chip('topic', k, topics[k]) for k in topic_order)}</div>
<div class="chips" role="group" aria-label="Filter by type"><b>Type</b>{''.join(chip('type', k, types[k]) for k in type_order)}</div>
<div class="bar"><p id="lib-count" role="status">Showing all {len(cat)} sources</p>
<label class="sort">Sort <select id="lib-sort"><option value="az">A to Z</option><option value="new">Newest first</option><option value="old">Oldest first</option></select></label>
<button type="button" class="btn ghost small" id="lib-clear" hidden>Clear filters</button></div>
</div>
<ol class="lib-list" id="lib-list">{''.join(rows)}</ol>
<p class="empty" id="lib-empty" hidden>No sources match those filters. Try fewer filters or a different word.</p>
<p class="method">How tagging works: topics and types are assigned by simple, published rules (keywords in each citation and the kind of website it links to), so the same source is always tagged the same way. <a href="{SITE.get('repo', '')}/blob/main/research.py" rel="noopener">See the rules on GitHub&nbsp;↗</a></p>
</div></section>'''
    (OUT / 'research.html').write_text(page(
        title='Research library',
        description=f'Every source behind every Gaia article: {len(cat)} studies, reviews, regulator reports and more, tagged by topic and type.',
        body=body, path='research', depth=0, current='research', share='research'))


# ---------- label decoder ----------

DECODER_EXAMPLES = [
    ('Everyday liquid detergent', 'Aqua, Sodium Laureth Sulfate, C12-15 Pareth-7, Sodium Citrate, Parfum, Optical Brightener, Benzisothiazolinone, Methylisothiazolinone, Limonene, Linalool, Colorant'),
    ('Fragrance-free detergent', 'Water, Sodium Coco Sulfate, Sodium Carbonate, Sodium Citrate, Glycerin, Sodium Percarbonate'),
    ('Fabric softener', 'Aqua, Dialkyl Ester Ammonium Methosulfate, Esterquat, Parfum, Formic Acid, Colorant, Benzisothiazolinone, Hexyl Cinnamal, Linalool'),
    ('Bag of crisps', 'Potatoes, Sunflower Oil (30%), Rapeseed Oil, Salt, Flavouring'),
    ('Frying pan box', 'Aluminium body with PTFE non-stick coating. PFOA-free. Stainless steel handle. Suitable for all hobs.'),
]


def write_decoder(articles):
    by_slug = {a['slug']: a for a in articles}
    entries = json.loads((ROOT / 'content' / 'decoder.json').read_text())
    for e in entries:
        a = by_slug.get(e['article'])
        e['href'] = f"articles/{e['article']}.html#{slugify(e['section'])}"
        e['articleTitle'] = a['title'] if a else e['article']
    data = json.dumps(entries, ensure_ascii=False).replace('</', '<\\/')
    examples = ''.join(f'<button type="button" class="chip ex" data-example="{html.escape(v)}">{html.escape(k)}</button>' for k, v in DECODER_EXAMPLES)
    legend = [('watch', 'Worth watching', 'Gaia\'s articles flag a real concern.'),
              ('allergen', 'Known allergen', 'Must be named on labels; can trigger skin allergy.'),
              ('aware', 'Good to know', 'Context worth understanding, rather than a red flag.'),
              ('good', 'Gentler choice', 'An option Gaia suggests.')]
    legend_html = ''.join(f'<li><span class="lvl {k}">{n}</span>{d}</li>' for k, n, d in legend)
    body = f'''<header class="article-head"><div class="wrap"><div class="inner">
<h1>Label decoder</h1>
<p class="dek">Paste the ingredients from a laundry product, a food packet or a cookware box. The decoder highlights anything Gaia has written about, explains it in plain English, and links you to the research.</p>
</div></div></header>
<section class="band decoder" id="decoder"><div class="wrap dec-grid">
<div class="dec-input">
<label for="dec-text" class="dec-label">Ingredients or label text</label>
<textarea id="dec-text" rows="7" placeholder="e.g. Aqua, Sodium Laureth Sulfate, Parfum, Limonene…" spellcheck="false"></textarea>
<div class="chips ex-row"><b>Try an example</b>{examples}</div>
<p class="ex-note">Examples are typical labels written for illustration, not specific brands.</p>
<ul class="legend">{legend_html}</ul>
</div>
<div class="dec-out" aria-live="polite">
<div id="dec-empty" class="dec-empty"><p><strong>Paste a label to begin,</strong> or try one of the examples.</p><p>Everything runs in your browser. Nothing you paste is sent anywhere.</p></div>
<div id="dec-results" hidden>
<h2 class="dec-h">Your label</h2>
<p class="dec-summary" id="dec-summary"></p>
<div class="dec-label-view" id="dec-view"></div>
<h2 class="dec-h">What Gaia has found</h2>
<ol class="dec-cards" id="dec-cards"></ol>
<p class="dec-none" id="dec-none" hidden>Nothing here matches the ingredients Gaia has written about yet. That isn't a safety verdict: it just means none of these are covered in the articles so far.</p>
</div>
</div>
</div>
<div class="wrap"><p class="disclaimer dec-disc">The decoder only knows what's printed on the label and what Gaia's articles cover. It doesn't judge whether a product is safe, and a single word like "parfum" can stand for many undisclosed ingredients. If you have an allergy or a skin condition, check with your GP or pharmacist.</p></div>
</section>
<script type="application/json" id="decoder-data">{data}</script>'''
    (OUT / 'decoder.html').write_text(page(
        title='Label decoder',
        description='Paste the ingredients from a detergent, food packet or cookware box and see what Gaia\'s research says about each one.',
        body=body, path='decoder', depth=0, current='decoder', share='decoder'))


# ---------- build ----------

def build():
    warn = []
    if OUT.exists():
        shutil.rmtree(OUT)
    (OUT / 'articles').mkdir(parents=True)
    shutil.copytree(ROOT / 'assets', OUT / 'assets')
    shutil.copy(ROOT / 'favicon.svg', OUT / 'favicon.svg')

    articles = []
    for p in sorted((ROOT / 'content' / 'articles').glob('*.md')):
        a = parse(p)
        if a.get('draft') == 'true':
            continue
        a['body'] = clean(a['body'], a['slug'], warn)
        a['html'], a['toc'] = render(a['body'])
        a['minutes'] = max(1, math.ceil(len(a['body'].split()) / 220))
        articles.append(a)
    articles.sort(key=lambda a: (a['published'], a['title']), reverse=True)

    # article pages
    for a in articles:
        others = [o for o in articles if o is not a][:3]
        toc = ''.join(f'<a href="#{i}">{html.escape(t)}</a>' for i, t in a['toc'])
        sources = ''.join(source_item(s) for s in a['sources'])
        updated = f'<span>Updated {nice_date(a["updated"])}</span>' if a.get('updated') else ''
        version = f'<span><a href="#history">Version {a["version"]}</a></span>'
        tcount = {}
        for s in a['sources']:
            for tp in research.topics_for(s):
                if tp != 'General':
                    tcount[tp] = tcount.get(tp, 0) + 1
        top = sorted(tcount, key=lambda k: -tcount[k])[:5]
        topic_links = ('<span class="topic-row">Explore these topics in the library: ' + ''.join(
            f'<a class="tag" href="../research.html#topic-{slugify(tp)}">{html.escape(tp)}</a>' for tp in top) + '</span>') if top else ''
        steps = [(f'Version {a["version"] - i}', d, inline(w)) for i, (d, w) in enumerate(a['updates'])]
        steps.append(('Version 1', a['published'], 'First published.'))
        timeline = ''.join(f'<li><span class="v">{v}</span> <time datetime="{d}">{nice_date(d)}</time><p>{w}</p></li>' for v, d, w in steps)
        git = f'<p class="hist-git">Every edit to this article, however small, is public: <a href="{SITE["repo"]}/commits/main/content/articles/{a["slug"]}.md" rel="noopener">see the full edit history on GitHub&nbsp;↗</a></p>' if SITE.get('repo') else ''
        history = f'''<section class="history" id="history"><h2>Update history</h2>
<p class="hist-intro">Research moves on, so I revise articles when the evidence changes and log each revision here.</p>
<ol class="timeline">{timeline}</ol>{git}</section>'''
        schema = {
            '@context': 'https://schema.org', '@type': 'Article', 'headline': a['title'],
            'description': a['description'], 'datePublished': a['published'],
            'dateModified': a.get('updated', a['published']),
            'author': {'@type': 'Person', 'name': SITE['author']},
            'publisher': {'@type': 'Organization', 'name': SITE['name']},
            'citation': [re.search(r'https?://\S+$', s).group(0) for s in a['sources'] if re.search(r'https?://\S+$', s)],
        }
        info = image_info(a)
        head_img = img_tag(info, '../', 'head-bg', '100vw').replace(' loading="lazy"', '') if info else ''
        credit = ''
        if info and a.get('image_credit'):
            c = html.escape(a['image_credit'])
            credit = f'<p class="credit"><a href="{html.escape(a["image_credit_url"])}" rel="noopener">{c}</a></p>' if a.get('image_credit_url') else f'<p class="credit">{c}</p>'
        body = f'''<header class="article-head{' has-img' if info else ''}">{head_img}<div class="wrap"><div class="inner">
<div class="crumb"><a href="index.html">Articles</a> · {html.escape(a['category'])}</div>
<h1>{html.escape(a['title'])}</h1>
<p class="dek">{html.escape(a['description'])}</p>
<div class="meta"><span>By {SITE['author']}</span><span>{nice_date(a['published'])}</span>{updated}{version}<span>{a['minutes']} min read</span><span><a href="#sources">{len(a['sources'])} sources</a></span></div>
</div></div>{credit}</header>
<div class="wrap layout">
<article class="prose">
{glance_box(a)}
{a['html']}
{history}
<details class="sources" id="sources" open><summary>Sources <span>{len(a['sources'])} references</span></summary><ol>{sources}</ol><p class="lib-link">{topic_links}<a href="../research.html">Browse every Gaia source in the research library&nbsp;→</a></p></details>
<p class="disclaimer">This article is for education, not medical advice. If you have a health condition, are pregnant or are making changes for a baby, talk to your GP or a qualified practitioner.</p>
</article>
<aside class="toc" aria-label="On this page"><b>On this page</b>{toc}<a href="#history">Update history</a><a href="#sources">Sources</a></aside>
</div>
<section class="band alt"><div class="wrap"><div class="head"><h2>Keep reading</h2></div>
<div class="cards">{''.join(card(o, '../') for o in others)}</div></div></section>'''
        ld = f'<script type="application/ld+json">{json.dumps(schema, ensure_ascii=False)}</script>'
        (OUT / 'articles' / f'{a["slug"]}.html').write_text(
            page(title=a['title'], description=a['description'], body=body, path=f'articles/{a["slug"]}', depth=1, current='articles', extra_head=ld, share=a['slug'], kind='article'))

    # articles index
    body = f'''<header class="article-head"><div class="wrap"><div class="inner">
<h1>Articles</h1><p class="dek">Researched writing on women's health, nutrition and the everyday exposures in our homes, with every source listed.</p>
</div></div></header>
<section class="band"><div class="wrap"><div class="cards">{''.join(card(a, '../') for a in articles)}</div></div></section>'''
    (OUT / 'articles' / 'index.html').write_text(
        page(title='Articles', description='All Gaia articles on women\'s health, nutrition and everyday exposures.', body=body, path='articles/', depth=1, current='articles'))

    # home
    principles = [
        ('source', 'Sources on every claim', 'Each article ends with its full reference list: studies, regulators and reviews, linked so you can read them yourself.'),
        ('scale', 'Clear about certainty', 'I separate what is well established from what is still emerging, and say plainly where the evidence is weak.'),
        ('renew', 'Updated as research moves', 'Science changes. When new evidence comes out, articles are revised and the change is noted.'),
    ]
    p_html = ''.join(f'<div>{ICONS[i]}<h3>{t}</h3><p>{d}</p></div>' for i, t, d in principles)
    body = f'''<section class="hero">
<img class="hero-bg" src="assets/hero-bg.jpg" srcset="assets/hero-bg-800.jpg 800w, assets/hero-bg.jpg 1563w" sizes="100vw" alt="" width="1563" height="1563">
<div class="wrap">
<h1><span class="vh">{SITE['name']}</span>{WORDMARK}</h1>
<p class="lede">{html.escape(SITE['tagline'])}</p>
<div class="row"><a class="btn light" href="articles/index.html">Read the articles</a><a class="btn ghost light" href="#newsletter">Get the newsletter</a></div>
</div></section>
<section class="band"><div class="wrap"><div class="head"><h2>Latest articles</h2><a href="articles/index.html">All articles</a></div>
<div class="cards">{''.join(card(a, '') for a in articles[:6])}</div></div></section>
<section class="band alt"><div class="wrap"><div class="head"><h2>How I research</h2><a href="research.html">Browse the research library</a></div><div class="principles">{p_html}</div></div></section>
<section class="band promo"><div class="wrap promo-grid">
<div><h2>Not sure what's on the label?</h2><p>Paste the ingredients from your detergent, a food packet or a new pan, and the label decoder explains what each one is and what the research says.</p></div>
<a class="btn" href="decoder.html">Try the label decoder</a>
</div></section>
{SIGNUP.replace('band alt', 'band alt')}'''
    (OUT / 'index.html').write_text(page(title=SITE['name'], description=SITE['tagline'], body=body, path='', depth=0))

    # research library
    write_research(articles)

    # label decoder
    write_decoder(articles)

    # about
    about = (ROOT / 'content' / 'about.md').read_text()
    about_html, _ = render(clean(about, 'about', warn))
    body = f'<div class="wrap"><div class="page"><h1>About</h1>{about_html}</div></div>{SIGNUP}'
    (OUT / 'about.html').write_text(page(title='About', description=f'About {SITE["name"]} and why I write it.', body=body, path='about', depth=0, current='about'))

    # 404, robots, sitemap
    body = '<div class="wrap"><div class="page"><h1>Page not found</h1><p>That page doesn\'t exist, or it has moved. <a href="/articles/">Browse all articles</a>.</p></div></div>'
    (OUT / '404.html').write_text(page(title='Page not found', description='Page not found.', body=body, path='404', depth=0).replace('href="assets/', 'href="/assets/').replace('src="assets/', 'src="/assets/'))
    robots = 'User-agent: *\nAllow: /\n'
    if SITE['site_url']:
        base = SITE['site_url'].rstrip('/')
        urls = ['', 'articles/', 'about'] + [f'articles/{a["slug"]}' for a in articles]
        (OUT / 'sitemap.xml').write_text('<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
                                         + ''.join(f'<url><loc>{base}/{u}</loc></url>\n' for u in urls) + '</urlset>\n')
        robots += f'Sitemap: {base}/sitemap.xml\n'
    else:
        warn.append('site.json has no site_url yet, so canonical links and sitemap.xml were skipped')
    (OUT / 'robots.txt').write_text(robots)

    print(f'Built {len(articles)} articles into {OUT.relative_to(ROOT)}/')
    for w in warn:
        print('  note:', w)


if __name__ == '__main__':
    build()
