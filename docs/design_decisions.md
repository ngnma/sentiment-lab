# Sentiment analysis design decisions

## Keep Lambda and use Bedrock on demand

Traffic is occasional. Keeping logistic regression (LR) on Lambda and calling Bedrock avoids paying for an idle LLM server. Bedrock rate-limited our benchmark, so the API will reuse the LR prediction if Bedrock fails or takes too long.

## Give both classes equal weight

We removed 34 reviews that also appeared in training. Only 143 of the remaining 666 validation reviews were negative. LR achieved 88.1% accuracy but caught just 76.9% of negative reviews. We chose macro F1 because it gives both classes equal weight.

## Initial routing experiment

We [tested 51 confidence thresholds per model](../evaluation/routing.py). When LR confidence was at or below the threshold, we used the LLM. Invalid replies triggered LR fallback.

| Strategy | Macro F1 | LLM calls | Invalid replies |
|---|---:|---:|---:|
| LR only | 83.0% | 0 | — |
| Nova Micro at 0.84 | 88.8% | 355 | 2.5% |
| Nova Lite at 0.85 | 90.7% | 367 | 9.8% |
| Nova Lite for every review | 91.8% | 666 | 5.7% |

**Original prompt.** Lite at 0.85 avoided 45% of calls while losing 1.1 F1 points compared with calling Lite every time. But 36 of 367 replies failed validation, exceeding our 6% limit. Micro at 0.84 was the best selective option within that limit.


## Prompt reliability experiment

Replaying 38 failures produced 22 neutral answers, 13 truncated replies and 3 valid labels. We kept strict validation and asked Lite to choose the closer label for ambiguous reviews.

At 0.85, invalid replies fell from 36 to 22 out of 367 calls. Negative recall improved from 92.3% to 94.4%, but macro F1 fell from 90.71% to 89.90%. A valid answer can still be wrong.

With the revised prompt, 0.96 gave the highest qualifying validation F1 (90.77%) with 543 calls. Raising the threshold from 0.85 left the same 22 failures and increased the number of calls. The lower invalid percentage alone does not show greater reliability.

[Benchmark results](../evaluation/results.md) · [Reproduction steps](../evaluation/README.md)

## Hybrid API

The API uses Lite v2 at 0.85. Compared with 0.96, this saves 176 calls per 666 reviews at a cost of 0.87 macro F1 points. The invalid rate (22/367) only narrowly meets the 6% target.

FastAPI validates requests and responses with Pydantic. We accept only a complete positive or negative label from Bedrock. On invalid output, timeout or AWS failure, we return the existing LR prediction and record the reason without logging review text. The API reports LR confidence separately because it cannot measure confidence in the LLM answer.

## Monitor fallback separately from API errors

Bedrock can fail while the API still returns a successful LR prediction. We measure fallback only among routed predictions. CloudWatch extracts three metrics from prediction logs without an extra network call. Cost estimates include LR-only requests at zero and exclude calls with unknown token usage.

Initial five-minute SNS alerts cover more than 15% fallback (at least 10 routed predictions), more than 5% server errors (at least 20 API requests), or two Lambda failures. Minimum volumes reduce false alarms from isolated failures.

## Serve the demo from FastAPI

One HTML page shares the API deployment and calls the same prediction endpoint. This avoids a second hosting service. The page shows which model answered, whether fallback occurred and what the LLM call cost. Unknown charges are shown separately from zero-cost LR predictions.

## Deploy the tested image by digest

Reusing the latest tag can leave Lambda running an older image. CI tests the container offline. A manual release from main publishes that same image and passes its immutable ECR digest to Terraform. This separates code review from changes to paid AWS resources.

## Keep the threshold fixed after testing

At 0.85, the hybrid scored 87.67% macro F1 on 916 filtered reviews, 0.33 points below target. It avoided 410 calls and finished 0.12 points behind full Lite coverage. We kept the threshold unchanged to avoid tuning against the test results. Earlier notebook experiments may overlap this split, so fresh labels are needed for independent confirmation.

## Lambda startup

CloudWatch recorded a 10-second timeout on the first routed prediction at 512 MB. We raised memory to 1,024 MB and the timeout to 20 seconds. The next first routed prediction succeeded in 8.8 seconds of application time. This leaves more room for startup but does not guarantee fast cold requests.
