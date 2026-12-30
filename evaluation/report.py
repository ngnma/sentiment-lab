"""Build a Markdown report from aggregate scores, or refresh them from local caches."""
import argparse
from pathlib import Path

import pandas as pd
from sklearn.metrics import f1_score

from evaluation.routing import sample, sweep
from shared.llm import LITE, PROMPT

HERE = Path(__file__).parent
SCORES = HERE / "scores.csv"


def refresh():
    rows = sample()
    scores = [dict(policy="LR", reviews=len(rows), calls=0, invalid=0, cost_per_1000_usd=0,
                   macro_f1=f1_score(rows.sentiment, rows.lr, average="macro"),
                   negative_recall=(rows.lr[rows.sentiment == "negative"] == "negative").mean())]
    for policy, model, prompt in [("Micro", "amazon.nova-micro-v1:0", PROMPT),
                                  ("Lite v1", LITE, PROMPT), ("Lite v2", LITE, None)]:
        for result in sweep(rows, model, prompt):
            scores.append(dict(policy=policy, reviews=len(rows), **result))
    pd.DataFrame(scores).to_csv(SCORES, index=False)


def table(scores):
    lines = ["| Policy | Threshold | Macro F1 | Negative recall | Calls | Invalid | LLM p95 (ms) | USD/1K |",
             "|---|---:|---:|---:|---:|---:|---:|---:|"]
    for r in scores.itertuples():
        threshold = f"{r.threshold:.2f}" if r.calls else "—"
        invalid = f"{r.invalid} ({r.invalid_rate:.1%})" if r.calls else "—"
        latency = f"{r.llm_p95_ms:.0f}" if r.calls else "—"
        lines.append(f"| {r.policy} | {threshold} | {r.macro_f1:.2%} | {r.negative_recall:.1%} "
                     f"| {r.calls} | {invalid} | {latency} | {r.cost_per_1000_usd:.5f} |")
    return "\n".join(lines)


def report():
    scores = pd.read_csv(SCORES)
    full = scores[scores.threshold.isna() | (scores.threshold == 1)]
    selected = scores[scores.threshold.isin([.75, .80, .84, .85, .90, .95, .96])]
    eligible = scores.query("macro_f1 >= .88 and invalid_rate <= .06 and "
                            "cost_per_1000_usd <= .01 and llm_p95_ms <= 1500")
    best = eligible.sort_values(["macro_f1", "calls"], ascending=[False, True]).drop_duplicates("policy")
    text = f"""# Validation results

{int(scores.reviews.iloc[0])} reviews after excluding exact training matches. All LLM policies use LR for invalid replies.
Lite v2 changes the prompt only. Invalid rates use routed calls as the denominator.
Latency covers cached Bedrock request times. Cost covers tokens per 1,000 incoming reviews.

## LR and full LLM coverage

{table(full)}

## Highest qualifying macro F1 per policy

Targets are at least 88% macro F1, at most 6% invalid replies, 1,500 ms LLM p95 and $0.01 per 1,000 reviews.
Ties favour fewer calls. A missing policy met no qualifying threshold.

{table(best)}

## Selected thresholds

Call the LLM when LR confidence is at or below the threshold. [All scores](scores.csv)

{table(selected)}
"""
    (HERE / "results.md").write_text(text)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--refresh", action="store_true", help="Recalculate from local inputs and caches")
    if parser.parse_args().refresh:
        refresh()
    report()
