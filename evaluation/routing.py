"""Compare routing thresholds offline with python -m evaluation.routing."""
import pandas as pd
from sklearn.metrics import f1_score

from evaluation.benchmark import DATA, PRICES, cached, sample
from shared.router import use_llm


def sweep(rows, model, prompt=None):
    results = [cached(None, model, text, DATA / "bedrock_cache", prompt) for text in rows.text]
    llm = pd.DataFrame(results, index=rows.index)
    for percent in range(50, 101):
        threshold = percent / 100
        calls = use_llm(rows.confidence, threshold)
        selected = llm[calls]
        prediction = llm.label.where(calls).fillna(rows.lr)
        yield dict(model=model, threshold=threshold, calls=int(calls.sum()),
                   invalid=int(selected.label.isna().sum()),
                   macro_f1=f1_score(rows.sentiment, prediction, average="macro"),
                   negative_recall=(prediction[rows.sentiment == "negative"] == "negative").mean(),
                   invalid_rate=selected.label.isna().mean(),
                   cost_per_1000_usd=selected.cost_usd.sum() * 1000 / len(rows),
                   llm_p95_ms=selected.latency_ms.quantile(.95))


if __name__ == "__main__":
    rows = sample()
    scores = pd.DataFrame(result for model in PRICES for result in sweep(rows, model))
    scores.to_csv(DATA / "routing.csv", index=False)
    eligible = scores.query("macro_f1 >= .88 and invalid_rate <= .06 and "
                            "cost_per_1000_usd <= .01 and llm_p95_ms <= 1500")
    print(eligible.sort_values(["macro_f1", "calls"], ascending=[False, True]).head(6).to_string(index=False))
