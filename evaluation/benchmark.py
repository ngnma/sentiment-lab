"""Run from repo root with python -m evaluation.benchmark. Live calls require --live."""
import argparse
import hashlib
import json
from time import sleep

import pandas as pd
from joblib import load
from sklearn.metrics import f1_score, recall_score

from evaluation.baseline import DATA, ROOT
from shared.llm import PRICES, PROMPT, SETTINGS, prompt_for, bedrock, classify


def sample(limit=None):
    train = pd.read_csv(DATA / "inputs/train.csv")
    valid = pd.read_csv(DATA / "inputs/valid.csv")
    rows = valid[~valid.text.isin(train.text)].sample(frac=1, random_state=42)
    if limit is not None:
        rows = rows.head(limit)
    lr = load(ROOT / "model/classic_pipeline.joblib")
    probs = lr.predict_proba(rows.text)
    rows["lr"] = lr.classes_[probs.argmax(axis=1)]
    rows["confidence"] = probs.max(axis=1)
    return rows


def cached(client, model, text, directory, prompt=None):
    prompt = prompt or prompt_for(model)
    key = json.dumps([model, prompt, SETTINGS, text])
    path = directory / (hashlib.sha256(key.encode()).hexdigest() + ".json")
    if not path.exists():
        if client is None:
            raise FileNotFoundError(f"Missing cached prediction: {path}")
        # Offline benchmarks can wait for quota to reset without blocking API users.
        for delay in (5, 15, 30, 60, None):
            try:
                result = classify(client, model, text, prompt=prompt)
                break
            except client.exceptions.ThrottlingException:
                if delay is None:
                    raise
                sleep(delay)
        path.write_text(json.dumps(result))
    return json.loads(path.read_text())


def metrics(rows):
    labels = ["negative", "positive"]
    truth, pred = rows.sentiment, rows.label.fillna("invalid")
    recall = recall_score(truth, pred, average=None, labels=labels, zero_division=0)
    return dict(macro_f1=f1_score(truth, pred, labels=labels, average="macro", zero_division=0),
                negative_recall=recall[0], positive_recall=recall[1],
                invalid_rate=rows.label.isna().mean(),
                lr_errors_fixed=((rows.lr != truth) & (pred == truth)).sum(),
                lr_correct_lost=((rows.lr == truth) & (pred != truth)).sum(),
                p50_ms=rows.latency_ms.median(), p95_ms=rows.latency_ms.quantile(.95),
                input_tokens=rows.input_tokens.sum(), output_tokens=rows.output_tokens.sum(),
                cost_per_1000_usd=rows.cost_usd.mean() * 1000)


def benchmark(client, rows, directory, original=False):
    import mlflow

    directory.mkdir(parents=True, exist_ok=True)
    mlflow.set_tracking_uri("http://127.0.0.1:5000")
    mlflow.set_experiment("sentiment-benchmark")
    for model in PRICES:
        prompt = PROMPT if original else prompt_for(model)
        with mlflow.start_run(run_name=model):
            mlflow.log_params(dict(model=model, prompt=prompt, **SETTINGS, reviews=len(rows), seed=42))
            results = [cached(client, model, text, directory, prompt) for text in rows.text]
            scored = rows.join(pd.DataFrame(results, index=rows.index))
            scores = metrics(scored)
            mlflow.log_metrics(scores)
            print(model, {k: round(float(v), 5) for k, v in scores.items()})


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--original", action="store_true", help="Use the original prompt for both models")
    parser.add_argument("--live", action="store_true", help="Send validation reviews to Bedrock")
    parser.add_argument("--limit", type=int, default=20)
    args = parser.parse_args()
    if args.limit < 1:
        parser.error("limit must be positive")
    rows = sample(args.limit)
    print(f"{len(rows)} reviews, LR macro F1: {f1_score(rows.sentiment, rows.lr, average='macro'):.3f}")
    if args.live:
        benchmark(bedrock(), rows, DATA / "bedrock_cache", args.original)
