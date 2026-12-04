#!/usr/bin/env python3
"""Build a static sample website for the Iowa Colony newsletter article.

Converts the verified Markdown article into a styled, readable news page and
pulls the live RSS items in as a sidebar "Local Wire" section.
"""
import os, re, json, html, shutil, subprocess

D = "/home/markwilkinsjr/research/iowa_colony"
SITE = "/home/markwilkinsjr/iowa-colony-site"
IMG_OUT = f"{SITE}/assets/images"

# ---------------------------------------------------------------- article md
ARTICLES = [
    ("index",   f"{D}/iowa-colony-feature.md",    "Iowa Colony: The Town That Kept Building Itself"),
    ("canterra", f"{D}/canterra-creek-feature.md", "Canterra Creek: The Master-Planned Town Inside a Town That Kept Building Itself"),
]
KICKER = {"index": "Brazoria County · Texas",
          "canterra": "Iowa Colony · Brazoria County · Texas"}
BAND_H = {"index": "Iowa Colony by the numbers",
          "canterra": "Canterra Creek by the numbers"}
BAND_SUB = {"index": "U.S. Census Bureau · American Community Survey 2024 five-year release",
            "canterra": "Developer filings · City of Iowa Colony P&Z records · LGI Homes release"}
STATS = {
  "index": [("12,891","Population"),("$144,092","Median household income"),
            ("47.6%","Households earning $150K+"),("$405,700","Median home value"),
            ("34.7","Median age"),("7.3","Square miles")],
  "canterra": [("380","Acres"),("850","Homes, phase one"),("$290s","Starting price"),
               ("3","Homebuilders"),("3","Lazy rivers in the Starwood network"),
               ("1","Future Alvin ISD school site")],
}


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
    return dict(title=title, deck=deck, byline=byline, article_html=article_html,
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
<title>{html.escape(A["title"])} — The Iowa Colony Ledger</title>
<meta name="description" content="{html.escape(A["deck"])}">
<link rel="stylesheet" href="styles.css">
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
      <a href="canterra.html">Canterra Creek</a>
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

os.makedirs(IMG_OUT, exist_ok=True)
for slug, mdpath, otitle in ARTICLES:
    A = render_article(mdpath, otitle, slug)
    fname = "index.html" if slug == "index" else f"{slug}.html"
    open(f"{SITE}/{fname}", "w").write(make_page(A))
    print(f"wrote {fname}")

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
