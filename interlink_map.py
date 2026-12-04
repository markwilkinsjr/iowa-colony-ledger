#!/usr/bin/env python3
"""Interlink map + SEO config for the 288 Local article package.

Every article gets:
  - a slug (URL filename, no .html)
  - a cluster (drives hub grouping + nav)
  - the primary keyword it targets
  - the secondary keywords it also serves
  - links OUT to sibling articles (with anchor text)
  - links IN from sibling articles

The builder reads this file to build the hub page, the nav, the "Keep reading"
block, and the in-body interlinks. This keeps interlinking in ONE place so it
never drifts out of sync when articles are added.

RUN:  python3 ~/interlink_map.py        (prints the map; used by the builder)
"""
import json
import os

# ---------------------------------------------------------------------------
# slug, cluster, primary keyword, title, deck, secondary keywords
# ---------------------------------------------------------------------------
ARTICLES = [
    dict(slug="index", cluster="iowa-colony",
         title="Iowa Colony: The Town That Kept Building Itself",
         primary="iowa colony texas",
         secondary=["iowa colony tx", "iowa colony brazoria county", "iowa colony population",
                    "new homes in iowa colony tx"],
         deck="Twenty-seven residents in 1908. Twelve thousand now — what happened in between, and what's coming."),
    dict(slug="canterra", cluster="canterra-creek",
         title="Canterra Creek: The Master-Planned Town Inside a Town That Kept Building Itself",
         primary="canterra creek iowa colony",
         secondary=["canterra creek homes", "canterra creek master plan", "new homes in iowa colony tx"],
         deck="380 acres on County Road 57. 850 homes in phase one. A lazy river, three builders, and the same question Iowa Colony has been answering for a century."),

    # ---- MANVEL ----
    dict(slug="manvel", cluster="manvel",
         title="Manvel, Texas: The Small Town That Grew Up on the 288",
         primary="manvel tx",
         secondary=["where is manvel texas", "what county is manvel tx in"],
         deck="Population doubled in five years. One high school. Two counties of commuters. What Manvel actually is, and why the growth is not what you think."),
    dict(slug="manvel-high-school", cluster="manvel",
         title="Manvel High School: Inside Alvin ISD's Largest Campus",
         primary="manvel high school",
         secondary=["manvel high school alvin isd", "manvel high school enrollment"],
         deck="Opened in 2006 with two grades and a promise. Twenty years later it is the biggest school in the district — and still one of its newest."),
    dict(slug="manvel-town-center", cluster="manvel",
         title="Manvel Town Center: What Is Actually Open at the Intersection",
         primary="manvel town center",
         secondary=["manvel town center retail", "manvel shopping"],
         deck="The anchor tenant, the shops that filled in behind it, the pad still sitting empty — and what the developers say comes next."),
    dict(slug="manvel-homes-for-sale", cluster="manvel",
         title="Homes for Sale in Manvel, TX: What Is on the Market Right Now",
         primary="homes for sale in manvel tx",
         secondary=["manvel tx homes for sale", "manvel houses for sale", "manvel tx real estate"],
         deck="New construction and resale, price bands that actually exist, and the neighborhoods where the value is hiding."),
    dict(slug="pomona-manvel", cluster="manvel",
         title="Pomona: The Name on the Manvel Plat Nobody Can Explain",
         primary="pomona manvel",
         secondary=["pomona manvel tx", "pomona subdivision manvel"],
         deck="There is a neighborhood in Manvel that almost nobody can place. Here is where it is, who is building it, and where the name came from."),
    dict(slug="manvel-jesus", cluster="manvel",
         title="Jesus in Manvel: The Churches and Ministries on the 288",
         primary="jesus jesus jesus manvel",
         secondary=["jesus church manvel tx", "churches in manvel tx", "manvel church"],
         deck="If you have typed that search and wondered what came up — here is every Jesus-named house of worship in and around Manvel, and what each one actually is."),
    dict(slug="build-your-own-manvel", cluster="manvel",
         title="How to Build Your Own House in Manvel, TX",
         primary="how to build your own house manvel tx",
         secondary=["manvel custom home builder", "manvel owner builder permit", "build a house manvel"],
         deck="Can you actually build it yourself here? The permit rules, the lot rules, the HOA question, and what it costs before the first nail."),
    dict(slug="is-manvel-safe", cluster="manvel",
         title="Is Manvel, TX Safe? What the Numbers Actually Say",
         primary="is manvel tx safe",
         secondary=["manvel tx crime", "manvel tx safety", "manvel police department"],
         deck="No vibes, no cherry-picking. Here is what the reported crime data shows, where it comes from, and where the honest caveats are."),
    dict(slug="where-is-manvel", cluster="manvel",
         title="Where Is Manvel, Texas? The Plain Answer",
         primary="where is manvel texas",
         secondary=["manvel tx location", "manvel texas map"],
         deck="Coordinates, highways, the drive from Houston, and the one fact about Manvel that surprises almost everyone who searches for it."),
    dict(slug="is-manvel-good-place", cluster="manvel",
         title="Is Manvel, TX a Good Place to Live? An Honest Look",
         primary="is manvel tx a good place to live",
         secondary=["manvel tx living", "manvel tx quality of life"],
         deck="The good: new homes, short commutes, room to move. The catch: what you give up for it. Here is the trade, in numbers."),
    dict(slug="manvel-county", cluster="manvel",
         title="What County Is Manvel, TX In?",
         primary="what county is manvel tx in",
         secondary=["manvel brazoria county", "brazoria county towns"],
         deck="One county, three counties, and the part that surprises people: which taxes and services actually follow the city limits."),

    # ---- PEARLAND ----
    dict(slug="pearland-isd", cluster="pearland",
         title="Pearland ISD: The District That Grew Faster Than the State",
         primary="pearland isd",
         secondary=["pearland independent school district", "pearland schools", "pearland high school"],
         deck="Enrollment, campuses, tax rate, and what a bond does to your bill. The numbers behind the fastest-growing district in the region."),
    dict(slug="where-is-pearland", cluster="pearland",
         title="Where Is Pearland, Texas? The Plain Answer",
         primary="where is pearland texas",
         secondary=["pearland tx location", "pearland texas map"],
         deck="The one city in three counties, the highways that cross it, and why the city's shape looks the way it does on a map."),
    dict(slug="pearland-to-houston", cluster="pearland",
         title="How Far Is Pearland, Texas From Houston?",
         primary="how far is pearland texas from houston texas",
         secondary=["pearland to houston distance", "pearland to houston drive time"],
         deck="Miles and minutes to downtown, to the airports, to the med center. The numbers you need before you start the commute."),
    dict(slug="is-pearland-good-place", cluster="pearland",
         title="Is Pearland, TX a Good Place to Live? An Honest Look",
         primary="is pearland tx a good place to live",
         secondary=["pearland tx living", "pearland tx quality of life"],
         deck="Big-city amenities, small-town feel, and a median home price that says something. Here is the real trade-off."),

    # ---- NEW HOMES ----
    dict(slug="new-homes-iowa-colony", cluster="new-homes",
         title="New Homes in Iowa Colony, TX: Every Active Development",
         primary="new homes in iowa colony tx",
         secondary=["iowa colony new construction", "new home builders iowa colony", "homes for sale iowa colony"],
         deck="Every active community, every builder, real prices and lot sizes. The complete map of what is for sale in Iowa Colony right now."),
]

CLUSTERS = {
    "iowa-colony": ("Iowa Colony", "The incorporated city in Brazoria County, on SH 288 south of Pearland."),
    "canterra-creek": ("Canterra Creek", "380 acres on County Road 57 inside Iowa Colony city limits."),
    "manvel": ("Manvel", "A Brazoria County city on SH 6, ten minutes up the corridor from Iowa Colony."),
    "pearland": ("Pearland", "Three counties, one city. The biggest town on the 288."),
    "new-homes": ("New Homes", "What is actually for sale, and who is building it."),
}

# ---------------------------------------------------------------------------
# INTERNAL LINKS. Each entry: (from_slug, to_slug, anchor_text)
# Every article should LINK OUT to 3-5 siblings and be LINKED IN from 2-4.
# ---------------------------------------------------------------------------
LINKS = [
    # Iowa Colony <-> Canterra Creek
    ("index", "canterra", "Canterra Creek"),
    ("canterra", "index", "Iowa Colony"),
    ("canterra", "manvel", "Manvel"),
    ("canterra", "manvel-homes-for-sale", "homes for sale in Manvel"),
    ("index", "new-homes-iowa-colony", "new homes in Iowa Colony"),
    ("new-homes-iowa-colony", "index", "Iowa Colony's history"),
    ("canterra", "new-homes-iowa-colony", "every active development in Iowa Colony"),
    ("canterra", "where-is-manvel", "where Manvel is"),
    ("new-homes-iowa-colony", "canterra", "Canterra Creek"),

    # Iowa Colony <-> Manvel
    ("index", "manvel", "Manvel"),
    ("manvel", "index", "Iowa Colony"),
    ("index", "manvel-town-center", "Manvel Town Center"),
    ("manvel-town-center", "index", "Iowa Colony"),
    ("index", "where-is-manvel", "where Manvel actually is"),
    ("where-is-manvel", "index", "Iowa Colony"),
    ("index", "manvel-county", "what county Manvel is in"),
    ("manvel-county", "index", "Iowa Colony"),

    # Iowa Colony <-> Pearland
    ("index", "pearland-isd", "Pearland ISD"),
    ("pearland-isd", "index", "Iowa Colony"),
    ("index", "where-is-pearland", "Pearland"),
    ("where-is-pearland", "index", "Iowa Colony"),
    ("index", "pearland-to-houston", "how far Pearland is from Houston"),
    ("pearland-to-houston", "index", "Iowa Colony"),

    # Manvel cluster internal
    ("manvel", "manvel-high-school", "Manvel High School"),
    ("manvel-high-school", "manvel", "Manvel"),
    ("manvel", "manvel-town-center", "Manvel Town Center"),
    ("manvel-town-center", "manvel", "Manvel"),
    ("manvel", "manvel-homes-for-sale", "homes for sale in Manvel"),
    ("manvel-homes-for-sale", "manvel", "Manvel"),
    ("manvel", "pomona-manvel", "Pomona"),
    ("pomona-manvel", "manvel", "Manvel"),
    ("manvel", "manvel-jesus", "the churches in Manvel"),
    ("manvel-jesus", "manvel", "Manvel"),
    ("manvel-jesus", "manvel-town-center", "Manvel Town Center"),
    ("manvel-jesus", "manvel-high-school", "Manvel High School"),
    ("manvel-jesus", "is-manvel-safe", "whether Manvel is safe"),
    ("manvel-jesus", "index", "Iowa Colony"),
    ("manvel-jesus", "where-is-manvel", "where Manvel is"),
    ("manvel-jesus", "manvel-homes-for-sale", "homes for sale in Manvel"),
    ("manvel", "build-your-own-manvel", "building your own house in Manvel"),
    ("build-your-own-manvel", "manvel", "Manvel"),
    ("manvel", "is-manvel-safe", "whether Manvel is safe"),
    ("is-manvel-safe", "manvel", "Manvel"),
    ("manvel", "where-is-manvel", "where Manvel is"),
    ("where-is-manvel", "manvel", "Manvel"),
    ("manvel", "is-manvel-good-place", "whether Manvel is a good place to live"),
    ("is-manvel-good-place", "manvel", "Manvel"),
    ("manvel", "manvel-county", "what county Manvel is in"),
    ("manvel-county", "manvel", "Manvel"),
    ("manvel-county", "where-is-manvel", "where Manvel is"),
    ("manvel-county", "index", "Iowa Colony"),
    ("manvel-high-school", "index", "Alvin ISD's other campuses"),
    ("manvel-town-center", "manvel-homes-for-sale", "homes for sale in Manvel"),
    ("pomona-manvel", "manvel-homes-for-sale", "homes for sale in Manvel"),
    ("build-your-own-manvel", "manvel-homes-for-sale", "homes for sale in Manvel"),
    ("is-manvel-safe", "manvel-county", "what county Manvel is in"),
    ("is-manvel-safe", "is-manvel-good-place", "whether Manvel is a good place to live"),
    ("is-manvel-safe", "manvel-high-school", "Manvel High School"),
    ("is-manvel-safe", "index", "Iowa Colony"),
    ("where-is-manvel", "manvel-county", "what county Manvel is in"),
    ("is-manvel-good-place", "is-manvel-safe", "whether Manvel is safe"),
    ("is-manvel-good-place", "manvel-town-center", "Manvel Town Center"),
    ("manvel-homes-for-sale", "pomona-manvel", "Pomona"),
    ("manvel-high-school", "manvel-town-center", "Manvel Town Center"),

    # Pearland cluster internal
    ("pearland-isd", "where-is-pearland", "where Pearland is"),
    ("where-is-pearland", "pearland-isd", "Pearland ISD"),
    ("pearland-to-houston", "where-is-pearland", "where Pearland is"),
    ("where-is-pearland", "pearland-to-houston", "the drive from Houston"),
    ("is-pearland-good-place", "pearland-isd", "Pearland ISD"),
    ("pearland-isd", "is-pearland-good-place", "whether Pearland is a good place to live"),
    ("is-pearland-good-place", "pearland-to-houston", "the drive from Houston"),
    ("is-pearland-good-place", "where-is-pearland", "where Pearland is"),
    ("is-pearland-good-place", "index", "Iowa Colony"),
    ("pearland-to-houston", "is-pearland-good-place", "whether Pearland is a good place to live"),
    ("pearland-isd", "manvel-high-school", "Manvel High School"),
    ("manvel-high-school", "pearland-isd", "Pearland ISD"),

    # New homes <-> Manvel
    ("new-homes-iowa-colony", "manvel-homes-for-sale", "homes for sale in Manvel"),
    ("manvel-homes-for-sale", "new-homes-iowa-colony", "new homes in Iowa Colony"),
    ("new-homes-iowa-colony", "pomona-manvel", "Pomona"),
    ("pomona-manvel", "new-homes-iowa-colony", "new homes in Iowa Colony"),
    ("new-homes-iowa-colony", "build-your-own-manvel", "building your own house"),
    ("build-your-own-manvel", "new-homes-iowa-colony", "new homes in Iowa Colony"),
    ("manvel-homes-for-sale", "manvel", "Manvel"),
]


def links_out(slug):
    return [(to, anchor) for frm, to, anchor in LINKS if frm == slug]


def links_in(slug):
    return [(frm, anchor) for frm, to, anchor in LINKS if to == slug]


def validate():
    """Report articles with no outbound links and orphaned pages."""
    slugs = {a["slug"] for a in ARTICLES}
    problems = []
    for a in ARTICLES:
        out = links_out(a["slug"])
        inn = links_in(a["slug"])
        if len(out) < 2:
            problems.append(f"  {a['slug']}: only {len(out)} outbound links")
        if not inn:
            problems.append(f"  {a['slug']}: ORPHAN (nothing links to it)")
    for frm, to, anchor in LINKS:
        if frm not in slugs:
            problems.append(f"  bad link source: {frm}")
        if to not in slugs:
            problems.append(f"  bad link target: {to}")
    return problems


if __name__ == "__main__":
    print(f"{len(ARTICLES)} articles, {len(LINKS)} internal links\n")
    for a in ARTICLES:
        print(f"{a['slug']:26} [{a['cluster']:14}] out={len(links_out(a['slug']))} in={len(links_in(a['slug']))}")
    p = validate()
    print("\n" + ("\n".join(p) if p else "ALL GOOD - no orphans, no bad links"))
