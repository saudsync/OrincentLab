"""Reads a rotating batch of feeds and saves short summaries in knowledge/."""
import html, json, os, re, time, urllib.request, xml.etree.ElementTree as ET

BATCH, KEEP = 40, 800

ARXIV = """cs.AI cs.AR cs.CC cs.CE cs.CG cs.CL cs.CR cs.CV cs.CY cs.DB cs.DC cs.DL cs.DM cs.DS cs.ET cs.FL cs.GL cs.GR
cs.GT cs.HC cs.IR cs.IT cs.LG cs.LO cs.MA cs.MM cs.MS cs.NA cs.NE cs.NI cs.OH cs.OS cs.PF cs.PL cs.RO cs.SC cs.SD cs.SE
cs.SI cs.SY econ.EM econ.GN econ.TH eess.AS eess.IV eess.SP eess.SY math.CO math.NA math.OC math.PR math.ST
q-fin.CP q-fin.GN q-fin.MF q-fin.PM q-fin.PR q-fin.RM q-fin.ST q-fin.TR stat.AP stat.CO stat.ME stat.ML""".split()
STACK = """academia ai android apple arduino astronomy aviation bicycles biology bitcoin blender boardgames chemistry
chess codereview cooking crypto cs cstheory datascience dba devops diy dsp earthscience economics electronics
engineering english ethereum expatriates fitness gamedev gaming gardening gis graphicdesign health history
interpersonal iot law linguistics math mathematica mechanics money movies music networkengineering opensource
outdoors parenting pets philosophy photo physics pm politics puzzling quant raspberrypi retrocomputing
reverseengineering robotics scifi security softwareengineering softwarerecs space sports stats sustainability
tex travel tridion unix ux webapps webmasters windowsphone woodworking workplace worldbuilding writers""".split()
DEV = """ai android algorithms aws backend beginners blockchain career cloud computerscience cpp css database
datascience devops docker frontend git github go java javascript kotlin linux machinelearning node opensource
programming python react rust security sql testing typescript webdev""".split()
NEWS = ["https://feeds.bbci.co.uk/news/technology/rss.xml", "https://feeds.bbci.co.uk/news/business/rss.xml",
        "https://feeds.bbci.co.uk/news/science_and_environment/rss.xml", "https://www.nasa.gov/feed/",
        "https://hnrss.org/frontpage", "https://github.blog/feed/", "https://cointelegraph.com/rss",
        "https://www.coindesk.com/arc/outboundfeeds/rss/"]

def sources():
    urls = NEWS + ["https://stackoverflow.com/feeds"]
    urls += ["https://rss.arxiv.org/rss/" + c for c in ARXIV]
    urls += ["https://%s.stackexchange.com/feeds" % s for s in STACK]
    urls += ["https://dev.to/feed/tag/" + t for t in DEV]
    if os.path.exists("sources.txt"):  # your own feeds, one link per line
        urls = [u.strip() for u in open("sources.txt") if u.startswith("http")] + urls
    return urls

def clean(text):
    text = re.sub(r"<[^>]+>", " ", html.unescape(text or ""))
    return " ".join(text.split())

def parse(xml, source):
    out = []
    for node in ET.fromstring(xml).iter():
        if node.tag.split("}")[-1] not in ("item", "entry"):
            continue
        f = {}
        for child in node:
            name = child.tag.split("}")[-1]
            value = child.get("href") if name == "link" and child.get("href") else child.text
            f.setdefault(name, value or "")
        title, link = clean(f.get("title")), f.get("link", "").strip()
        summary = clean(f.get("description") or f.get("summary") or f.get("content"))[:300]
        if title and link.startswith("http"):
            out.append({"title": title[:200], "summary": summary, "link": link, "source": source})
    return out[:5]

def fetch(url):
    req = urllib.request.Request(url, headers={"User-Agent": "OrincentLab feed reader"})
    with urllib.request.urlopen(req, timeout=20) as r:
        return r.read(3_000_000)

def load(path, default):
    return json.load(open(path)) if os.path.exists(path) else default

def judge(c):
    day = c.get("price_change_percentage_24h_in_currency") or 0
    week = c.get("price_change_percentage_7d_in_currency") or 0
    turnover = (c.get("total_volume") or 0) / (c.get("market_cap") or 1)
    clues, warnings = [], []
    if turnover > 0.15: clues.append("heavy trading")
    if day > 8: clues.append("jumped today")
    if week > 20: clues.append("strong week")
    if day < -10: clues.append("sharp drop")
    if day > 25 or week > 60: warnings.append("very fast rise, pump and dump risk")
    if turnover > 1: warnings.append("volume above market value")
    if (c.get("market_cap_rank") or 999) > 150: warnings.append("smaller coin")
    return {"id": c["id"], "name": c["name"], "price": c.get("current_price") or 0,
            "day": day, "week": week, "clues": clues, "warnings": warnings}

def hunt():
    url = ("https://api.coingecko.com/api/v3/coins/markets?vs_currency=inr&order=market_cap_desc"
           "&per_page=250&page=1&price_change_percentage=24h,7d")
    try:
        coins = [j for j in map(judge, json.loads(fetch(url))) if j["clues"]]
        json.dump({"at": int(time.time() * 1000), "coins": coins}, open("knowledge/leads.json", "w"))
        print(len(coins), "crypto leads")
    except Exception as error:
        print("Hunt failed, keeping old leads:", error)

def main():
    os.makedirs("knowledge", exist_ok=True)
    hunt()
    state = load("knowledge/state.json", {"next": 0})
    items = load("knowledge/data.json", [])
    urls, seen = sources(), {i["link"] for i in items}
    start, fresh, failed = state["next"] % len(urls), [], []
    for url in (urls + urls)[start:start + BATCH]:
        try:
            for item in parse(fetch(url), url.split("/")[2]):
                if item["link"] not in seen:
                    seen.add(item["link"])
                    fresh.append(item)
        except Exception as error:
            failed.append("%s: %s" % (url, error))
        time.sleep(3)  # be polite to the sites
    json.dump((fresh + items)[:KEEP], open("knowledge/data.json", "w"), ensure_ascii=False, indent=0)
    json.dump({"next": (start + BATCH) % len(urls), "sources": len(urls), "new": len(fresh), "failed": failed},
              open("knowledge/state.json", "w"), indent=1)
    print(len(urls), "sources;", len(fresh), "new items;", len(failed), "failed")

if __name__ == "__main__":
    main()
