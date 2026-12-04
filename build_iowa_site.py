#!/usr/bin/env python3
"""Build a static sample website for the Iowa Colony newsletter article.

Converts the verified Markdown article into a styled, readable news page and
pulls the live RSS items in as a sidebar "Local Wire" section.
"""
import os, re, json, html, shutil, subprocess, sys

D = "/home/markwilkinsjr/research/iowa_colony"
CANONICAL_BASE = "https://markwilkinsjr.github.io/iowa-colony-ledger/"

SITE = "/home/markwilkinsjr/iowa-colony-site"
IMG_OUT = f"{SITE}/assets/images"

# ---------------------------------------------------------------- article md
# Every article belongs to a CLUSTER. Clusters drive the hub pages, the nav,
# and the cross-links. Order within a cluster is the reading order.
#
#   ARTICLES = [ (slug, md_path, cluster, title_override), ... ]
#   CLUSTERS = { cluster: (display_name, blurb, accent) }

# The interlink map is the single source of truth for slugs, clusters,
# keywords and internal links. The builder reads it so the hub, the nav,
# the "Keep reading" block and the SEO metadata never drift.
sys.path.insert(0, "/home/markwilkinsjr")
from interlink_map import ARTICLES as IL_ARTICLES, CLUSTERS as IL_CLUSTERS, LINKS as IL_LINKS

KEYWORDS = {a["slug"]: ([a["primary"]] + a.get("secondary", [])) for a in IL_ARTICLES}
A_IMG = {}

CLUSTERS = {
    "iowa-colony": ("Iowa Colony", "The incorporated city in Brazoria County, on SH 288 south of Pearland.", "ic"),
    "canterra-creek": ("Canterra Creek", "380 acres on County Road 57 inside Iowa Colony city limits.", "cc"),
    "manvel": ("Manvel", "A Brazoria County city on SH 6, ten minutes up the corridor from Iowa Colony.", "mv"),
    "pearland": ("Pearland", "Three counties, one city. The biggest town on the 288.", "pl"),
    "new-homes": ("New Homes", "What is actually for sale, and who is building it.", "nh"),
}
# IL_CLUSTERS entries are (display_name, blurb); the builder wants a third
# accent slot. Normalize both shapes to 3-tuples.
for _k, _v in IL_CLUSTERS.items():
    if len(_v) == 2:
        CLUSTERS[_k] = (_v[0], _v[1], _k[:2])
CLUSTERS.update({_k: (_v[0], _v[1], _v[2] if len(_v) > 2 else _k[:2])
                  for _k, _v in IL_CLUSTERS.items()})

# slug -> markdown filename. Articles whose .md is missing are skipped at build
# time, so the map can list planned pages before they are written.
MD_NAMES = {
    "index": "iowa-colony-feature.md",
    "canterra": "canterra-creek-feature.md",
    "manvel": "manvel-feature.md",
    "manvel-high-school": "manvel-high-school-feature.md",
    "manvel-town-center": "manvel-town-center-feature.md",
    "manvel-homes-for-sale": "manvel-homes-for-sale-feature.md",
    "pomona-manvel": "pomona-manvel-feature.md",
    "manvel-jesus": "manvel-jesus-feature.md",
    "build-your-own-manvel": "build-your-own-manvel-feature.md",
    "is-manvel-safe": "is-manvel-safe-feature.md",
    "where-is-manvel": "where-is-manvel-feature.md",
    "is-manvel-good-place": "is-manvel-good-place-feature.md",
    "manvel-county": "manvel-county-feature.md",
    "pearland-isd": "pearland-isd-feature.md",
    "where-is-pearland": "where-is-pearland-feature.md",
    "pearland-to-houston": "pearland-to-houston-feature.md",
    "is-pearland-good-place": "is-pearland-good-place-feature.md",
    "new-homes-iowa-colony": "new-homes-iowa-colony-feature.md",
}

ARTICLES = [
    (a["slug"], f"{D}/{MD_NAMES[a['slug']]}", a["cluster"], a["title"])
    for a in IL_ARTICLES if a["slug"] in MD_NAMES
]

# Per-article page furniture.
KICKER = {}
BAND_H = {}
BAND_SUB = {}
STATS = {
  "index": [("12,891","Population"),("$144,092","Median household income"),
            ("47.6%","Households earning $150K+"),("$405,700","Median home value"),
            ("34.7","Median age"),("7.3","Square miles")],
  "canterra": [("380","Acres"),("850","Homes, phase one"),("$290s","Starting price"),
               ("3","Homebuilders"),("3","Lazy rivers in the Starwood network"),
               ("1","Future Alvin ISD school site")],
}

# Extra pages that are not articles (the "all stories" hub).
HUBS = ["hub"]


def inline(s):
    """Convert inline markdown to HTML, protecting code ticks."""
    s = html.escape(s)
    s = re.sub(r"`([^`]+)`", r"<code>\1</code>", s)
    s = re.sub(r"\*\*([^*]+)\*\*", r"<strong>\1</strong>", s)
    s = re.sub(r"(?<!\*)\*([^*]+)\*(?!\*)", r"<em>\1</em>", s)
    s = re.sub(r"\[([^\]]+)\]\(([^)]+)\)", r'<a href="\2" target="_blank" rel="noopener">\1</a>', s)
    return s


def build_blocks(text):
    out = []
    lines = text.split("\n")
    i = 0
    while i < len(lines):
        ln = lines[i]
        s = ln.strip()
        if not s:
            i += 1
            continue

        # image (+ optional credit line)
        m = re.match(r"^!\[([^\]]*)\]\(([^)]+)\)", s)
        if m:
            alt, src = m.group(1), m.group(2)
            credit = ""
            if i + 1 < len(lines) and lines[i + 1].strip().startswith("*") \
               and lines[i + 1].strip().endswith("*"):
                credit = lines[i + 1].strip().strip("*")
                i += 1
            out.append(
                f'<figure class="fig"><img src="assets/images/{os.path.basename(src)}" '
                f'alt="{html.escape(alt)}" loading="lazy">'
                f'<figcaption>{inline(credit)}</figcaption></figure>'
            )
            i += 1
            continue

        # newsletter call-to-action block:  :::cta  ...  :::
        if s.lower().startswith(":::cta"):
            i += 1
            cta = []
            while i < len(lines) and lines[i].strip().lower() != ":::":
                if lines[i].strip():
                    cta.append(lines[i].strip())
                i += 1
            i += 1
            head = ""
            rest = cta
            if cta and re.match(r"^\*\*(.+?)\*\*$", cta[0]):
                head = cta[0][2:-2]
                rest = cta[1:]
            body_html = "<br>".join(inline(x) for x in rest)
            out.append(
                '<div class="cta">'
                f'<p class="cta-h">{inline(head)}</p>' if head else ""
            )
            out[-1] = ('<div class="cta">'
                       + (f'<p class="cta-h">{inline(head)}</p>' if head else "")
                       + f'<p class="cta-b">{body_html}</p>'
                       + '</div>')
            continue

        # horizontal rule
        if re.fullmatch(r"-{3,}|_{3,}|\*{3,}", s):
            out.append('<hr class="rule">')
            i += 1
            continue

        # blockquote
        if s.startswith(">"):
            out.append(f'<blockquote>{inline(s.lstrip("> ").strip())}</blockquote>')
            i += 1
            continue

        # table
        if s.startswith("|"):
            rows = []
            while i < len(lines) and lines[i].strip().startswith("|"):
                cells = [c.strip() for c in lines[i].strip().strip("|").split("|")]
                if not all(re.fullmatch(r":?-{2,}:?", c) for c in cells):
                    rows.append(cells)
                i += 1
            if rows:
                head, bodyr = rows[0], rows[1:]
                th = "".join(f"<th>{inline(c)}</th>" for c in head)
                tr = "".join("<tr>" + "".join(f"<td>{inline(c)}</td>" for c in r) + "</tr>"
                             for r in bodyr)
                out.append(f'<div class="tablewrap"><table><thead><tr>{th}</tr></thead>'
                           f'<tbody>{tr}</tbody></table></div>')
            continue

        # heading
        m = re.match(r"^(#{1,4})\s+(.*)$", s)
        if m:
            lvl, txt = len(m.group(1)), m.group(2)
            out.append(f"<h{lvl}>{inline(txt)}</h{lvl}>")
            i += 1
            continue

        # paragraph (join soft-wrapped lines)
        para = [s]
        i += 1
        while i < len(lines):
            nx = lines[i].strip()
            if (not nx or nx.startswith(("#", "|", ">", "![")) or
                    re.match(r"^#{1,4}\s", nx)):
                break
            para.append(nx)
            i += 1
        out.append(f"<p>{inline(' '.join(para))}</p>")

    return "\n".join(out)


# ------------------------------------------------------------------- sources (now built per article)

# citation markers [1] -> superscript links
def linkify_refs(html_text):
    def repl(m):
        n = m.group(1)
        return (f'<a class="cite" href="#src-{n}" title="Source {n}">[{n}]</a>')
    return re.sub(r"\[(\d{1,2})\]", repl, html_text)

def article_meta():
    """Return {slug: (md_path, cluster, title)} for every article."""
    out = {}
    for slug, md, cluster, over in ARTICLES:
        title = over
        if title is None and os.path.exists(md):
            body = open(md).read()
            m = re.search(r"^#\s+(.+)$", body, re.M)
            title = m.group(1).strip() if m else slug
        out[slug] = (md, cluster, title or slug)
    return out


def nav_html(current):
    """Cluster nav: one link per cluster, pointing at that cluster's lead story."""
    meta = article_meta()
    # lead story per cluster = first article in that cluster
    lead = {}
    for slug, md, cluster, over in ARTICLES:
        if not os.path.exists(md):
            continue
        lead.setdefault(cluster, slug)
    parts = []
    for cluster, slug in lead.items():
        if slug == current:
            continue
        disp = CLUSTERS[cluster][0]
        fname = "index.html" if slug == "index" else f"{slug}.html"
        parts.append(f'<a href="{fname}">{html.escape(disp)}</a>')
    parts.append('<a href="hub.html">All Stories</a>')
    return "\n      ".join(parts)


def related_html(current, limit=6):
    """Related story cards: same cluster first, then the rest."""
    meta = article_meta()
    cur = meta.get(current)
    cur_cluster = cur[1] if cur else None
    same, other = [], []
    for slug, (md, cluster, title) in meta.items():
        if slug == current:
            continue
        (same if cluster == cur_cluster else other).append((slug, cluster, title))
    ordered = same + other
    out = []
    for slug, cluster, title in ordered[:limit]:
        disp = CLUSTERS[cluster][0]
        out.append(
            f'<li><a href="{slug}.html">'
            f'<span class="rel-k">{html.escape(disp)}</span>'
            f'<span class="rel-t">{html.escape(title)}</span></a></li>'
        )
    return "\n      ".join(out)


def render_article(md_path, override_title=None, slug="index"):
    """Render one article markdown file into a full HTML page string."""
    md = open(md_path).read()
    body = md[:md.find("## Sources")]
    sources_raw = md[md.find("## Sources"):]

    title = override_title or re.search(r"^#\s+(.+)$", body, re.M).group(1)
    deck = re.search(r"\*\*Deck:\*\*\s*(.+)", body).group(1).strip()
    byline = re.search(r"^\*(.+?)\*\.?$", body, re.M).group(1).strip()

    body_clean = re.sub(r"^#\s+.+?\n", "", body, count=1)
    body_clean = re.sub(r"\*\*Deck:\*\*.*\n", "", body_clean, count=1)
    body_clean = re.sub(r"^\*Mark Wilkins.*$", "", body_clean, count=1, flags=re.M)

    article_html = linkify_refs(build_blocks(body_clean))

    src_lines = []
    for ln in sources_raw.split("\n"):
        m = re.match(r"^\[(\d+)\]\s+(\S+)\s+—\s+(.*)$", ln.strip())
        if m:
            num, url, label = m.groups()
            src_lines.append(
                f'<li id="src-{num}"><a href="{url}" target="_blank" rel="noopener">{label}</a>'
                f'<span class="refnum">[{num}]</span></li>'
            )
    sources_html = "\n".join(src_lines)
    n = len(re.sub(r"[^a-zA-Z ]", " ", body_clean).split())
    stats_html = "".join(
        f'<div class="stat"><span class="stat-n">{html.escape(a)}</span>'
        f'<span class="stat-l">{html.escape(b)}</span></div>'
        for a, b in STATS.get(slug, STATS["index"]))
    # ---- structured data (Article + FAQPage when the article has an FAQ) ----
    schema = {
        "@context": "https://schema.org",
        "@type": "NewsArticle",
        "headline": title,
        "description": deck,
        "author": {"@type": "Organization", "name": "The 288 Local"},
        "publisher": {"@type": "Organization", "name": "The 288 Local",
                      "url": "https://the288localnews.beehiiv.com/"},
        "datePublished": "2026-12-04",
        "dateModified": "2026-12-04",
        "mainEntityOfPage": {"@type": "WebPage",
                             "@id": CANONICAL_BASE + ("" if slug == "index" else slug + ".html")},
        "image": CANONICAL_BASE + "assets/images/" + (A_IMG.get(slug, "Canterra_Creek_pool.jpg")),
        "keywords": ", ".join(KEYWORDS.get(slug, [])),
    }
    schema_json = json.dumps(schema, indent=1)

    return dict(title=title, deck=deck, byline=byline, article_html=article_html,
                nav_html=nav_html(slug), related_html=related_html(slug),
                schema_json=schema_json, keywords=", ".join(KEYWORDS.get(slug, [])),
                canonical=CANONICAL_BASE + ("" if slug == "index" else slug + ".html"),
                sources_html=sources_html, slug=slug, kicker=KICKER.get(slug, "Brazoria County · Texas"),
                readtime=f"{round(n/270)} minute read", band_h=BAND_H.get(slug, "Iowa Colony by the numbers"),
                stats_html=stats_html, band_sub=BAND_SUB.get(slug, "U.S. Census Bureau · American Community Survey 2024 five-year release"))

# ------------------------------------------------------------------ the wire
feed = json.load(open(f"{D}/feed/feed_items.json"))
items = feed["items"]
local_items = [i for i in items if i.get("desk") in ("county", "neighbor")]



def clip(text, n):
    """Truncate on a word boundary with an ellipsis."""
    t = " ".join((text or "").split())
    if len(t) <= n:
        return t
    cut = t[:n].rsplit(" ", 1)[0].rstrip(" ,;:.\u2014-")
    return cut + "\u2026"


def fmt_date(iso):
    try:
        from datetime import datetime
        return datetime.fromisoformat(iso).strftime("%b %-d, %-I:%M %p")
    except Exception:
        return ""


wire = []
for it in local_items[:14]:
    hits = it.get("local_hits") or []
    tags = "".join(f'<span class="tag">{html.escape(h)}</span>' for h in hits[:3])
    wire.append(
        f'<li class="wire-item">'
        f'<div class="wire-meta"><span class="wire-src">{html.escape(it.get("source",""))}</span>'
        f'<span class="wire-date">{fmt_date(it.get("iso",""))}</span></div>'
        f'<a class="wire-title" href="{html.escape(it.get("link",""))}" target="_blank" rel="noopener">'
        f'{html.escape(it.get("title",""))}</a>'
        f'<p class="wire-sum">{html.escape(clip(it.get("summary"), 185))}</p>'
        f'<div class="wire-tags">{tags}</div></li>'
    )
wire_html = "\n".join(wire)

region_items = [i for i in items if i.get("desk") == "region"][:8]
region_html = "\n".join(
    f'<li class="wire-item compact">'
    f'<div class="wire-meta"><span class="wire-src">{html.escape(i.get("source",""))}</span>'
    f'<span class="wire-date">{fmt_date(i.get("iso",""))}</span></div>'
    f'<a class="wire-title" href="{html.escape(i.get("link",""))}" target="_blank" rel="noopener">'
    f'{html.escape(i.get("title",""))}</a></li>'
    for i in region_items
)

# ------------------------------------------------------------------ page
def make_page(A):
    return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{html.escape(A["title"])} | The 288 Local</title>
<meta name="description" content="{html.escape(A["deck"])}">
<meta name="keywords" content="{html.escape(A.get("keywords",""))}">
<meta property="og:title" content="{html.escape(A["title"])}">
<meta property="og:description" content="{html.escape(A["deck"])}">
<meta property="og:type" content="article">
<meta property="og:site_name" content="The 288 Local">
<meta property="og:url" content="{html.escape(A.get("canonical","https://markwilkinsjr.github.io/iowa-colony-ledger/"))}">
<meta name="twitter:card" content="summary_large_image">
<link rel="canonical" href="{html.escape(A.get("canonical","https://markwilkinsjr.github.io/iowa-colony-ledger/"))}">
<link rel="stylesheet" href="styles.css">
<script type="application/ld+json">{A["schema_json"]}</script>
</head>
<body>

<header class="site">
  <div class="wrap site-in">
    <a class="brand" href="#top">
      <span class="brand-mark">IC</span>
      <span class="brand-name">The Iowa Colony Ledger</span>
    </a>
    <nav class="nav">
      <a href="#story">Story</a>
      <a href="#wire">Local Wire</a>
      <a href="#data">By the Numbers</a>
      <a href="#sources">Sources</a>
      {A["nav_html"]}
      <a class="sub-btn" href="https://the288localnews.beehiiv.com/subscribe" target="_blank" rel="noopener">Subscribe free</a>
    </nav>
    <button class="theme-toggle" id="tt" aria-label="Toggle light and dark">◐</button>
  </div>
</header>

<main id="top">

<section class="hero">
  <div class="wrap">
    <p class="kicker">{A["kicker"]}</p>
    <h1>{html.escape(A["title"])}</h1>
    <p class="deck">{inline(A["deck"])}</p>
    <p class="byline">By {html.escape(A["byline"])}</p>
    <p class="readtime">{A["readtime"]}</p>
  </div>
</section>

<section class="feature">
  <div class="wrap feature-in">
    <article class="story" id="story">
      {A["article_html"]}
    </article>

    <aside class="rail">
      <div class="rail-card" id="wire">
        <h2 class="rail-h">Local Wire</h2>
        <p class="rail-sub">Live from Reporter News &middot; Houston Public Media</p>
        <ul class="wire">{wire_html}</ul>
        <p class="rail-more"><a href="feed.html">Open the full feed &rarr;</a></p>
      </div>
    </aside>
  </div>
</section>

<section class="databand" id="data">
  <div class="wrap">
    <h2 class="band-h">{A["band_h"]}</h2>
    <p class="band-sub">{A["band_sub"]}</p>
    <div class="stats">{A["stats_html"]}</div>
  </div>
</section>

<section class="sources" id="sources">
  <div class="wrap">
    <h2 class="band-h">Sources</h2>
    <p class="band-sub">Every figure in this article traces to one of these. Links open in a new tab.</p>
    <ol class="srclist">{A["sources_html"]}</ol>
  </div>
</section>

<section class="region">
  <div class="wrap">
    <h2 class="band-h">Around the region</h2>
    <ul class="wire wide">{region_html}</ul>
  </div>
</section>

</main>

<section class="related" id="related">
  <div class="wrap">
    <h2 class="band-h">Keep reading</h2>
    <p class="band-sub">More from the 288 corridor.</p>
    <ul class="rel-list">{A["related_html"]}</ul>
  </div>
</section>

<section class="cta-band">
  <div class="wrap cta-band-in">
    <div class="cta-band-t">
      <p class="cta-band-k">The 288 Local</p>
      <h2 class="cta-band-h">The 5-minute guide to the 288 corridor.</h2>
      <p class="cta-band-s">Free, twice a week. Iowa Colony, Manvel and Pearland &mdash; what is opening, happening and worth knowing.</p>
    </div>
    <a class="cta-band-btn" href="https://the288localnews.beehiiv.com/subscribe" target="_blank" rel="noopener">Get on the list</a>
  </div>
</section>

<footer class="foot">
  <div class="wrap">
    <p><strong>The Iowa Colony Ledger</strong> &mdash; a sample local newsletter for Brazoria County, Texas.
    Published by Deal Making 10,000 Residual.</p>
    <p class="fine">Every statistic is sourced and dated. Census figures are ACS 2024 five-year estimates.
    Images are Creative Commons or public domain, credited in full.</p>
  </div>
</footer>

<script>
(function(){{
  var b=document.body, t=document.getElementById('tt');
  var saved=localStorage.getItem('icl-theme');
  if(saved) b.setAttribute('data-theme',saved);
  t.addEventListener('click',function(){{
    var cur=b.getAttribute('data-theme')==='light'?'dark':'light';
    b.setAttribute('data-theme',cur);
    localStorage.setItem('icl-theme',cur);
  }});
}})();
</script>
</body>
</html>
"""

# ------------------------------------------------------------------ hub page
def build_hub():
    """The 'All Stories' page: every article grouped by cluster."""
    meta = article_meta()
    by_cluster = {}
    for slug, (md, cluster, title) in meta.items():
        if not os.path.exists(md):
            continue
        by_cluster.setdefault(cluster, []).append((slug, title))
    # keep cluster order as declared
    sections = []
    for cid, (disp, blurb, accent) in CLUSTERS.items():
        items = by_cluster.get(cid)
        if not items:
            continue
        cards = []
        for slug, title in items:
            fname = "index.html" if slug == "index" else f"{slug}.html"
            cards.append(
                f'<li class="hub-card"><a href="{fname}">'
                f'<span class="rel-k">{html.escape(disp)}</span>'
                f'<span class="rel-t">{html.escape(title)}</span>'
                f'<span class="hub-go">Read \u2192</span></a></li>'
            )
        sections.append(
            f'<section class="hub-sec"><p class="hub-k">{html.escape(disp)}</p>'
            f'<p class="hub-blurb">{html.escape(blurb)}</p>'
            f'<ul class="hub-list">{"".join(cards)}</ul></section>'
        )
    return "".join(sections)


HUB_PAGE = """<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>All Stories &mdash; The 288 Local</title>
<meta name="description" content="Every story from The 288 Local: Iowa Colony, Manvel and Pearland on the SH 288 corridor.">
<link rel="stylesheet" href="styles.css">
</head>
<body>
<header class="site">
  <div class="wrap site-in">
    <a class="brand" href="index.html"><span class="brand-mark">288</span>
      <span class="brand-name">The 288 Local</span></a>
    <nav class="nav">
      <a href="index.html">Home</a>
      <a href="feed.html">Local Wire</a>
      <a class="sub-btn" href="https://the288localnews.beehiiv.com/subscribe" target="_blank" rel="noopener">Subscribe free</a>
    </nav>
    <button class="theme-toggle" id="tt" aria-label="Toggle light and dark">\u25d0</button>
  </div>
</header>
<main>
<section class="hero">
  <div class="wrap">
    <p class="kicker">Brazoria County \u00b7 Texas \u00b7 The SH 288 corridor</p>
    <h1>Every story, in one place</h1>
    <p class="deck">Iowa Colony, Manvel and Pearland &mdash; what is opening, what is being
    built, and what the numbers say. Free, twice a week.</p>
  </div>
</section>
<section class="feature">
  <div class="wrap">
    <div class="hub-wrap">{HUB}</div>
  </div>
</section>
</main>
<section class="cta-band">
  <div class="wrap cta-band-in">
    <div class="cta-band-t">
      <p class="cta-band-k">The 288 Local</p>
      <h2 class="cta-band-h">The 5-minute guide to the 288 corridor.</h2>
      <p class="cta-band-s">Free, twice a week. Iowa Colony, Manvel and Pearland &mdash;
      what is opening, happening and worth knowing.</p>
    </div>
    <a class="cta-band-btn" href="https://the288localnews.beehiiv.com/subscribe" target="_blank" rel="noopener">Get on the list</a>
  </div>
</section>
<footer class="foot">
  <div class="wrap">
    <p><strong>The 288 Local</strong> &mdash; a sample local newsletter for Brazoria County, Texas.
    Published by Deal Making 10,000 Residual.</p>
    <p class="fine">All figures trace to the sources listed in each article.</p>
  </div>
</footer>
<script>
(function(){{
  var b=document.getElementById('tt');
  var saved=null;
  try{{saved=localStorage.getItem('icl-theme');}}catch(e){{}}
  if(saved) b.setAttribute('data-theme',saved);
  b.addEventListener('click',function(){{
    var cur=b.getAttribute('data-theme')==='light'?'dark':'light';
    b.setAttribute('data-theme',cur);
    localStorage.setItem('icl-theme',cur);
  }});
}})();
</script>
</body>
</html>
"""

os.makedirs(IMG_OUT, exist_ok=True)
for slug, mdpath, cluster, otitle in ARTICLES:
    if not os.path.exists(mdpath):
        print("SKIP (missing):", slug, mdpath)
        continue
    A = render_article(mdpath, otitle, slug)
    A["kicker"] = KICKER.get(slug, CLUSTERS[cluster][0] + " \u00b7 Brazoria County \u00b7 Texas")
    A["band_h"] = BAND_H.get(slug, CLUSTERS[cluster][0] + " by the numbers")
    A["band_sub"] = BAND_SUB.get(slug, "U.S. Census Bureau \u00b7 American Community Survey 2024 five-year release")
    fname = "index.html" if slug == "index" else f"{slug}.html"
    open(f"{SITE}/{fname}", "w").write(make_page(A))
    print(f"wrote {fname}")

# hub page
open(f"{SITE}/hub.html", "w").write(HUB_PAGE.replace("{HUB}", build_hub()))
print("wrote hub.html")

# feed page
feed_page = f"""<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Local Wire — The Iowa Colony Ledger</title>
<link rel="stylesheet" href="styles.css"></head>
<body><header class="site"><div class="wrap site-in">
<a class="brand" href="index.html"><span class="brand-mark">IC</span>
<span class="brand-name">The Iowa Colony Ledger</span></a>
<nav class="nav"><a href="index.html">&larr; Back to the story</a></nav>
</div></header>
<main><section class="feature"><div class="wrap">
<h1 class="band-h" style="margin:40px 0 6px">Local Wire</h1>
<p class="band-sub" style="margin-bottom:26px">All {len(items)} items pulled from 6 working RSS feeds on December 3, 2026.</p>
<ul class="wire wide">{{}}</ul>
</div></section></main>
<footer class="foot"><div class="wrap"><p class="fine">Feeds: Reporter News (Brazoria County, Main, Pearland, Alvin, Manvel) &middot; Houston Public Media</p></div></footer>
</body></html>"""
allitems = []
for it in items:
    hits = it.get("local_hits") or []
    tags = "".join(f'<span class="tag">{html.escape(h)}</span>' for h in hits[:3])
    allitems.append(
        f'<li class="wire-item"><div class="wire-meta">'
        f'<span class="wire-src">{html.escape(it.get("source",""))}</span>'
        f'<span class="wire-date">{fmt_date(it.get("iso",""))}</span></div>'
        f'<a class="wire-title" href="{html.escape(it.get("link",""))}" target="_blank" rel="noopener">'
        f'{html.escape(it.get("title",""))}</a>'
        f'<p class="wire-sum">{html.escape(clip(it.get("summary"), 235))}</p>'
        f'<div class="wire-tags">{tags}</div></li>')
open(f"{SITE}/feed.html", "w").write(feed_page.replace("{}", "\n".join(allitems)))

# images
for f in os.listdir(f"{D}/images"):
    shutil.copy2(f"{D}/images/{f}", f"{IMG_OUT}/{f}")

# the master plan is a 2MB 3894px PNG - overkill on the web.
# Downscale to 1600px wide JPEG and point the article at that instead.
try:
    from PIL import Image
    _src = f"{IMG_OUT}/Canterra_Creek_master_plan.png"
    if os.path.exists(_src):
        _im = Image.open(_src).convert("RGB")
        if _im.size[0] > 1600:
            _im = _im.resize((1600, int(1600 * _im.size[1] / _im.size[0])), Image.LANCZOS)
        _out = f"{IMG_OUT}/Canterra_Creek_master_plan.jpg"
        _im.save(_out, "JPEG", quality=88, optimize=True, progressive=True)
        for _f in ("index.html", "canterra.html"):
            _p = f"{SITE}/{_f}"
            if os.path.exists(_p):
                _h = open(_p).read().replace(
                    "assets/images/Canterra_Creek_master_plan.png",
                    "assets/images/Canterra_Creek_master_plan.jpg")
                open(_p, "w").write(_h)
        print("optimized master plan ->", f"{os.path.getsize(_out)/1e6:.2f} MB")
except Exception as _e:
    print("image optimize skipped:", _e)

json.dump({"generated": feed["generated"], "feeds": feed["status"],
           "items": len(items), "local": len(local_items)},
          open(f"{SITE}/feed-summary.json", "w"), indent=1)

print("built:", SITE)
print("index.html", os.path.getsize(f"{SITE}/index.html"))
print("feed.html ", os.path.getsize(f"{SITE}/feed.html"))
print("images:", len(os.listdir(IMG_OUT)))
print("wire items on index:", len(local_items))
