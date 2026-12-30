# Hybrid sentiment analysis on AWS

When is a second opinion worth an LLM call? This project classifies product reviews with logistic regression (LR) and sends uncertain reviews to Amazon Nova Lite through Bedrock.

[Final comparison](evaluation/final.md) · [Validation benchmark](evaluation/results.md) · [Engineering decisions](docs/design_decisions.md) · [Reproduce the results](evaluation/README.md)

On 916 filtered test reviews, hybrid macro F1 was **87.67%**, compared with **80.00%** for LR and **87.79%** for Lite on every review with LR fallback. Routing avoided **44.8%** of calls. This internal result fell 0.33 percentage points short of the 88% target.

## How it works

~~~mermaid
flowchart LR
  UI[Browser] --> GW[API Gateway]
  GW --> API[FastAPI on Lambda]
  API --> LR[CountVectorizer + LR]
  LR -->|Above 85%| R[Return LR]
  LR -->|85% or below| L[Bedrock Nova Lite]
  L -->|Valid label| N[Return Lite]
  L -->|Invalid or unavailable| R
  API -. Metrics .-> CW[CloudWatch]
  CW --> SNS[Email alerts via SNS]
~~~

LR runs first, so a fallback needs no second local prediction. Bedrock gets one retry for eligible failures. Connection and read timeouts are one and two seconds per attempt. Only complete positive or negative replies pass validation. The API reports the LR score separately because Nova Lite can disagree.

## Model selection

We compared Nova Micro and Nova Lite across 51 thresholds each. On 666 validation reviews, LR achieved 83.0% macro F1. The selected hybrid policy reached 89.9% while calling Lite on 367 reviews. Calling Lite on all reviews with the revised prompt reached 90.77%. Both Lite policies use LR for invalid replies.

We selected 0.85 to reduce network calls. The 6% invalid reply target was met by a narrow margin (22/367). The [evaluation notes](evaluation/README.md#final-evaluation) explain the split history and limits on generalisation.

## Run locally

Use Python 3.12 from the project root. The repository includes the fitted pipeline. No training data is needed for the API or unit tests.

~~~bash
python3.12 -m venv venv
source venv/bin/activate
python -m pip install -r requirements-test.txt uvicorn
python -m pytest classic_ml/tests
python -m uvicorn classic_ml.app:app --reload
~~~

Open [the review form](http://127.0.0.1:8000/). Tests mock Bedrock. Live routing requires AWS credentials with permission to invoke Nova Lite in London and may incur charges. Avoid personal information.

~~~bash
curl http://127.0.0.1:8000/predict -H 'Content-Type: application/json' \
  -d '{"text":"I love this product"}'
~~~

Example response with illustrative timing and cost:

~~~json
{
  "label": "positive",
  "model_used": "nova-lite",
  "lr_confidence": 0.687,
  "routing_reason": "low_confidence",
  "fallback": false,
  "cost_usd": 0.000006,
  "latency_ms": 235
}
~~~

POST /predict accepts 1–5,000 characters after trimming. GET /health is available locally. API Gateway exposes GET / and POST /predict.

## Training and evaluation

Install evaluation/requirements.txt. Training needs data/inputs/train.csv and valid.csv with text and sentiment columns. Create mlflow_data with mkdir -p mlflow_data and run bash run_mlflow.sh. In a second activated terminal run python classic_ml/train.py. This logs metrics and a model to local MLflow and replaces model/classic_pipeline.joblib. Docker packages that file directly.

## Delivery and monitoring

The workflow runs tests, Terraform validation and an offline Docker check on pull requests to main and relevant pushes. Manual dispatch on main publishes the tested image to ECR and applies Terraform using its digest.

Deployment requires the remote backend in infra/bootstrap, an existing sentiment-classic ECR repository in London and AWS_ACCESS_KEY_ID and AWS_SECRET_ACCESS_KEY in GitHub Actions secrets. Review Terraform changes and configure the SNS recipient before dispatch. The public endpoint can generate paid requests. Budget alerts do not cap spending.

After CI passes and the PR is merged, select **Actions → Hybrid sentiment CI and manual deployment → Run workflow → main**. Verify the form, both model routes and the fallback flag. Confirm the SNS email subscription.

The sentiment-hybrid CloudWatch dashboard tracks API traffic, latency, errors, routing, fallback and estimated token costs. The fallback alarm can reveal Bedrock failures even when the API returns HTTP 200. Measuring production accuracy requires labelled feedback.

## License

MIT
