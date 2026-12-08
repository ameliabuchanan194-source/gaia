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
- Adding `updated: YYYY-MM-DD` to an article shows an "Updated" date, for when new research changes the picture.

## SEO

Meta descriptions, Open Graph tags, Article structured data (with citations), robots.txt, and a sitemap plus canonical links once `site_url` is set in `site.json`.
