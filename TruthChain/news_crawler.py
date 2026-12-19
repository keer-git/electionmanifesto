"""
TruthChain news crawler (with SEO metrics)

Collects:
  - Article text (via RSS feeds + trafilatura)
  - On-page SEO signals for every fetched article
  - Site-level SEO/authority signals per channel (Tranco rank, Google PageSpeed
    SEO score, optional Open PageRank)
  - A combined priority score to rank channels

Install:
  pip install requests feedparser trafilatura beautifulsoup4 tldextract

Run:
  python news_crawler.py                       # crawl + collect SEO
  python news_crawler.py --keywords LDF,UDF    # only keep matching articles
  python news_crawler.py --report              # just print channel ranking

Optional environment variables (Windows cmd:  set NAME=value):
  PSI_API_KEY   Google PageSpeed API key (raises quota; works without)
  OPR_API_KEY   Open PageRank key from openpagerank.com (free signup)
"""
import argparse
import json
import math
import os
import sqlite3
import time
from datetime import datetime, timedelta, timezone
from urllib.parse import urljoin, urlparse
from urllib.robotparser import RobotFileParser

import feedparser
import requests
import tldextract
import trafilatura
from bs4 import BeautifulSoup

USER_AGENT = "TruthChainBot/0.1 (student research project; contact: you@example.com)"
DELAY_SECONDS = 2.0
MAX_ARTICLES_PER_SITE = 50
SITE_SEO_REFRESH_DAYS = 7     # don't re-check site-level metrics more often than this
DB_PATH = "data/news.db"

SITES = {
    "Mathrubhumi": "https://www.mathrubhumi.com",
    "Manorama": "https://www.manoramaonline.com",
    "Asianet News": "https://www.asianetnews.com",
    "Deshabhimani": "https://www.deshabhimani.com",
    "Madhyamam": "https://www.madhyamam.com",
    "Kerala Kaumudi": "https://keralakaumudi.com",
    "Mangalam": "https://www.mangalam.com",
    "Reporter Live": "https://www.reporterlive.com",
    "24 News": "https://www.twentyfournews.com",
    "Kairali": "https://www.kairalinewsonline.com",
}

MANUAL_FEEDS = {
    # "Mathrubhumi": ["https://www.mathrubhumi.com/rss/..."],
}

# Weights for the priority score (components that are missing are skipped and
# the remaining weights are re-normalised).
WEIGHTS = {"reach": 0.40, "authority": 0.20, "onpage": 0.25, "psi_seo": 0.15}

session = requests.Session()
session.headers.update({"User-Agent": USER_AGENT})
_robots_cache = {}
_last_hit = {}


# ---------------------------------------------------------------- crawling --
def allowed(url):
    p = urlparse(url)
    base = f"{p.scheme}://{p.netloc}"
    if base not in _robots_cache:
        rp = RobotFileParser()
        try:
            r = session.get(base + "/robots.txt", timeout=15)
            if r.status_code == 200:
                rp.parse(r.text.splitlines())
            elif r.status_code >= 500:
                rp.parse(["User-agent: *", "Disallow: /"])   # server error: be cautious
            else:
                rp = None   # no usable robots.txt (404/403...): nothing forbids crawling
        except Exception:
            rp = None
        _robots_cache[base] = rp
    rp = _robots_cache[base]
    return True if rp is None else rp.can_fetch(USER_AGENT, url)


def polite_get(url, **kw):
    if not allowed(url):
        print(f"  [robots.txt blocks] {url}")
        return None
    domain = urlparse(url).netloc
    wait = DELAY_SECONDS - (time.time() - _last_hit.get(domain, 0))
    if wait > 0:
        time.sleep(wait)
    try:
        r = session.get(url, timeout=20, **kw)
        _last_hit[domain] = time.time()
        r.raise_for_status()
        return r
    except Exception as e:
        print(f"  [request failed] {url}: {e}")
        return None


def discover_feeds(name, homepage):
    if name in MANUAL_FEEDS:
        return MANUAL_FEEDS[name]
    feeds = []
    r = polite_get(homepage)
    if r is not None:
        soup = BeautifulSoup(r.text, "html.parser")
        for link in soup.find_all("link", rel="alternate"):
            t = (link.get("type") or "").lower()
            if "rss" in t or "atom" in t:
                feeds.append(urljoin(homepage, link.get("href")))
    if not feeds:
        for path in ("/rss", "/feed", "/rss.xml", "/feed.xml"):
            u = homepage.rstrip("/") + path
            rr = polite_get(u)
            if rr is not None and feedparser.parse(rr.content).entries:
                feeds.append(u)
                break
    return list(dict.fromkeys(feeds))


# ------------------------------------------------------------ on-page SEO --
NEWS_TYPES = {"NewsArticle", "Article", "ReportageNewsArticle", "AnalysisNewsArticle"}


def extract_onpage_seo(html, url, response_ms):
    """Read SEO signals from one article page and give a 0-100 score."""
    soup = BeautifulSoup(html, "html.parser")

    def meta(**attrs):
        tag = soup.find("meta", attrs=attrs)
        return (tag.get("content") or "").strip() if tag else ""

    title = soup.title.string.strip() if soup.title and soup.title.string else ""
    desc = meta(name="description")
    canon_tag = soup.find("link", rel="canonical")
    has_canonical = bool(canon_tag and canon_tag.get("href"))
    robots = meta(name="robots").lower()
    lang = (soup.html.get("lang") or "") if soup.html else ""
    h1_count = len(soup.find_all("h1"))
    has_og = bool(meta(property="og:title") and meta(property="og:image"))

    # JSON-LD structured data
    types, has_published, has_author = set(), False, False
    for s in soup.find_all("script", type="application/ld+json"):
        try:
            data = json.loads(s.string or "")
        except Exception:
            continue
        items = data if isinstance(data, list) else [data]
        flat = []
        for it in items:
            if isinstance(it, dict):
                flat.append(it)
                flat.extend(x for x in it.get("@graph", []) if isinstance(x, dict))
        for it in flat:
            t = it.get("@type")
            for x in (t if isinstance(t, list) else [t]):
                if x:
                    types.add(x)
            has_published = has_published or "datePublished" in it
            has_author = has_author or "author" in it
    has_news_schema = bool(types & NEWS_TYPES)
    has_published = has_published or bool(meta(property="article:published_time"))
    has_author = has_author or bool(meta(name="author"))
    noindex = "noindex" in robots
    is_https = url.startswith("https://")

    score = 0
    score += 10 if 20 <= len(title) <= 70 else 0
    score += 10 if 50 <= len(desc) <= 170 else 0
    score += 10 if has_canonical else 0
    score += 10 if has_og else 0
    score += 10 if h1_count == 1 else 0
    score += 15 if has_news_schema else 0
    score += 10 if has_published else 0
    score += 5 if has_author else 0
    score += 5 if is_https else 0
    score += 5 if lang else 0
    score += 10 if not noindex else 0

    return {
        "title_len": len(title), "desc_len": len(desc),
        "has_canonical": int(has_canonical), "has_og": int(has_og),
        "h1_count": h1_count, "has_news_schema": int(has_news_schema),
        "has_published": int(has_published), "has_author": int(has_author),
        "is_https": int(is_https), "lang": lang, "noindex": int(noindex),
        "response_ms": response_ms, "onpage_score": score,
    }


# --------------------------------------------------------- site-level SEO --
def registrable_domain(url):
    ext = tldextract.extract(url)
    return f"{ext.domain}.{ext.suffix}"


def tranco_rank(domain):
    """Traffic rank from the Tranco list (lower = more popular). No key needed."""
    try:
        r = requests.get(f"https://tranco-list.eu/api/ranks/domain/{domain}", timeout=20)
        ranks = r.json().get("ranks", [])
        return ranks[0]["rank"] if ranks else None
    except Exception as e:
        print(f"  [tranco failed] {domain}: {e}")
        return None


def open_pagerank(domain):
    """Authority proxy 0-10. Needs free OPR_API_KEY; returns None without it."""
    key = os.environ.get("OPR_API_KEY")
    if not key:
        return None
    try:
        r = requests.get("https://openpagerank.com/api/v1.0/getPageRank",
                         params={"domains[]": domain}, headers={"API-OPR": key}, timeout=20)
        return r.json()["response"][0].get("page_rank_decimal")
    except Exception as e:
        print(f"  [open pagerank failed] {domain}: {e}")
        return None


def pagespeed_scores(url):
    """Google Lighthouse SEO + performance scores (0-100) for the homepage."""
    params = [("url", url), ("category", "seo"), ("category", "performance"),
              ("strategy", "mobile")]
    if os.environ.get("PSI_API_KEY"):
        params.append(("key", os.environ["PSI_API_KEY"]))
    try:
        r = requests.get("https://www.googleapis.com/pagespeedonline/v5/runPagespeed",
                         params=params, timeout=120)
        data = r.json()
        if "lighthouseResult" not in data:
            msg = data.get("error", {}).get("message", "unknown error")
            print(f"  [pagespeed failed] {url}: {msg[:150]}")
            return None, None
        cats = data["lighthouseResult"]["categories"]
        return cats["seo"]["score"] * 100, cats["performance"]["score"] * 100
    except Exception as e:
        print(f"  [pagespeed failed] {url}: {e}")
        return None, None


def update_site_seo(db, name, homepage):
    row = db.execute("SELECT checked_at FROM site_seo WHERE source=?", (name,)).fetchone()
    if row:
        age = datetime.now(timezone.utc) - datetime.fromisoformat(row[0])
        if age < timedelta(days=SITE_SEO_REFRESH_DAYS):
            return
    print("  collecting site-level SEO metrics...")
    domain = registrable_domain(homepage)
    rank = tranco_rank(domain)
    opr = open_pagerank(domain)
    psi_seo, psi_perf = pagespeed_scores(homepage)
    db.execute("INSERT OR REPLACE INTO site_seo VALUES (?,?,?,?,?,?,?)",
               (name, domain, rank, opr, psi_seo, psi_perf,
                datetime.now(timezone.utc).isoformat()))
    db.commit()
    print(f"  rank={rank} openPR={opr} psi_seo={psi_seo} psi_perf={psi_perf}")


# ---------------------------------------------------------------- storage --
def init_db():
    os.makedirs(os.path.dirname(DB_PATH) or ".", exist_ok=True)
    db = sqlite3.connect(DB_PATH)
    db.executescript("""
        CREATE TABLE IF NOT EXISTS articles (
            url TEXT PRIMARY KEY, source TEXT, title TEXT,
            published TEXT, text TEXT, fetched_at TEXT);
        CREATE TABLE IF NOT EXISTS article_seo (
            url TEXT PRIMARY KEY, source TEXT, title_len INT, desc_len INT,
            has_canonical INT, has_og INT, h1_count INT, has_news_schema INT,
            has_published INT, has_author INT, is_https INT, lang TEXT,
            noindex INT, response_ms INT, onpage_score INT);
        CREATE TABLE IF NOT EXISTS site_seo (
            source TEXT PRIMARY KEY, domain TEXT, tranco_rank INT,
            open_pagerank REAL, psi_seo REAL, psi_perf REAL, checked_at TEXT);
    """)
    return db


def crawl_site(db, name, homepage, keywords):
    print(f"\n== {name} ==")
    update_site_seo(db, name, homepage)
    feeds = discover_feeds(name, homepage)
    if not feeds:
        print("  No feeds found. Add one to MANUAL_FEEDS or use a sitemap/Playwright.")
        return
    print(f"  {len(feeds)} feed(s) found")

    saved = 0
    for feed_url in feeds:
        r = polite_get(feed_url)
        if r is None:
            continue
        entries = feedparser.parse(r.content).entries
        print(f"  feed has {len(entries)} entries")
        for entry in entries:
            if saved >= MAX_ARTICLES_PER_SITE:
                return
            url = entry.get("link")
            if not url or db.execute("SELECT 1 FROM articles WHERE url=?", (url,)).fetchone():
                continue
            page = polite_get(url)
            if page is None:
                continue

            seo = extract_onpage_seo(page.text, url, int(page.elapsed.total_seconds() * 1000))
            db.execute(
                "INSERT OR REPLACE INTO article_seo VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                (url, name, seo["title_len"], seo["desc_len"], seo["has_canonical"],
                 seo["has_og"], seo["h1_count"], seo["has_news_schema"],
                 seo["has_published"], seo["has_author"], seo["is_https"],
                 seo["lang"], seo["noindex"], seo["response_ms"], seo["onpage_score"]))

            text = trafilatura.extract(page.text, include_comments=False)
            if not text:
                print(f"  [no text extracted] {url}")
                continue
            title = entry.get("title", "")
            if keywords and not any(k.lower() in (title + text).lower() for k in keywords):
                continue
            db.execute("INSERT INTO articles VALUES (?,?,?,?,?,?)",
                       (url, name, title, entry.get("published", ""), text,
                        datetime.now(timezone.utc).isoformat()))
            db.commit()
            saved += 1
            print(f"  saved (SEO {seo['onpage_score']}/100): {title[:60]}")


# ----------------------------------------------------------- prioritising --
def priority_report(db):
    rows = db.execute("""
        SELECT s.source, s.domain, s.tranco_rank, s.open_pagerank, s.psi_seo, s.psi_perf,
               (SELECT AVG(onpage_score) FROM article_seo a WHERE a.source = s.source),
               (SELECT COUNT(*) FROM articles a WHERE a.source = s.source)
        FROM site_seo s
    """).fetchall()

    results = []
    for source, domain, rank, opr, psi_seo, psi_perf, onpage, n_articles in rows:
        comps = {}
        if rank:
            comps["reach"] = max(0, 100 - 15 * math.log10(rank))   # rank 1e3 -> 55, 1e5 -> 25
        if opr is not None:
            comps["authority"] = opr * 10
        if onpage is not None:
            comps["onpage"] = onpage
        if psi_seo is not None:
            comps["psi_seo"] = psi_seo
        if comps:
            total_w = sum(WEIGHTS[k] for k in comps)
            score = sum(WEIGHTS[k] * v for k, v in comps.items()) / total_w
        else:
            score = 0
        results.append((score, source, rank, opr, psi_seo, onpage, n_articles))

    results.sort(reverse=True)
    print(f"\n{'#':<3}{'Channel':<18}{'Score':>6}{'Rank':>10}{'oPR':>6}{'PSI-SEO':>9}{'OnPage':>8}{'Arts':>6}")
    for i, (score, source, rank, opr, psi, onpage, n) in enumerate(results, 1):
        print(f"{i:<3}{source:<18}{score:>6.1f}{(rank or '-'):>10}"
              f"{(f'{opr:.1f}' if opr is not None else '-'):>6}"
              f"{(f'{psi:.0f}' if psi is not None else '-'):>9}"
              f"{(f'{onpage:.0f}' if onpage is not None else '-'):>8}{n:>6}")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--keywords", default="")
    ap.add_argument("--report", action="store_true", help="only print channel ranking")
    args = ap.parse_args()
    keywords = [k.strip() for k in args.keywords.split(",") if k.strip()]

    db = init_db()
    if not args.report:
        for name, homepage in SITES.items():
            crawl_site(db, name, homepage, keywords)
    priority_report(db)
    db.close()


if __name__ == "__main__":
    main()