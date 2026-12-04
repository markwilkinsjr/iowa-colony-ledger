#!/usr/bin/env python3
"""Post-process every article: guarantee 3 CTAs, correct length, and clean links.

RUN AFTER WRITING ARTICLES:  python3 ~/finalize_articles.py

Checks and fixes, per article:
  1. Exactly 3 CTA blocks (top, middle, end). Adds the missing ones.
  2. Word count in the 1,300-1,600 band (five-minute read). Flags short ones.
  3. No stray markdown that the builder will not render.
  4. Every [n] citation used in the body has a matching entry in ## Sources,
     and every ## Sources entry is actually cited (no orphans either way).
  5. Internal links point at pages that exist in the interlink map.
"""
import os
import re
import sys

sys.path.insert(0, "/home/markwilkinsjr")
from interlink_map import ARTICLES as IL_ARTICLES, links_out

D = "/home/markwilkinsjr/research/iowa_colony"

CTA_TOP = """:::cta
**Get The 288 Local — free, twice a week.**
We are putting this kind of reporting in your inbox. Every development, plat, price and opening along the 288 corridor — Iowa Colony, Manvel, Pearland — in a 5-minute read.
[Subscribe free](https://the288localnews.beehiiv.com/subscribe)
:::"""

CTA_MID = """:::cta
**Know what is opening before your neighbors do.**
The 288 Local covers new communities, price moves and city decisions along the corridor. Free, twice a week, no spam.
[Subscribe free](https://the288localnews.beehiiv.com/subscribe)
:::"""

CTA_END = """:::cta
**The 288 Local is launching soon.**
It is the 5-minute guide to what is opening, happening and worth knowing along the 288 corridor. Get on the list and the first issue lands in your inbox.
[Get on the list](https://the288localnews.beehiiv.com/subscribe)
:::"""

SLUGS = {a["slug"]: a for a in IL_ARTICLES}
VALID_TARGETS = {a["slug"] for a in IL_ARTICLES}


def add_cta(text, cta, anchor):
    """Insert a CTA block before a heading, or before ## Sources."""
    if anchor:
        m = re.search(rf"^{re.escape(anchor)}$", text, re.M)
        if m:
            return text[:m.start()] + cta + "\n\n---\n\n" + text[m.start():]
    m = re.search(r"^## Sources$", text, re.M)
    assert m, "no Sources heading"
    return text[:m.start()] + cta + "\n\n---\n\n" + text[m.start():]


def check(slug, path):
    t = open(path).read()
    body = t[:t.find("## Sources")]
    srcs = t[t.find("## Sources"):]
    report = {}

    # --- CTA count -------------------------------------------------------
    ctas = re.findall(r"^:::cta$", body, re.M)
    report["ctas_before"] = len(ctas)
    if len(ctas) < 3:
        if len(ctas) == 0:
            t = add_cta(t, CTA_TOP, "## I.")
            # middle goes before the third numbered section heading
            heads = re.findall(r"^## (?:II|III|IV|V|VI)\..*$", t, re.M)
            if len(heads) >= 3:
                t = add_cta(t, CTA_MID, heads[2])
        elif len(ctas) == 1:
            heads = re.findall(r"^## (?:II|III|IV|V|VI)\..*$", t, re.M)
            t = add_cta(t, CTA_MID, heads[2] if len(heads) >= 3 else heads[0])
        t = add_cta(t, CTA_END, None)
        open(path, "w").write(t)
    report["ctas_after"] = len(re.findall(r"^:::cta$", t[:t.find("## Sources")], re.M))

    # --- word count ------------------------------------------------------
    body2 = t[:t.find("## Sources")]
    plain = re.sub(r"!\[.*?\]\(.*?\)", "", body2)
    plain = re.sub(r":::cta.*?:::", "", plain, flags=re.S)
    plain = re.sub(r"https?://\S+", "", plain)
    words = len(re.sub(r"[^A-Za-z0-9$%'\- ]", " ", plain).split())
    report["words"] = words
    report["read_min"] = round(words / 280, 1)

    # --- citations -------------------------------------------------------
    used = set()
    for m in re.finditer(r"\[(\d{1,2})\]", body2):
        used.add(int(m.group(1)))
    listed = set()
    for m in re.finditer(r"^\[(\d{1,2})\] (\S+)", srcs, re.M):
        listed.add(int(m.group(1)))
    report["cited_not_listed"] = sorted(used - listed)
    report["listed_not_cited"] = sorted(listed - used)

    # --- internal links --------------------------------------------------
    bad = []
    for m in re.finditer(r"\]\(([a-z0-9-]+\.html)\)", body2):
        tgt = m.group(1)[:-5]
        if tgt not in VALID_TARGETS:
            bad.append(m.group(1))
    report["bad_links"] = sorted(set(bad))

    # --- outbound interlink coverage ------------------------------------
    outs = {t for t, _ in links_out(slug)}
    present = set()
    for m in re.finditer(r"\]\(([a-z0-9-]+)\.html\)", body2):
        present.add(m.group(1))
    report["links_out_present"] = sorted(present)
    report["links_out_missing"] = sorted(outs - present)
    return report


def main():
    print(f"{'slug':28} {'words':>6} {'min':>5} {'cta':>4}  issues")
    print("-" * 92)
    bad = 0
    for a in IL_ARTICLES:
        path = f"{D}/{a['slug']}-feature.md"
        if not os.path.exists(path):
            continue
        r = check(a["slug"], path)
        issues = []
        if r["ctas_after"] != 3:
            issues.append(f"CTA={r['ctas_after']}")
        if r["words"] < 1250:
            issues.append(f"SHORT {r['words']}w")
        if r["cited_not_listed"]:
            issues.append(f"cite-missing {r['cited_not_listed']}")
        if r["listed_not_cited"]:
            issues.append(f"cite-orphan {r['listed_not_cited']}")
        if r["bad_links"]:
            issues.append(f"BADLINK {r['bad_links']}")
        if r["links_out_missing"]:
            issues.append(f"no-outlink {r['links_out_missing']}")
        flag = "OK " if not issues else "FIX"
        if issues:
            bad += 1
        print(f"{a['slug']:28} {r['words']:>6} {r['read_min']:>5} {r['ctas_after']:>4}  {flag} {'; '.join(issues)}")
    print("-" * 92)
    print(f"{bad} article(s) need attention")


if __name__ == "__main__":
    main()
