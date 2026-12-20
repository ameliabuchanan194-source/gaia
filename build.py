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
WORDMARK = (ROOT / 'assets' / 'logo.svg').read_text().replace('<svg ', '<svg class="wordmark" aria-hidden="true" focusable="false" ', 1)
ICON_G = (ROOT / 'assets' / 'icon-g.svg').read_text().replace('<svg ', '<svg class="icon-g" aria-hidden="true" focusable="false" ', 1)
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
    def drop_held(m):
        warn.append(f'{slug}: held back a point until it is sourced or cut: "{m.group(0).strip()[:90]}..."')
        return ''
    text = re.sub(r'(?m)^(?:- )?\[HOLD\][^\n]*\n?', drop_held, text)
    def drop_sentence(m):
        warn.append(f'{slug}: held back unsourced sentence: "{m.group(0).strip()[:90]}..."')
        return ''
    text = re.sub(r'[^.!?\n]*[.!?]?[ \t]*\[REF needed[^\]]*\][.!?]?', drop_sentence, text)

    def drop_note(m):
        warn.append(f'{slug}: left out note to self: {m.group(0)[:90]}...')
        return ''
    text = re.sub(r'\s*\[(?:YOUR VIEW|NOTE|TODO|REF optional)[^\]]*\]', drop_note, text)
    return re.sub(r'[ \t]+\n', '\n', text)


def inline(s):
    s = html.escape(s, quote=False)
    s = re.sub(r'\*\*(.+?)\*\*', r'<strong>\1</strong>', s)
    s = re.sub(r'(?<![\w*])\*(?!\s)(.+?)(?<!\s)\*(?![\w*])', r'<em>\1</em>', s)
    s = re.sub(r'\[([^\]]+)\]\(((?:https?://|[\w./-]+\.html|#)[^)\s]*)\)', r'<a href="\2">\1</a>', s)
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
        elif all(l.startswith('> ') for l in block.splitlines()):
            text = ' '.join(l[2:] for l in block.splitlines())
            mid = re.match(r'\{#([\w-]+)\}\s*', text)
            idattr = f' id="{mid.group(1)}"' if mid else ''
            if mid:
                text = text[mid.end():]
            out.append(f'<aside class="update-note"{idattr}><p>{inline(text)}</p></aside>')
        elif all(re.match(r'\d+\. ', l) for l in block.splitlines()):
            items = ''.join(f'<li>{inline(re.sub(r"^\d+\. ", "", l))}</li>' for l in block.splitlines())
            out.append(f'<ol>{items}</ol>')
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
    nav = [('Articles', 'articles/index.html', 'articles'), ('Recipes', 'recipes.html', 'recipes'), ('Research', 'research.html', 'research'), ('About', 'about.html', 'about')]
    nav_html = ''.join(f'<a href="{up}{href}"{" aria-current=page" if key == current else ""}>{label}</a>' for label, href, key in nav)
    return f'''<!DOCTYPE html>
<html lang="en-GB">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{html.escape(full_title)}</title>
<meta name="claude:search" content="Gaia, an evidence-based women's health and holistic nutrition blog. Readers browse researched articles on everyday chemical exposures and nutrition with evidence ratings and full source lists, search a tagged research library and sign up to a newsletter. Calm sage and olive design with rippling-water imagery.">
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
<meta name="theme-color" content="#4F5740">
<link rel="icon" href="{up}favicon.svg?v=3" type="image/svg+xml">
<link rel="icon" href="{up}favicon-32.png?v=3" sizes="32x32" type="image/png">
<link rel="icon" href="{up}favicon-192.png?v=3" sizes="192x192" type="image/png">
<link rel="apple-touch-icon" href="{up}apple-touch-icon.png?v=3">
{FONTS}
<link rel="stylesheet" href="{up}assets/style.css">
{extra_head}
</head>
<body>
<a class="skip" href="#main">Skip to content</a>
<header class="top"><div class="wrap">
<a class="brand" href="{up}index.html" aria-label="{SITE['name']} home">{ICON_G}</a>
<nav class="nav" aria-label="Main">{nav_html}</nav>
</div></header>
<main id="main">
{body}
</main>
<footer class="foot"><div class="wrap">
<div class="fbrand">{WORDMARK}<p>{SITE['name']} is for education and isn't medical advice. Please speak to your GP or a qualified practitioner about your own health, especially in pregnancy.</p></div>
<nav aria-label="Footer"><a href="{up}articles/index.html">Articles</a><a href="{up}recipes.html">Recipes</a><a href="{up}research.html">Research library</a><a href="{up}about.html">About</a><a href="{up}index.html#newsletter">Newsletter</a></nav>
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
            'alt': a.get('image_alt', ''), 'focus': a.get('image_focus')}


def img_tag(info, up, cls, sizes):
    srcset = f' srcset="{up}{info["small"]} 800w, {up}{info["big"]} 1600w" sizes="{sizes}"' if info['small'] else ''
    focus = f' style="object-position:{html.escape(info["focus"])}"' if info.get('focus') else ''
    return f'<img class="{cls}" src="{up}{info["big"]}"{srcset} alt="{html.escape(info["alt"])}"{focus} loading="lazy" decoding="async">'


def card(a, up):
    info = image_info(a)
    pic = f'<div class="card-img">{img_tag(info, up, "", "(max-width: 700px) 92vw, 380px")}</div>' if info else ''
    return f'''<a class="card{' has-img' if info else ''}" href="{up}articles/{a['slug']}.html">
{pic}<div class="card-body"><span class="cat">{html.escape(a['category'])}</span>
<h3>{html.escape(a['title'])}</h3>
<p>{html.escape(a['description'])}</p>
<div class="meta"><span>{a['minutes']} min read</span><span>{len(a['sources'])} source{'' if len(a['sources'])==1 else 's'}</span>{f'<span class="upd">Updated {nice_date(a["updated"])}</span>' if a.get('updated') else ''}</div>
</div></a>'''


SIGNUP = '''<section class="band alt" id="newsletter"><div class="wrap sign">
<div><h2>The Gaia newsletter</h2><p>Be the first to read new articles, and to know when the research changes one.</p></div>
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
<p class="dek">A catalogue of all my sources in one place, tagged so you can search by topic or term and go straight to the research.</p>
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
        description=f'A catalogue of all {len(cat)} sources behind Gaia, tagged so you can search by topic or term and go straight to the research.',
        body=body, path='research', depth=0, current='research', share='research'))


# ---------- build ----------

def build():
    warn = []
    if OUT.exists():
        shutil.rmtree(OUT)
    (OUT / 'articles').mkdir(parents=True)
    shutil.copytree(ROOT / 'assets', OUT / 'assets')
    for _f in ('favicon.svg','favicon-32.png','favicon-192.png','apple-touch-icon.png'): shutil.copy(ROOT / _f, OUT / _f)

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
        others = [o for o in articles if o is not a and (o['category']=='Recipes')==(a['category']=='Recipes')][:3]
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
<div class="crumb">{'<a href="../recipes.html">Recipes</a>' if a['category']=='Recipes' else '<a href="index.html">Articles</a> · '+html.escape(a['category'])}</div>
<h1>{html.escape(a['title'])}</h1>
<p class="dek">{html.escape(a['description'])}</p>
<div class="meta"><span>By {SITE['author']}</span><span>{nice_date(a['published'])}</span>{updated}{version}<span>{a['minutes']} min read</span><span><a href="#sources">{len(a['sources'])} source{'' if len(a['sources'])==1 else 's'}</a></span></div>
</div></div>{credit}</header>
<div class="wrap layout">
<article class="prose">
<div class="evidence">{ICONS['source']}<p>The sources for this article are at the end. Where the evidence is mixed or still early, I&#39;ve said so.</p></div>
{a['html']}
{history}
<details class="sources" id="sources" open><summary>Sources <span>{len(a['sources'])} reference{'' if len(a['sources'])==1 else 's'}</span></summary><ol>{sources}</ol><p class="lib-link">{topic_links}<a href="../research.html">Browse every Gaia source in the research library&nbsp;→</a></p></details>
<p class="disclaimer">This article is for education, not medical advice. If you have a health condition, are pregnant or are making changes for a baby, talk to your GP or a qualified practitioner.</p>
</article>
<aside class="toc" aria-label="On this page"><b>On this page</b>{toc}<a href="#history">Update history</a><a href="#sources">Sources</a></aside>
</div>
<section class="band alt"><div class="wrap"><div class="head"><h2>Keep reading</h2></div>
<div class="cards">{''.join(card(o, '../') for o in others)}</div></div></section>'''
        ld = f'<script type="application/ld+json">{json.dumps(schema, ensure_ascii=False)}</script>'
        (OUT / 'articles' / f'{a["slug"]}.html').write_text(
            page(title=a['title'], description=a['description'], body=body, path=f'articles/{a["slug"]}', depth=1, current=('recipes' if a['category']=='Recipes' else 'articles'), extra_head=ld, share=a['slug'], kind='article'))

    # articles index
    body = f'''<header class="article-head"><div class="wrap"><div class="inner">
<h1>Articles</h1><p class="dek">Everything I&#39;ve written so far, with the sources at the end of each article.</p>
</div></div></header>
<section class="band"><div class="wrap"><div class="cards">{''.join(card(a, '../') for a in articles if a['category'] != 'Recipes')}</div></div></section>'''
    (OUT / 'articles' / 'index.html').write_text(
        page(title='Articles', description='All Gaia articles on women\'s health, nutrition and everyday exposures.', body=body, path='articles/', depth=1, current='articles'))

    # recipes index
    body = f'''<header class="article-head"><div class="wrap"><div class="inner">
<h1>Recipes</h1><p class="dek">Simple, everyday meals cooked to get the most out of them: gentle on digestion, low in AGEs, and made with bone broth and good fats.</p>
</div></div></header>
<section class="band"><div class="wrap"><div class="cards">{''.join(card(a, '') for a in articles if a['category'] == 'Recipes')}</div></div></section>'''
    (OUT / 'recipes.html').write_text(
        page(title='Recipes', description='Simple, nutrient-dense everyday recipes from Gaia.', body=body, path='recipes', depth=0, current='recipes'))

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
<p class="headline">{html.escape(SITE['headline'])}</p>
<p class="lede">{html.escape(SITE['tagline'])}</p>
<div class="row"><a class="btn light" href="articles/index.html">Read the articles</a><a class="btn ghost light" href="#newsletter">Get the newsletter</a></div>
</div></section>
<section class="band"><div class="wrap"><div class="head"><h2>Latest articles</h2><a href="articles/index.html">All articles</a></div>
<div class="cards">{''.join(card(a, '') for a in articles[:6])}</div></div></section>
<section class="band alt"><div class="wrap"><div class="head"><h2>How I research</h2><a href="research.html">Browse the research library</a></div><p class="how-text">Health research can be overwhelming, and studies often contradict each other. I try to keep a balanced view, and every article links to the research behind it. The evidence is always evolving, so when it changes, I update the article and note what changed, as I did with my <a href="articles/non-stick-pans.html#ceramic-update">advice on ceramic pans</a>.</p></div></section>
{SIGNUP.replace('band alt', 'band')}'''
    (OUT / 'index.html').write_text(page(title=SITE['name'], description=SITE['headline']+' '+SITE['tagline'], body=body, path='', depth=0))

    # research library
    write_research(articles)


    # about
    about = (ROOT / 'content' / 'about.md').read_text()
    about_html, _ = render(clean(about, 'about', warn))
    body = f'<div class="wrap"><div class="page about"><h1>About</h1><div class="about-grid"><div class="about-text">{about_html}</div><img class="about-photo" src="assets/amelia.jpg" alt="Amelia Deer" width="720" height="900"></div></div></div>{SIGNUP}'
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
