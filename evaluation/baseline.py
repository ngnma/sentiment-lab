"""Evaluate the saved LR pipeline on validation reviews only."""
from pathlib import Path

import pandas as pd
from joblib import load
from sklearn.metrics import accuracy_score, classification_report, f1_score

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data"


def evaluate():
    train = pd.read_csv(DATA / "inputs/train.csv")
    valid = pd.read_csv(DATA / "inputs/valid.csv")
    model = load(ROOT / "model/classic_pipeline.joblib")
    probabilities = model.predict_proba(valid.text.fillna(""))
    valid["prediction"] = model.classes_[probabilities.argmax(axis=1)]
    valid["confidence"] = probabilities.max(axis=1)
    valid["correct"] = valid.prediction == valid.sentiment

    clean = valid[~valid.text.isin(train.text)].copy()
    for name, rows in [("Full", valid), ("No exact train overlap", clean)]:
        accuracy = accuracy_score(rows.sentiment, rows.prediction)
        f1 = f1_score(rows.sentiment, rows.prediction, average="macro")
        print(f"{name} ({len(rows)}): accuracy={accuracy:.3f}, macro F1={f1:.3f}")

    print(classification_report(clean.sentiment, clean.prediction, digits=3))
    bands = pd.cut(clean.confidence, [0.5, 0.6, 0.7, 0.8, 0.9, 1], include_lowest=True)
    print(clean.groupby(bands, observed=True).correct.agg(["size", "mean", "sum"]))
    errors = clean[~clean.correct].sort_values("confidence", ascending=False)
    errors.to_csv(DATA / "lr_validation_errors.csv", index=False)


if __name__ == "__main__":
    evaluate()
