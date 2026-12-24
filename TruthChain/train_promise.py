"""
Train a "promise / not a promise" sentence classifier, then use it to
extract promises from manifesto text files.

Train (compares TF-IDF and SBERT models, keeps the best, saves it):
  py train_promise.py --data labeled.csv
  py train_promise.py --data labeled.xlsx --text-col sentence --label-col label
  py train_promise.py --data labeled.csv --models tfidf        (no SBERT needed)

Extract promises from a manifesto:
  py train_promise.py --predict data/LDF/2021/LDF_2021_EN.txt
  py train_promise.py --predict data/LDF/2021/LDF_2021_EN.txt --threshold 0.7

Install:  py -m pip install scikit-learn pandas joblib openpyxl sentence-transformers
"""
import argparse
import re
import sys
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import classification_report, f1_score, precision_score, recall_score
from sklearn.model_selection import train_test_split
from sklearn.pipeline import make_pipeline

MODEL_PATH = "promise_clf.joblib"
SBERT_NAME = "sentence-transformers/all-MiniLM-L6-v2"

POSITIVE = {"1", "yes", "y", "true", "promise", "promises", "p"}
NEGATIVE = {"0", "no", "n", "false", "not promise", "not_promise", "non-promise",
            "non promise", "notpromise", "none", "other"}

# the old rule from pipeline.py, kept only as a baseline to compare against
REGEX_BASELINE = re.compile(
    r"\b(will|shall|ensure|guarantee|provide|introduce|establish|implement|increase|"
    r"build|construct|create|set up|launch|extend|strengthen|promote|double|expand|"
    r"reduce|eliminate|upgrade|revive|bring|enact|start|initiate|develop|improve|"
    r"complete|achieve|make)\b", re.I)


# ------------------------------------------------------------------ data

def load_data(path, text_col, label_col):
    p = Path(path)
    if p.suffix.lower() in (".xlsx", ".xls"):
        df = pd.read_excel(p)
    else:
        df = pd.read_csv(p, encoding="utf-8-sig")

    lower = {c.lower(): c for c in df.columns}
    if label_col is None:  # prefer a column literally named like a label
        for name in ("label", "labels", "class", "target", "is_promise", "promise"):
            if name in lower:
                label_col = lower[name]
                break
    if text_col is None:
        for name in ("text", "sentence", "promise_text", "sentences"):
            if name in lower and lower[name] != label_col:
                text_col = lower[name]
                break
    if label_col is None:  # otherwise: a column with only 2-3 distinct values
        cands = [c for c in df.columns if 2 <= df[c].dropna().nunique() <= 3]
        if not cands:
            sys.exit(f"Could not find the label column. Columns: {list(df.columns)}. Use --label-col.")
        label_col = cands[-1]
    if text_col is None:  # the text column with the longest average length
        texts = [c for c in df.columns
                 if c != label_col and not pd.api.types.is_numeric_dtype(df[c])]
        if not texts:
            sys.exit(f"Could not find the text column. Columns: {list(df.columns)}. Use --text-col.")
        text_col = max(texts, key=lambda c: df[c].astype(str).str.len().mean())
    print(f"Using text column '{text_col}' and label column '{label_col}'")

    df = df[[text_col, label_col]].dropna()
    df.columns = ["text", "label"]
    df["text"] = df["text"].astype(str).str.strip()
    df = df[df["text"].str.len() > 0].drop_duplicates(subset="text")
    df["label"] = to_binary(df["label"])
    return df.reset_index(drop=True)


def to_binary(series):
    out, bad = [], set()
    for v in series:
        s = str(v).strip().lower()
        if s in POSITIVE:
            out.append(1)
        elif s in NEGATIVE:
            out.append(0)
        else:
            try:
                f = float(s)
                if f in (0.0, 1.0):
                    out.append(int(f))
                    continue
            except ValueError:
                pass
            bad.add(str(v))
            out.append(-1)
    if bad:
        sys.exit(f"Unrecognised label values: {sorted(bad)[:10]}. Use 1/0 or promise/not promise.")
    return out


# -------------------------------------------------------------- features

_sbert = None


def embed(texts):
    global _sbert
    if _sbert is None:
        from sentence_transformers import SentenceTransformer
        print(f"Loading {SBERT_NAME} ...")
        _sbert = SentenceTransformer(SBERT_NAME)
    texts = list(texts)
    return _sbert.encode(texts, batch_size=32, normalize_embeddings=True,
                         show_progress_bar=len(texts) > 200).astype("float32")


def fit_model(kind, texts, y):
    if kind == "tfidf":
        clf = make_pipeline(
            TfidfVectorizer(ngram_range=(1, 2), sublinear_tf=True),
            LogisticRegression(max_iter=2000, class_weight="balanced", C=5),
        ).fit(list(texts), y)
    else:
        clf = LogisticRegression(max_iter=2000, class_weight="balanced", C=2).fit(embed(texts), y)
    return {"kind": kind, "clf": clf}


def predict_proba(model, texts):
    texts = list(texts)
    if not texts:
        return np.array([])
    if model["kind"] == "sbert":
        return model["clf"].predict_proba(embed(texts))[:, 1]
    return model["clf"].predict_proba(texts)[:, 1]


# -------------------------------------------------------------- training

def train(args):
    df = load_data(args.data, args.text_col, args.label_col)
    counts = df["label"].value_counts().to_dict()
    print(f"\n{len(df)} sentences: {counts.get(1, 0)} promises, {counts.get(0, 0)} not promises")
    if min(counts.get(0, 0), counts.get(1, 0)) < 20:
        sys.exit("Need at least 20 examples of each class to train.")
    if min(counts.values()) / len(df) < 0.1:
        print("Warning: one class is under 10% of the data. Watch precision and recall, not accuracy.")

    Xtr, Xte, ytr, yte = train_test_split(
        df["text"], df["label"], test_size=0.2, stratify=df["label"], random_state=42)

    base = np.array([1 if REGEX_BASELINE.search(t) else 0 for t in Xte])
    print("\n=== Baseline: old regex rule from pipeline.py ===")
    print(classification_report(yte, base, target_names=["not promise", "promise"], digits=3))
    regex_f1 = f1_score(yte, base)
    best = {"f1": -1, "kind": None}

    results = {}
    for kind in [k.strip() for k in args.models.split(",") if k.strip()]:
        try:
            model = fit_model(kind, Xtr, ytr)
            proba = predict_proba(model, Xte)
        except ImportError:
            print(f"\nSkipping {kind}: sentence-transformers is not installed.")
            continue
        pred = (proba >= 0.5).astype(int)
        f1 = f1_score(yte, pred)
        results[kind] = (model, proba)
        print(f"\n=== {kind} + logistic regression ===")
        print(classification_report(yte, pred, target_names=["not promise", "promise"], digits=3))
        if f1 > best["f1"]:
            best = {"f1": f1, "kind": kind}

    if not results:
        sys.exit("No model could be trained.")

    print(f"\nBest model: {best['kind']} (promise F1 = {best['f1']:.3f}; regex baseline = {regex_f1:.3f})")
    if best["f1"] <= regex_f1:
        print("Note: the model does not beat the regex rule on this test set. "
              "Label more varied sentences (especially promises without words like 'will') to see a gain.")
    proba = results[best["kind"]][1]
    print("\nThreshold  precision  recall  f1")
    for t in (0.3, 0.4, 0.5, 0.6, 0.7, 0.8):
        pred = (proba >= t).astype(int)
        print(f"   {t:.1f}      {precision_score(yte, pred, zero_division=0):.3f}     "
              f"{recall_score(yte, pred):.3f}   {f1_score(yte, pred):.3f}")

    final = fit_model(best["kind"], df["text"], df["label"])  # refit on all the data
    joblib.dump(final, MODEL_PATH)
    print(f"\nSaved {MODEL_PATH}")
    print("Higher threshold = fewer but cleaner promises; lower = catches more.")


# ------------------------------------------------------------ prediction

def split_sentences(text):
    try:
        from pipeline import split_sentences as ss  # same splitter the pipeline uses
        return ss(text)
    except Exception:
        text = re.sub(r"(?<!\n)\n(?!\n)", " ", text)
        parts = re.split(r"(?<=[.!?])\s+|\n{2,}", text)
        return [re.sub(r"\s+", " ", p).strip() for p in parts if p.strip()]


def predict(args):
    if not Path(MODEL_PATH).exists():
        sys.exit(f"{MODEL_PATH} not found. Train first with --data.")
    model = joblib.load(MODEL_PATH)
    text = Path(args.predict).read_text(encoding="utf-8", errors="replace")

    sentences, seen = [], set()
    for s in split_sentences(text):
        n = len(re.findall(r"[A-Za-z][A-Za-z'-]*", s))
        if 6 <= n <= 60 and s.lower() not in seen:
            seen.add(s.lower())
            sentences.append(s)

    proba = predict_proba(model, sentences)
    rows = [(s, float(p)) for s, p in zip(sentences, proba) if p >= args.threshold]
    out = pd.DataFrame(rows, columns=["sentence", "probability"]).sort_values(
        "probability", ascending=False)
    out_path = Path(args.predict).with_name(Path(args.predict).stem + "_promises.csv")
    out.to_csv(out_path, index=False, encoding="utf-8-sig")
    print(f"{len(out)} promises out of {len(sentences)} sentences (threshold {args.threshold})")
    print(f"Saved {out_path}")
    for s, p in rows[:10]:
        print(f"  {p:.2f}  {s[:110]}")


def main():
    ap = argparse.ArgumentParser(description="Promise / not-promise classifier")
    ap.add_argument("--data", help="labelled .csv or .xlsx to train on")
    ap.add_argument("--text-col", help="name of the sentence column (auto-detected if omitted)")
    ap.add_argument("--label-col", help="name of the label column (auto-detected if omitted)")
    ap.add_argument("--models", default="tfidf,sbert", help="comma list: tfidf, sbert")
    ap.add_argument("--predict", help="manifesto .txt file to extract promises from")
    ap.add_argument("--threshold", type=float, default=0.5)
    args = ap.parse_args()
    if args.predict:
        predict(args)
    elif args.data:
        train(args)
    else:
        ap.print_help()


if __name__ == "__main__":
    main()