#!/usr/bin/env python3
"""Make the 1200x630 share-preview images in assets/share/.

Run this after adding an article or changing a title:
    python3 scripts/make_share_images.py
It needs Playwright with Chromium installed (pip install playwright;
playwright install chromium). The website build itself does not need it.
"""
import asyncio
import base64
import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
import build  # noqa: E402

OUT = ROOT / 'assets' / 'share'
WORDMARK = (ROOT / 'assets' / 'wordmark.svg').read_text()
def data_uri(path):
    return 'data:image/jpeg;base64,' + base64.b64encode(path.read_bytes()).decode()


FONT_SERIF = '"Cormorant Garamond", Lora, Georgia, serif'
FONT_SANS = '"DM Sans", system-ui, sans-serif'


def article_card(a):
    img = data_uri(ROOT / 'assets' / 'articles' / f"{a['slug']}.jpg")
    title = build.html.escape(a['title'])
    size = 58 if len(a['title']) < 40 else 46 if len(a['title']) < 70 else 40
    return f'''<div class="card">
<div class="photo" style="background-image:url('{img}')"></div>
<div class="panel">
  <div class="wm">{WORDMARK}</div>
  <p class="cat">{build.html.escape(a['category'])}</p>
  <h1 style="font-size:{size}px">{title}</h1>
  <p class="meta">By {build.SITE['author']} · {len(a['sources'])} sources</p>
</div></div>'''


def page_card(label):
    img = data_uri(ROOT / 'assets' / 'hero-bg.jpg')
    sub = f'<p class="label">{build.html.escape(label)}</p>' if label else ''
    return f'''<div class="card plain" style="background-image:url('{img}')">
<div class="centre"><div class="wm big">{WORDMARK}</div>{sub}
<p class="tag">{build.html.escape(build.SITE['tagline'])}</p></div></div>'''


CSS = f'''
*{{box-sizing:border-box;margin:0}}
body{{width:1200px;height:630px;overflow:hidden}}
.card{{position:relative;width:1200px;height:630px;display:flex;font-family:{FONT_SANS};background:#4c583e}}
.photo{{position:absolute;right:0;top:0;width:520px;height:630px;background-size:cover;background-position:center}}
.photo::before{{content:"";position:absolute;inset:0;background:linear-gradient(90deg,#4c583e 0%,rgba(76,88,62,.35) 30%,rgba(76,88,62,0) 60%)}}
.panel{{position:relative;width:740px;padding:64px 56px 56px 72px;display:flex;flex-direction:column;color:#fff}}
.wm svg{{height:56px;width:auto;color:#fff;display:block}}
.cat{{margin-top:auto;font-size:22px;color:#daded8;letter-spacing:.01em}}
h1{{font-family:{FONT_SERIF};font-weight:600;line-height:1.06;margin:14px 0 22px;text-wrap:balance}}
.meta{{font-size:20px;color:#daded8}}
.plain{{background-size:cover;background-position:center 40%;align-items:center;justify-content:center}}
.plain::before{{content:"";position:absolute;inset:0;background:radial-gradient(ellipse at center,rgba(44,52,36,.5),rgba(44,52,36,.25) 70%)}}
.centre{{position:relative}}
.centre{{text-align:center;color:#fff;text-shadow:0 2px 18px rgba(44,52,36,.35)}}
.wm.big svg{{height:150px;margin:0 auto}}
.label{{font-family:{FONT_SERIF};font-weight:600;font-size:52px;margin-top:10px}}
.tag{{font-size:24px;max-width:760px;margin:16px auto 0;font-weight:500}}
'''


async def main():
    from playwright.async_api import async_playwright
    OUT.mkdir(parents=True, exist_ok=True)
    articles = [build.parse(p) for p in sorted((ROOT / 'content' / 'articles').glob('*.md'))]
    jobs = [(a['slug'], article_card(a)) for a in articles if (ROOT / 'assets' / 'articles' / f"{a['slug']}.jpg").exists()]
    jobs += [('site', page_card('')), ('research', page_card('Research library')), ('decoder', page_card('Label decoder'))]
    async with async_playwright() as p:
        kw = {'executable_path': '/usr/bin/google-chrome'} if pathlib.Path('/usr/bin/google-chrome').exists() else {}
        browser = await p.chromium.launch(args=['--no-sandbox'], **kw)
        page = await browser.new_page(viewport={'width': 1200, 'height': 630})
        for name, body in jobs:
            await page.set_content(f'<!DOCTYPE html><html><head><style>{CSS}</style></head><body>{body}</body></html>')
            await page.wait_for_timeout(250)
            await page.screenshot(path=str(OUT / f'{name}.jpg'), type='jpeg', quality=82)
            print('made', name)
        await browser.close()


if __name__ == '__main__':
    asyncio.run(main())
