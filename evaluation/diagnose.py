"""Replay cached invalid replies only. Requires explicit --live."""
import argparse
from collections import Counter

from evaluation.benchmark import DATA, bedrock, cached, sample
from shared.llm import classify, PROMPT


def diagnose(live):
    model = "amazon.nova-lite-v1:0"
    rows = sample()
    failed = [text for text in rows.text.unique()
              if cached(None, model, text, DATA / "bedrock_cache", prompt=PROMPT)["label"] is None]
    print(len(failed), "unique invalid reviews")
    if live:
        client = bedrock()
        counts = Counter()
        for text in failed:
            result = classify(client, model, text, debug=True, prompt=PROMPT)
            label = result["raw"]
            category = label if label in ("positive", "negative", "neutral") else "other"
            counts[result["reason"], category] += 1
        print(counts)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--live", action="store_true")
    diagnose(parser.parse_args().live)
