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

## Final evaluation

Freeze the model, prompt and threshold before scoring. Run from the repository root with the evaluation requirements installed.

```bash
python -m evaluation.final          # offline replay from data/test_cache
python -m evaluation.final --live   # paid, sends missing reviews to Bedrock in London
```

Both commands write [final.md](final.md) only after every reply is available. The live run calls Lite once per distinct review to compare full coverage and selective routing on identical replies. The hybrid call count is simulated. Retries and network outages are outside the quality comparison. Live responses can vary.

Of 983 test rows, we removed 3 blank reviews and 63 matches to training or validation after lowercasing and collapsing whitespace. We kept the first of each remaining duplicate, removing one repeated row with the same label. The models receive the original text with outer whitespace removed. This differs from the earlier validation filter, which excluded exact training matches only.

Refitting the LR pipeline on the current 3,931 training rows reproduced its vocabulary and coefficients. The earlier notebook reports 4,914 training rows, so earlier experiments may have included test reviews. The original label source is unverified. This is an internal comparison on the current split. Independent validation would require fresh labelled reviews. Do not run the notebook's test writers on the source files because they overwrite CSVs.
