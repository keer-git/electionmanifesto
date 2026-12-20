"""
TruthChain pipeline - follows the architecture diagram.

  News:      articles -> translate -> sanitize
  Manifesto: *_EN.txt -> promise extraction
  Both:      embed (pre-trained model) -> classify into beats -> Beats Store
  Finally:   match each promise with news in the same beat

Everything is stored in data/news.db (SQLite). No PostgreSQL needed.

Usage (run from the TruthChain folder):
  py pipeline.py translate --limit 200
  py pipeline.py sanitize
  py pipeline.py promises
  py pipeline.py classify
  py pipeline.py match
  py pipeline.py all            (sanitize, promises, classify, match - no translation)
  py pipeline.py status         (row counts of every table)
"""
import argparse
import re
import sqlite3
import sys
import time
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent
DATA_DIR = BASE_DIR / "data"
NEWS_DB = DATA_DIR / "news.db"

# Pre-trained language model used for embeddings (English).
EMBED_MODEL = "sentence-transformers/all-MiniLM-L6-v2"

# Beats = topic categories. Each description is embedded; every promise and
# news article is assigned to the beat whose description is most similar.
BEATS = {
    "Health": "hospitals, healthcare, doctors, medicines, health insurance, public health, nutrition",
    "Education": "schools, colleges, universities, students, teachers, scholarships, higher education, literacy",
    "Agriculture & Fisheries": "farmers, crops, paddy, rubber, coconut, fishermen, fisheries, fishing harbours, irrigation, minimum support price",
    "Employment & Economy": "jobs, unemployment, youth employment, wages, economy, budget, taxes, startups, GDP, public debt",
    "Industry & Technology": "industry, IT parks, technology, investment, manufacturing, digital, innovation, MSME",
    "Infrastructure & Transport": "roads, bridges, highways, railways, metro, airports, ports, buses, public transport, electricity, water supply",
    "Welfare & Pensions": "welfare pension, ration, food security, poverty, social security, kitchen, scheduled castes, tribes, disabled, elderly",
    "Women & Child Welfare": "women, safety of women, girls, children, anganwadi, gender equality, Kudumbashree",
    "Housing & Land": "houses, housing, LIFE mission, homeless, land, title deeds, urban housing, slums",
    "Environment & Climate": "environment, climate change, forests, pollution, waste management, renewable energy, flood, disaster, western ghats",
    "Law & Order": "police, law and order, crime, courts, justice, corruption, drugs, cyber crime, security",
    "Culture, Tourism & Sports": "tourism, culture, arts, sports, stadiums, heritage, cinema, language, festivals",
    "Governance & Local Bodies": "governance, panchayats, local self government, decentralisation, e-governance, transparency, public services",
}

PROMISE_CUES = re.compile(
    r"\b(will|shall|ensure|guarantee|provide|introduce|establish|implement|increase|"
    r"build|construct|create|set up|launch|extend|strengthen|promote|double|expand|"
    r"reduce|eliminate|upgrade|revive|bring|enact|start|initiate|develop|improve|"
    r"complete|achieve|make)\b",
    re.I,
)
SKIP_HEADINGS = re.compile(r"\b(manifesto|introduction|table of contents|page \d+|published by)\b", re.I)
URL_RE = re.compile(r"https?://\S+|www\.\S+")
TAG_RE = re.compile(r"<[^>]+>")
BOILERPLATE = re.compile(
    r"(read more|also read|follow us|subscribe|advertisement|click here|share this|"
    r"whatsapp|telegram|all rights reserved|copyright|sign up|newsletter)",
    re.I,
)


# ---------------------------------------------------------------- database

def connect():
    DATA_DIR.mkdir(exist_ok=True)
    db = sqlite3.connect(str(NEWS_DB))
    db.row_factory = sqlite3.Row
    db.executescript(
        """
        CREATE TABLE IF NOT EXISTS news_en (url TEXT PRIMARY KEY, title TEXT, text TEXT);
        CREATE TABLE IF NOT EXISTS news_clean (
            url TEXT PRIMARY KEY, source TEXT, title TEXT, published TEXT, text TEXT);
        CREATE TABLE IF NOT EXISTS promises (
            id TEXT PRIMARY KEY, party TEXT, year INTEGER, text TEXT);
        CREATE TABLE IF NOT EXISTS beats_store (
            kind TEXT, ref TEXT, party TEXT, year INTEGER, beat TEXT, score REAL,
            title TEXT, text TEXT, url TEXT, published TEXT, embedding BLOB,
            PRIMARY KEY (kind, ref));
        CREATE TABLE IF NOT EXISTS matches (
            promise_id TEXT, url TEXT, beat TEXT, score REAL,
            PRIMARY KEY (promise_id, url));
        """
    )
    return db


# ------------------------------------------------------- news: translation

def malayalam_ratio(text):
    letters = [c for c in text if c.isalpha()]
    if not letters:
        return 0.0
    return sum("\u0D00" <= c <= "\u0D7F" for c in letters) / len(letters)


def stage_translate(db, limit):
    """Translate Malayalam articles to English with Gemini (uses translator.py).
    English articles are copied through unchanged. Re-running continues where it stopped."""
    rows = db.execute(
        "SELECT url, title, text FROM articles WHERE url NOT IN (SELECT url FROM news_en)"
    ).fetchall()
    translated = copied = 0
    for row in rows:
        title, text = row["title"] or "", row["text"] or ""
        if malayalam_ratio(title + text) < 0.2:
            db.execute("INSERT OR REPLACE INTO news_en VALUES (?,?,?)", (row["url"], title, text))
            copied += 1
            continue
        if translated >= limit:
            continue
        try:
            from translator import translate_text
            combined = translate_text(f"{title}\n\n{text[:3000]}")
        except Exception as exc:
            print(f"Translation stopped: {exc}")
            break
        first, _, rest = combined.partition("\n")
        db.execute("INSERT OR REPLACE INTO news_en VALUES (?,?,?)",
                   (row["url"], first.strip(), rest.strip() or first.strip()))
        db.commit()
        translated += 1
        print(f"  translated {translated}/{limit}")
        time.sleep(2)
    db.commit()
    print(f"translate: {translated} translated, {copied} already English")


# --------------------------------------------------------- news: sanitize

def clean_text(text):
    text = TAG_RE.sub(" ", text or "")
    text = URL_RE.sub(" ", text)
    lines = [line.strip() for line in text.splitlines()]
    lines = [line for line in lines if line and not (BOILERPLATE.search(line) and len(line) < 140)]
    return re.sub(r"\s+", " ", " ".join(lines)).strip()


def stage_sanitize(db):
    """Remove HTML, links, boilerplate, short pieces and duplicate headlines."""
    rows = db.execute(
        "SELECT a.url, a.source, a.published, e.title, e.text "
        "FROM articles a JOIN news_en e ON a.url = e.url"
    ).fetchall()
    db.execute("DELETE FROM news_clean")
    seen, kept = set(), 0
    for row in rows:
        title = clean_text(row["title"])
        text = clean_text(row["text"])
        key = re.sub(r"\W+", "", title.lower())[:80]
        if len(text) < 200 or (key and key in seen):
            continue
        seen.add(key)
        db.execute("INSERT OR REPLACE INTO news_clean VALUES (?,?,?,?,?)",
                   (row["url"], row["source"], title, row["published"], text))
        kept += 1
    db.commit()
    print(f"sanitize: kept {kept} of {len(rows)} articles")


# --------------------------------------------- manifesto: promise extraction

def split_sentences(text):
    # join lines broken by the PDF layout, keep bullets and paragraphs as separators
    text = re.sub(r"(?<!\n)\n(?!\n|\s*[-\u2022*\u25cf\u25aa]|\s*\d+[.)])", " ", text)
    parts = re.split(r"(?<=[.!?])\s+|\n\s*(?:[-\u2022*\u25cf\u25aa]|\d+[.)])\s+|\n{2,}", text)
    cleaned = [re.sub(r"^[-\u2022*\u25cf\u25aa]\s*", "", re.sub(r"\s+", " ", p).strip())
               for p in parts if p and p.strip()]
    return [c for c in cleaned if c]


def stage_promises(db):
    """Pick promise-like sentences out of every data/<PARTY>/<YEAR>/*_EN.txt file."""
    files = sorted(DATA_DIR.glob("*/*/*_EN.txt"))
    if not files:
        print("promises: no *_EN.txt files found. Run translator.py first.")
        return
    for path in files:
        party, year = path.stem.split("_")[0], int(path.stem.split("_")[1])
        text = path.read_text(encoding="utf-8", errors="replace")
        db.execute("DELETE FROM promises WHERE party=? AND year=?", (party, year))
        count, seen = 0, set()
        for sentence in split_sentences(text):
            words = re.findall(r"[A-Za-z][A-Za-z'-]*", sentence)
            if not (6 <= len(words) <= 60) or SKIP_HEADINGS.search(sentence):
                continue
            if not PROMISE_CUES.search(sentence):
                continue
            key = sentence.lower()
            if key in seen:
                continue
            seen.add(key)
            count += 1
            db.execute("INSERT OR REPLACE INTO promises VALUES (?,?,?,?)",
                       (f"{party}_{year}_{count:04d}", party, year, sentence))
        print(f"promises: {party} {year}: {count} promises")
    db.commit()


# --------------------------------------------- embedding + beat classification

def load_model():
    try:
        from sentence_transformers import SentenceTransformer
    except ImportError:
        sys.exit("Install it first:  py -m pip install sentence-transformers")
    print(f"Loading embedding model {EMBED_MODEL} (first run downloads ~90 MB)...")
    return SentenceTransformer(EMBED_MODEL)


def encode(model, texts):
    return model.encode(texts, batch_size=32, normalize_embeddings=True,
                        show_progress_bar=True).astype("float32")


def stage_classify(db, min_score):
    """Embed promises and news, assign each to its closest beat, save to beats_store."""
    promises = db.execute("SELECT * FROM promises").fetchall()
    news = db.execute("SELECT * FROM news_clean").fetchall()
    if not promises or not news:
        print(f"classify: need data first (promises={len(promises)}, news={len(news)}). "
              "Run sanitize and promises.")
        return
    model = load_model()
    names = list(BEATS)
    beat_vecs = encode(model, [f"{n}: {d}" for n, d in BEATS.items()])

    items = []  # kind, ref, party, year, title, text, url, published, text-to-embed
    for p in promises:
        items.append(("promise", p["id"], p["party"], p["year"], "", p["text"], "", "", p["text"]))
    for n in news:
        items.append(("news", n["url"], "", None, n["title"], n["text"], n["url"],
                      n["published"], f"{n['title']}. {n['text'][:1000]}"))

    vecs = encode(model, [item[-1] for item in items])
    sims = vecs @ beat_vecs.T

    db.execute("DELETE FROM beats_store")
    counts = {}
    for item, vec, sim in zip(items, vecs, sims):
        best = int(sim.argmax())
        score = float(sim[best])
        beat = names[best] if score >= min_score else "Other"
        counts[(item[0], beat)] = counts.get((item[0], beat), 0) + 1
        db.execute("INSERT OR REPLACE INTO beats_store VALUES (?,?,?,?,?,?,?,?,?,?,?)",
                   (item[0], item[1], item[2], item[3], beat, score,
                    item[4], item[5], item[6], item[7], vec.tobytes()))
    db.commit()
    print("\nBeats Store contents:")
    for (kind, beat), n in sorted(counts.items()):
        print(f"  {kind:8} {beat:28} {n}")


# ------------------------------------------------------------------ matching

def stage_match(db, top_k, min_score):
    """For each promise, find the most similar news articles inside the same beat."""
    import numpy as np

    promises = db.execute(
        "SELECT * FROM beats_store WHERE kind='promise' AND beat != 'Other'").fetchall()
    news = db.execute("SELECT * FROM beats_store WHERE kind='news'").fetchall()
    if not promises or not news:
        print("match: run classify first.")
        return
    news_vecs = np.vstack([np.frombuffer(n["embedding"], dtype="float32") for n in news])
    news_beats = np.array([n["beat"] for n in news])

    db.execute("DELETE FROM matches")
    total = 0
    for p in promises:
        pvec = np.frombuffer(p["embedding"], dtype="float32")
        idx = np.where(news_beats == p["beat"])[0]
        if len(idx) == 0:
            continue
        sims = news_vecs[idx] @ pvec
        for pos in np.argsort(-sims)[:top_k]:
            if sims[pos] >= min_score:
                db.execute("INSERT OR REPLACE INTO matches VALUES (?,?,?,?)",
                           (p["ref"], news[idx[pos]]["url"], p["beat"], float(sims[pos])))
                total += 1
    db.commit()
    print(f"match: {total} promise-news matches saved")


# ----------------------------------------------------------------------- CLI

def stage_status(db):
    for table in ("articles", "news_en", "news_clean", "promises", "beats_store", "matches"):
        try:
            n = db.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0]
        except sqlite3.OperationalError:
            n = "missing"
        print(f"  {table:12} {n}")


def main():
    ap = argparse.ArgumentParser(description="TruthChain pipeline")
    ap.add_argument("stage", choices=["translate", "sanitize", "promises", "classify",
                                      "match", "all", "status"])
    ap.add_argument("--limit", type=int, default=200, help="max articles to translate per run")
    ap.add_argument("--min-beat-score", type=float, default=0.15)
    ap.add_argument("--top-k", type=int, default=3)
    ap.add_argument("--min-match-score", type=float, default=0.45)
    args = ap.parse_args()

    db = connect()
    try:
        if args.stage == "status":
            stage_status(db)
            return
        if args.stage == "translate":
            stage_translate(db, args.limit)
        if args.stage in ("sanitize", "all"):
            stage_translate(db, 0)  # copies English articles through (no API calls)
            stage_sanitize(db)
        if args.stage in ("promises", "all"):
            stage_promises(db)
        if args.stage in ("classify", "all"):
            stage_classify(db, args.min_beat_score)
        if args.stage in ("match", "all"):
            stage_match(db, args.top_k, args.min_match_score)
    finally:
        db.close()


if __name__ == "__main__":
    main()