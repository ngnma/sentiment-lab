"""Evaluate the frozen policy. Never use test scores to tune routing."""
import argparse
from pathlib import Path

import pandas as pd
from sklearn.metrics import f1_score, recall_score

from evaluation.benchmark import DATA, cached
from classic_ml.app import THRESHOLD
from classic_ml.predict import predict
from shared.llm import LITE, bedrock
from shared.router import use_llm


def reviews():
    def read(split):
        df = pd.read_csv(DATA / "inputs" / f"{split}.csv")
        df["key"] = df.text.fillna("").str.lower().str.split().str.join(" ")
        return df

    seen = set(read("train").key) | set(read("valid").key) | {""}
    test = read("test")
    rows = test[~test.key.isin(seen)].drop_duplicates("key").copy()
    rows["text"] = rows.text.str.strip()
    assert rows.text.str.len().max() <= 5000
    assert set(rows.sentiment) == {"negative", "positive"}
    return rows.reset_index(drop=True)


def evaluate(live):
    rows = reviews()
    lr = pd.DataFrame([predict(text) for text in rows.text])
    routed = use_llm(lr.score, THRESHOLD)
    print(len(rows), "reviews,", routed.sum(), "routed")
    directory = DATA / "test_cache"
    directory.mkdir(exist_ok=True)
    client = bedrock() if live else None
    results = []
    for i, text in enumerate(rows.text, 1):
        results.append(cached(client, LITE, text, directory))
        if i % 100 == 0:
            print(i)
    llm = pd.DataFrame(results)
    lines = ["# Final evaluation", "",
             f"{len(rows)} distinct test reviews including {(rows.sentiment == 'negative').sum()} negative reviews. "
             f"Nova Lite v2, LR threshold {THRESHOLD}. Invalid replies use LR.", "",
             "| Policy | Macro F1 | Negative recall | Calls | Invalid | USD/1K |",
             "|---|---:|---:|---:|---:|---:|"]
    for name, calls in [("LR", routed & False), ("Lite on all", routed | True), ("Hybrid", routed)]:
        pred = llm.label.where(calls).fillna(lr.label)
        f1 = f1_score(rows.sentiment, pred, average="macro")
        recall = recall_score(rows.sentiment, pred, pos_label="negative")
        cost = llm.cost_usd[calls].sum() * 1000 / len(rows)
        lines.append(f"| {name} | {f1:.2%} | {recall:.2%} | {calls.sum()} | "
                     f"{llm.label[calls].isna().sum()} | {cost:.5f} |")
    lines += ["", "Offline simulation using recorded Bedrock replies. Prices cover reported tokens only. "
              "See [method and limitations](README.md#final-evaluation)."]
    report = "\n".join(lines) + "\n"
    Path(__file__).with_name("final.md").write_text(report)
    print(report)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--live", action="store_true")
    evaluate(parser.parse_args().live)
