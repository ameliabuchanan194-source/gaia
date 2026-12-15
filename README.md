# Gaia

An evidence-based women's health and holistic nutrition blog by Amelia.

## How it works

- Articles are written in `content/articles/*.md` (simple Markdown with a short header block: title, slug, description, category, published date, optional `updated` date).
- `python3 build.py` turns them into the finished website in `public/`. No installs needed.
- The site is hosted as static files (Netlify settings are in `netlify.toml`).

## Editorial rules built into the site

- Every article ends with its full source list, and the source count is shown on each article card.
- A sentence marked `[REF needed]` is held back from the published page until it has a source.
- Notes to self such as `[YOUR VIEW: ...]` are never published.
- Versioned updates: add a line `update: YYYY-MM-DD | what changed and why` to an article's header block. Each one bumps the version number, appears in the article's Update history timeline, and the timeline links to the article's full edit history on GitHub.

## SEO

Meta descriptions, Open Graph tags, Article structured data (with citations), robots.txt, and a sitemap plus canonical links once `site_url` is set in `site.json`.

## Research library

`research.html` gathers every source from every article into one searchable catalogue, de-duplicated across articles. Each source is tagged by topic and by type (research paper, review, regulator, industry, press, book) using the published rules in `research.py`, and links back to the articles that cite it. Article pages link into the library pre-filtered by topic (for example `research.html#topic-phthalates`).

## Label decoder

`decoder.html` lets readers paste an ingredient list (laundry products, food packets, cookware boxes). Each ingredient is matched against `content/decoder.json`, a plain list of patterns and notes drawn only from Gaia's articles, and linked to the relevant article section. Matching happens in the reader's browser; nothing is sent anywhere.

## Evidence at a glance

Add lines like `glance: Strong | takeaway` to an article's header block (levels: Strong, Mixed, Emerging, Limited). They appear as a summary box at the top of the article.

## Share previews

`python3 scripts/make_share_images.py` makes the 1200×630 images in `assets/share/` used when pages are shared on social media and messaging apps. Run it after adding an article or changing a title. Set `site_url` in `site.json` once the site has its address, so the images get full web addresses.
