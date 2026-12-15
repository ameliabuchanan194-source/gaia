"""The Gaia research library: every source from every article, tagged.

Tags are assigned by transparent rules below, so anyone reading the code can
see why a source got a tag. Add a topic by adding a line to TOPICS.
"""
import re

# Topic tags: (tag, regex matched against the source's citation text)
TOPICS = [
    ('PFAS & non-stick', r'pfas|pfoa|pfos|ptfe|perfluor|fluoro|teflon|genx|c8 |forever chemical|non-stick|nonstick|dupont|bilott|plunkett'),
    ('Cookware', r'cookware|stainless steel|cast iron|frying|pan\b|pans\b|teflon'),
    ('Phthalates', r'phthalate'),
    ('Hormone disruptors', r'endocrine|hormone|bisphenol|phthalate|anogenital|reproductive'),
    ('Fragrance & allergy', r'fragrance|perfume|\bscent|musk|hhcb|galaxolide|linalool|limonene|lavender|allerg|sensiti[sz]|contact dermatitis|methylisothiazolinone|essential oil'),
    ('Skin & eczema', r'eczema|dermatitis|skin|dermal'),
    ('Laundry & cleaning', r'laundry|detergent|washing|dryer|drycleaner|dry cleaning|perchloroethylene|fabric|textile|softening|bleach|vinegar|brightener|whitening agent|home-care|peroxide|cleaning|quaternary|dioxane'),
    ('Pregnancy & babies', r'pregnan|prenatal|newborn|infant|baby|babies|birth|fragile beginnings|children'),
    ('Fats & oils', r'(?<!essential )(?<!lavender )oils?\b(?! chemists)|fat\b|fats\b|fatty|lipid|omega|linoleic|crisco|palm|hexane|coconut|butter|margarine|trans |beef'),
    ('Omega-3 & omega-6', r'omega|linoleic|fatty acid'),
    ('Heart health', r'cardiovascular|cholesterol|heart|mortality'),
    ('Cancer', r'carcinogen|cancer|iarc|genotoxic'),
    ('Preservatives', r'formaldehyde|methylisothiazolinone|preservative'),
    ('Processed food', r'processed food|ultra-processed'),
    ('Microplastics', r'microplastic|nanoplastic|plastic particle'),
    ('Greenwashing & regulation', r'green claim|greenwash|regulation|ban|restriction|reach|delegated|risk determination|limits|legislation|state-by-state|annex'),
    ('Pets', r'pet\b|pets\b|animals|veterinary|aspca'),
]

GOV = r'\.gov\b|\.gov/|europa\.eu|efsa|echa\.|iarc|who\.int|bfr\.bund|hse\.gov|legislation\.gov|oecd\.org|unicef|health\.ec|eur-lex|itrcweb|dec\.ny|healthvermont|biomonitoring\.ca'
RESEARCH_HOSTS = r'pubmed|pmc\.ncbi|doi\.org|springer|elifesciences|sciencedirect|medicaljournals|discovery\.ucl|discovery\.dundee|scholarworks|hal\.univ|doaj|hero\.epa'
INDUSTRY = r'procter|info-pg|bosch|maytag|whirlpool|heraproject|univar|aocs|patent|uspto|ppubs'

TYPE_ORDER = ['Research paper', 'Review', 'Regulator & official', 'Industry & patents', 'Press & guides', 'Book']


def source_type(text, url):
    t = text.lower()
    u = (url or '').lower()
    if not url:
        if re.search(r'scribner|penguin|harper|random house|publishing|university press', t):
            return 'Book'
        if re.search(r'journal|et al\.|environmental research|perspectives|\d+\(\d+\)', t):
            return 'Review' if re.search(r'review', t) else 'Research paper'
        return 'Press & guides'
    if re.search(INDUSTRY, u) or re.search(r'\bpatent\b', t):
        return 'Industry & patents'
    is_paper = re.search(RESEARCH_HOSTS, u) or re.search(r'journal|et al\.', t)
    if re.search(r'cochrane|systematic review|meta-analysis|\breview\b', t) and (is_paper or 'cochrane' in u):
        return 'Review'
    if re.search(GOV, u) and not re.search(r'pubmed|pmc\.ncbi|hero\.epa', u):
        return 'Regulator & official'
    if is_paper:
        return 'Research paper'
    return 'Press & guides'


def topics_for(text):
    t = ' ' + text.lower() + ' '
    tags = [name for name, rx in TOPICS if re.search(rx, t)]
    return tags or ['General']


def year_of(text):
    m = re.search(r'\((\d{4})\)', text) or re.search(r'\b(19[5-9]\d|20[0-3]\d)\b', text)
    return int(m.group(1)) if m else None


def build_catalogue(articles):
    """Return a list of source records, de-duplicated across articles."""
    items = {}
    for a in articles:
        for s in a['sources']:
            m = re.search(r'(https?://\S+)$', s)
            url = m.group(1) if m else None
            text = s[:m.start()].strip() if m else s
            key = (url or text).rstrip('/').lower()
            rec = items.get(key)
            if not rec:
                rec = items[key] = {'text': text, 'url': url, 'year': year_of(text),
                                    'type': source_type(text, url), 'topics': topics_for(text), 'cited': []}
            if a['slug'] not in [c['slug'] for c in rec['cited']]:
                rec['cited'].append({'slug': a['slug'], 'title': a['title']})
    out = list(items.values())
    out.sort(key=lambda r: r['text'].lower())
    return out
