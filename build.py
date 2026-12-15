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


def sprig():
    """The hero illustration: a pressed olive sprig on a sage disc."""
    leaves = [
        # (x, y, angle, scale) along the stem
        (196, 330, -128, 1.05), (214, 300, -40, 1.0), (188, 282, -140, .95), (226, 254, -30, 1.0),
        (198, 232, -150, .92), (242, 208, -24, .95), (214, 186, -152, .88), (258, 168, -20, .9),
        (234, 146, -160, .82), (270, 128, -26, .8), (262, 104, -70, .72),
    ]
    use = ''.join(f'<use href="#lf" transform="translate({x} {y}) rotate({a}) scale({s})"/>' for x, y, a, s in leaves)
    return f'''<svg viewBox="0 0 440 440" role="img" aria-label="A pressed olive sprig">
<defs>
<radialGradient id="disc" cx="40%" cy="35%" r="70%"><stop offset="0" stop-color="var(--bg)"/><stop offset="1" stop-color="var(--paper-2)"/></radialGradient>
<linearGradient id="lg" x1="0" y1="0" x2="1" y2="0"><stop offset="0" stop-color="var(--olive)"/><stop offset=".6" stop-color="var(--leaf)"/><stop offset="1" stop-color="var(--leaf)" stop-opacity=".85"/></linearGradient>
<radialGradient id="fruit" cx="35%" cy="30%" r="70%"><stop offset="0" stop-color="var(--leaf)"/><stop offset="1" stop-color="var(--deep)"/></radialGradient>
<g id="lf"><path d="M0 0C20-13 62-14 92 0C62 14 20 13 0 0z" fill="url(#lg)"/><path d="M4 0C30-1 60-1 88 0" stroke="var(--bg)" stroke-opacity=".55" stroke-width="1.3" fill="none"/></g>
</defs>
<circle cx="220" cy="220" r="196" fill="url(#disc)"/>
<ellipse cx="226" cy="392" rx="120" ry="12" fill="var(--deep)" opacity=".08"/>
<path d="M180 380C196 320 214 270 236 220S268 140 266 92" stroke="var(--olive)" stroke-width="3.2" fill="none" stroke-linecap="round"/>
{use}
<ellipse cx="203" cy="262" rx="11" ry="14" fill="url(#fruit)" transform="rotate(-18 203 262)"/>
<ellipse cx="244" cy="190" rx="10" ry="13" fill="url(#fruit)" transform="rotate(14 244 190)"/>
<ellipse cx="226" cy="166" rx="8" ry="10.5" fill="url(#fruit)" transform="rotate(-10 226 166)"/>
</svg>'''


# ---------- content ----------

def parse(path):
    text = path.read_text()
    m = re.match(r'---\n(.*?)\n---\n(.*)', text, re.S)
    meta = dict(line.split(': ', 1) for line in m.group(1).splitlines() if ': ' in line)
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

def page(*, title, description, body, path, depth, current='', extra_head=''):
    up = '../' * depth
    full_title = title if title == SITE['name'] else f'{title} | {SITE["name"]}'
    canonical = f'<link rel="canonical" href="{SITE["site_url"].rstrip("/")}/{path}">' if SITE['site_url'] else ''
    nav = [('Articles', 'articles/index.html', 'articles'), ('About', 'about.html', 'about'), ('Newsletter', 'index.html#newsletter', 'news')]
    nav_html = ''.join(f'<a href="{up}{href}"{" aria-current=page" if key == current else ""}>{label}</a>' for label, href, key in nav)
    return f'''<!DOCTYPE html>
<html lang="en-GB">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{html.escape(full_title)}</title>
<meta name="claude:search" content="Gaia, an evidence-based women's health and holistic nutrition blog. Readers browse researched articles on everyday chemical exposures and nutrition, each with its full list of sources, and can sign up to a newsletter. Calm sage and olive botanical design, like a pressed-plant journal.">
<meta name="description" content="{html.escape(description)}">
{canonical}
<meta property="og:site_name" content="{SITE['name']}">
<meta property="og:title" content="{html.escape(title)}">
<meta property="og:description" content="{html.escape(description)}">
<meta name="theme-color" content="#4c583e">
<link rel="icon" href="{up}favicon.svg" type="image/svg+xml">
{FONTS}
<link rel="stylesheet" href="{up}assets/style.css">
{extra_head}
</head>
<body>
<a class="skip" href="#main">Skip to content</a>
<header class="top"><div class="wrap">
<a class="brand" href="{up}index.html" aria-label="{SITE['name']} home">{WORDMARK}</a>
<nav class="nav" aria-label="Main">{nav_html}</nav>
</div></header>
<main id="main">
{body}
</main>
<footer class="foot"><div class="wrap">
<div class="fbrand">{MONOGRAM}<p>{SITE['name']} is for education and isn't medical advice. Please speak to your GP or a qualified practitioner about your own health, especially in pregnancy.</p></div>
<nav aria-label="Footer"><a href="{up}articles/index.html">Articles</a><a href="{up}about.html">About</a><a href="{up}index.html#newsletter">Newsletter</a></nav>
</div></footer>
<script src="{up}assets/site.js" defer></script>
</body>
</html>
'''


def card(a, up):
    return f'''<a class="card" href="{up}articles/{a['slug']}.html">
<span class="cat">{html.escape(a['category'])}</span>
<h3>{html.escape(a['title'])}</h3>
<p>{html.escape(a['description'])}</p>
<div class="meta"><span>{a['minutes']} min read</span><span>{len(a['sources'])} sources</span></div>
</a>'''


SIGNUP = '''<section class="band alt" id="newsletter"><div class="wrap sign">
<div><h2>The Gaia newsletter</h2><p>New articles and research updates, straight to your inbox. No spam, and you can leave whenever you like.</p></div>
<form class="signup" name="newsletter" method="POST" data-netlify="true" netlify-honeypot="company">
<input type="hidden" name="form-name" value="newsletter">
<p hidden><label>Leave this empty <input name="company"></label></p>
<label class="skip" for="email">Email address</label>
<input id="email" type="email" name="email" placeholder="Your email address" autocomplete="email" required>
<button class="btn" type="submit">Subscribe</button>
<p class="note" role="status"></p>
</form>
</div></section>'''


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
        schema = {
            '@context': 'https://schema.org', '@type': 'Article', 'headline': a['title'],
            'description': a['description'], 'datePublished': a['published'],
            'dateModified': a.get('updated', a['published']),
            'author': {'@type': 'Person', 'name': SITE['author']},
            'publisher': {'@type': 'Organization', 'name': SITE['name']},
            'citation': [re.search(r'https?://\S+$', s).group(0) for s in a['sources'] if re.search(r'https?://\S+$', s)],
        }
        body = f'''<header class="article-head"><div class="wrap"><div class="inner">
<div class="crumb"><a href="index.html">Articles</a> · {html.escape(a['category'])}</div>
<h1>{html.escape(a['title'])}</h1>
<p class="dek">{html.escape(a['description'])}</p>
<div class="meta"><span>By {SITE['author']}</span><span>{nice_date(a['published'])}</span>{updated}<span>{a['minutes']} min read</span><span><a href="#sources">{len(a['sources'])} sources</a></span></div>
</div></div></header>
<div class="wrap layout">
<article class="prose">
<div class="evidence">{ICONS['source']}<p>Every claim here comes from a source listed at the end. Where the evidence is mixed or still emerging, I say so, and I update articles as the research moves on.</p></div>
{a['html']}
<details class="sources" id="sources" open><summary>Sources <span>{len(a['sources'])} references</span></summary><ol>{sources}</ol></details>
<p class="disclaimer">This article is for education, not medical advice. If you have a health condition, are pregnant or are making changes for a baby, talk to your GP or a qualified practitioner.</p>
</article>
<aside class="toc" aria-label="On this page"><b>On this page</b>{toc}<a href="#sources">Sources</a></aside>
</div>
<section class="band alt"><div class="wrap"><div class="head"><h2>Keep reading</h2></div>
<div class="cards">{''.join(card(o, '../') for o in others)}</div></div></section>'''
        ld = f'<script type="application/ld+json">{json.dumps(schema, ensure_ascii=False)}</script>'
        (OUT / 'articles' / f'{a["slug"]}.html').write_text(
            page(title=a['title'], description=a['description'], body=body, path=f'articles/{a["slug"]}', depth=1, current='articles', extra_head=ld))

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
    body = f'''<section class="hero"><div class="wrap">
<div><h1><span class="vh">{SITE['name']}</span>{WORDMARK}</h1><p class="lede">{html.escape(SITE['tagline'])}</p>
<div class="row"><a class="btn" href="articles/index.html">Read the articles</a><a class="btn ghost" href="#newsletter">Get the newsletter</a></div></div>
<div class="art">{sprig()}</div>
</div></section>
<section class="band"><div class="wrap"><div class="head"><h2>Latest articles</h2><a href="articles/index.html">All articles</a></div>
<div class="cards">{''.join(card(a, '') for a in articles[:6])}</div></div></section>
<section class="band alt"><div class="wrap"><div class="head"><h2>How I research</h2></div><div class="principles">{p_html}</div></div></section>
{SIGNUP.replace('band alt', 'band')}'''
    (OUT / 'index.html').write_text(page(title=SITE['name'], description=SITE['tagline'], body=body, path='', depth=0))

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
