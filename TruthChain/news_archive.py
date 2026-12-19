"""
TruthChain archive crawler: collects news published between two months
(default: January 2021 up to the current month).

RSS feeds only show recent news, so this script uses the Wayback Machine's
CDX index to list article URLs archived in each month, then:
  1. fetches each page (live site first, archived copy as fallback),
  2. reads the page's real publish date,
  3. keeps it only if the date falls inside your range,
  4. saves it into the same data/news.db `articles` table.

Put this file in the SAME folder as news_crawler.py (it imports from it).

Examples:
  py news_archive.py --sites Mathrubhumi --start 2021-03 --end 2021-04 --per-month 10
  py news_archive.py --start 2021-01 --end 2026-10 --keywords LDF,UDF,election,പ്രകടനപത്രിക
"""
import argparse
import calendar
import random
import time
from datetime import datetime, timezone
from urllib.parse import urlparse

import trafilatura

from news_crawler import SITES, init_db, polite_get, session

CDX_URL = "https://web.archive.org/cdx/search/cdx"
ARCHIVE_DELAY = 3.0      # seconds between archive.org requests (be gentle)
_last_archive = 0.0

SKIP_PARTS = ("/tag/", "/tags/", "/author/", "/category/", "/search", "/page/",
              "/topic/", "/topics/", "/amp/")
SKIP_EXT = (".jpg", ".jpeg", ".png", ".gif", ".webp", ".css", ".js", ".xml",
            ".pdf", ".ico", ".svg", ".json")


def archive_get(url, **kw):
    """GET from archive.org with delay and retry on rate limiting."""
    global _last_archive
    for attempt in range(3):
        wait = ARCHIVE_DELAY - (time.time() - _last_archive)
        if wait > 0:
            time.sleep(wait)
        try:
            r = session.get(url, timeout=90, **kw)
            _last_archive = time.time()
            if r.status_code == 404:
                return None
            if r.status_code in (429, 503):
                print("   [archive.org busy, waiting...]")
                time.sleep(30 * (attempt + 1))
                continue
            r.raise_for_status()
            return r
        except Exception as e:
            _last_archive = time.time()
            print(f"   [archive.org error] {str(e)[:100]}")
            time.sleep(5)
    return None


def looks_like_article(url):
    p = urlparse(url)
    path = p.path.lower()
    if path.endswith(SKIP_EXT) or any(x in path for x in SKIP_PARTS):
        return False
    segments = [s for s in path.split("/") if s]
    return len(segments) >= 2 and len(path) >= 20


def month_range(start, end):
    """Yield (year, month) from 'YYYY-MM' start to 'YYYY-MM' end, inclusive."""
    y, m = map(int, start.split("-"))
    ey, em = map(int, end.split("-"))
    while (y, m) <= (ey, em):
        yield y, m
        m += 1
        if m > 12:
            y, m = y + 1, 1


def cdx_rows(query, match_type, start, end):
    """List (timestamp, original_url) archived between start and end."""
    params = {
        "url": query, "matchType": match_type, "from": start, "to": end,
        "output": "json", "fl": "timestamp,original",
        "filter": ["statuscode:200", "mimetype:text/html"],
        "collapse": "urlkey", "limit": 8000,
    }
    r = archive_get(CDX_URL, params=params)
    if r is None or not r.text.strip():
        return []
    try:
        data = r.json()
    except Exception:
        return []
    return [(row[0], row[1]) for row in data[1:]]   # first row is the header


def fetch_page(url, timestamp):
    """Live page first; fall back to the archived copy (raw, no toolbar)."""
    r = polite_get(url)
    if r is not None:
        return r.text
    r = archive_get(f"https://web.archive.org/web/{timestamp}id_/{url}")
    return r.text if r is not None else None


def already_checked(db, url, start, end):
    """Skip URLs we already know are useless for the current date range."""
    row = db.execute("SELECT pub_date FROM archive_checked WHERE url=?", (url,)).fetchone()
    if not row:
        return False
    d = row[0] or ""
    return d == "" or not (start <= d[:7] <= end)


def mark_checked(db, url, pub_date=""):
    db.execute("INSERT OR REPLACE INTO archive_checked VALUES (?,?)", (url, pub_date))


def crawl_site(db, name, homepage, keywords, start, end, per_month, max_tries):
    print(f"\n== {name} (archive {start} to {end}) ==")
    host = urlparse(homepage).netloc
    if host.startswith("www."):
        query, match_type = host[4:], "domain"
    else:
        query, match_type = host, "host"

    rng = random.Random(42)
    for y, m in month_range(start, end):
        ym = f"{y}-{m:02d}"
        last_day = calendar.monthrange(y, m)[1]
        rows = cdx_rows(query, match_type, f"{y}{m:02d}01", f"{y}{m:02d}{last_day}")
        cands = [(ts, u) for ts, u in rows if looks_like_article(u)]
        rng.shuffle(cands)   # archive lists URLs alphabetically; shuffle to avoid bias
        print(f"  {ym}: {len(rows)} archived URLs, {len(cands)} look like articles")

        saved = tries = 0
        for ts, url in cands:
            if saved >= per_month or tries >= max_tries:
                break
            if db.execute("SELECT 1 FROM articles WHERE url=?", (url,)).fetchone():
                continue
            if already_checked(db, url, start, end):
                continue
            tries += 1

            html = fetch_page(url, ts)
            if not html:
                mark_checked(db, url)
                continue

            try:
                meta = trafilatura.extract_metadata(html)
            except Exception:
                meta = None
            date = (meta.date if meta and meta.date else "") or ""
            if not date or not (start <= date[:7] <= end):   # real publish date must be in range
                mark_checked(db, url, date)
                continue

            text = trafilatura.extract(html, include_comments=False)
            if not text:
                mark_checked(db, url)
                continue

            title = (meta.title if meta and meta.title else "") or ""
            if keywords and not any(k.lower() in (title + text).lower() for k in keywords):
                continue   # not marked, so a later run with other keywords can retry it

            db.execute("INSERT INTO articles VALUES (?,?,?,?,?,?)",
                       (url, name, title, date, text,
                        datetime.now(timezone.utc).isoformat()))
            mark_checked(db, url, date)
            db.commit()
            saved += 1
            print(f"    saved [{date}]: {title[:60]}")
        db.commit()
        print(f"  {ym}: saved {saved} article(s) after {tries} page checks")


def main():
    now_ym = datetime.now().strftime("%Y-%m")
    ap = argparse.ArgumentParser()
    ap.add_argument("--start", default="2021-01", help="first month, YYYY-MM (default 2021-01)")
    ap.add_argument("--end", default=now_ym, help="last month, YYYY-MM (default: current month)")
    ap.add_argument("--keywords", default="", help="comma-separated; keep only matching articles")
    ap.add_argument("--sites", default="", help="comma-separated channel names (default: all)")
    ap.add_argument("--per-month", type=int, default=30, help="max articles saved per site per month")
    ap.add_argument("--max-tries", type=int, default=100, help="max pages checked per site per month")
    args = ap.parse_args()

    keywords = [k.strip() for k in args.keywords.split(",") if k.strip()]
    wanted = [s.strip().lower() for s in args.sites.split(",") if s.strip()]
    n_months = len(list(month_range(args.start, args.end)))
    print(f"Range: {args.start} to {args.end} ({n_months} months)")

    db = init_db()
    db.execute("CREATE TABLE IF NOT EXISTS archive_checked (url TEXT PRIMARY KEY, pub_date TEXT)")
    for name, homepage in SITES.items():
        if wanted and name.lower() not in wanted:
            continue
        crawl_site(db, name, homepage, keywords, args.start, args.end,
                   args.per_month, args.max_tries)
    db.close()
    print("\nDone. Articles are in data/news.db (table: articles).")


if __name__ == "__main__":
    main()