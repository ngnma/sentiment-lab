# Reproduce the sentiment benchmark

Run these commands from the repository root in a virtual environment.

## Rebuild the tables without AWS

```bash
python -m pip install -r evaluation/requirements.txt
python -m evaluation.report
```

This renders [results.md](results.md) from [aggregate scores](scores.csv). No reviews, credentials or API calls are needed. This step reproduces the tables only.

## Recalculate from saved predictions

You need the saved LR pipeline, original train.csv and valid.csv under data/inputs (columns text and sentiment), and data/bedrock_cache for both prompts. The data and cache are excluded from version control.

```bash
python -m evaluation.baseline
python -m evaluation.routing
python -m evaluation.report --refresh
python -m pytest classic_ml/tests
```

The baseline reports full and filtered scores. Routing writes data/routing.csv for the current prompts. Refresh rebuilds scores.csv and results.md for both prompt versions. A missing cached prediction stops the offline run.

## Collect missing predictions (paid)

Start local MLflow with `bash run_mlflow.sh` in a separate terminal with the environment active. Use AWS credentials with Bedrock invocation access in London. Only send reviews you have permission to process.

```bash
python -m evaluation.benchmark --live --original --limit 666
python -m evaluation.diagnose --live
python -m evaluation.benchmark --live --limit 666
python -m evaluation.report --refresh
```

The optional diagnostic replays original Lite failures and prints counts. Replays can differ from the original replies. The benchmark reuses predictions keyed by model, prompt, settings and review. Micro keeps the same prompt. Lite v2 asks for the closer binary label on mixed or unclear reviews.

MLflow logs raw model scores before fallback. The report evaluates the complete policy after fallback. It substitutes LR for invalid labels and uses stored token prices and request times. Live results can vary. No test reviews are used for threshold selection.
