# Hybrid sentiment analysis on AWS

[**Try the live demo**](https://s689h8n31g.execute-api.eu-west-2.amazonaws.com/) · [Evaluation results](evaluation/final.md) · [Design decisions](docs/design_decisions.md) · [Deployment run](https://github.com/ngnma/sentiment_mlops/actions/runs/52810242905)

How often does a product review need an LLM? This service classifies every review with logistic regression (LR) and asks Amazon Nova Lite for a second opinion when LR confidence is low.

On **916 product reviews**, the hybrid policy used **44.8% fewer LLM calls** than sending every review to Nova Lite. Macro F1 was **87.67%**, just **0.12 percentage points** below full LLM coverage and **7.67 points** above LR alone.

| High confidence · LR answers directly | Low confidence · Nova Lite answers |
|:---:|:---:|
| [![Headphones review classified as positive by LR at 86.4% confidence](assets/lr.png)](assets/lr.png) | [![Mixed kettle review classified as negative by Nova Lite after LR scored 79.0%](assets/lite.png)](assets/lite.png) |

The screenshots show individual live requests. The demo may send review text to Amazon Bedrock in London. Please use sample reviews and leave out personal information.

## Evaluation

| Policy | Macro F1 | Negative recall | LLM calls | Estimated LLM cost per 1,000 reviews |
|---|---:|---:|---:|---:|
| Logistic regression | 80.00% | 75.51% | 0 | $0 |
| Nova Lite on every review | 87.79% | 90.31% | 916 | $0.00883 |
| **Hybrid** | **87.67%** | **88.78%** | **506** | **$0.00457** |

Only 196 reviews were negative. Macro F1 gives both classes equal weight, while negative recall shows how many complaints the system caught.

The [evaluation script](evaluation/final.py) replays the same recorded Bedrock responses for both LLM policies. Both use LR when a reply is invalid. The hybrid policy fell back on 14 of 506 routed reviews. Costs reflect reported tokens at the benchmark's London rates and exclude AWS infrastructure.

**How the threshold was chosen.** On a separate validation split, we compared Nova Micro and Nova Lite at 51 thresholds each. With the revised Lite prompt, raising the threshold from 0.85 to 0.96 required 176 more calls for a 0.87-point gain in macro F1. We chose 0.85 and froze it before the final comparison. [Explore the threshold sweep](evaluation/results.md).

**Limits.** The hybrid result fell 0.33 points short of the 88% target. We removed blank reviews, duplicates and matches with the current training and validation sets. Earlier notebook experiments may have included some test reviews, and the original labels have not been independently verified. Treat these numbers as an internal comparison. [Read the evaluation method](evaluation/README.md#final-evaluation).

## Request flow

~~~mermaid
flowchart TD
    A[Web form or API client] --> B[API Gateway]
    B --> C[FastAPI on Lambda]
    C --> D[CountVectorizer + logistic regression]
    D --> E{LR confidence above 85%?}
    E -->|Yes| F[Use LR label]
    E -->|No| G[Amazon Bedrock · Nova Lite]
    G -->|Complete binary label| H[Use Nova Lite label]
    G -->|Timeout, error or invalid reply| F
    F --> I[Return prediction and routing details]
    H --> I
    I -. Metrics .-> J[CloudWatch]
    J -->|Alarm| K[SNS email]
~~~

- **Input.** FastAPI validates 1–5,000 characters after trimming whitespace. The fitted scikit-learn pipeline packages the vocabulary and classifier together.
- **Routing.** LR confidence is its highest predicted class probability. It determines whether to call Nova Lite and always describes LR, even when Lite supplies the final label.
- **Recovery.** Bedrock gets a one-second connection timeout, a two-second read timeout and at most one retry for eligible failures. These limits apply per attempt. If the call fails or the reply is incomplete or outside the two allowed labels, the original LR prediction is ready to return.

## Run locally

Python 3.12 and the included model are enough to get started. Training data is optional. From the repository root on macOS or Linux:

~~~bash
python3.12 -m venv venv
source venv/bin/activate
python -m pip install -r requirements-test.txt uvicorn
python -m pytest classic_ml/tests
python -m uvicorn classic_ml.app:app --reload
~~~

Open the [review form](http://127.0.0.1:8000/) or [interactive API docs](http://127.0.0.1:8000/docs). The tests mock Bedrock. Live Lite inference requires AWS credentials with `bedrock:InvokeModel` permission for `amazon.nova-lite-v1:0` in `eu-west-2` and incurs usage charges.

### Example request

~~~bash
curl -sS http://127.0.0.1:8000/predict \
  -H 'Content-Type: application/json' \
  -d '{"text":"The kettle looks beautiful, but it started leaking after two days."}'
~~~

Example from the deployed API:

~~~json
{
  "label": "negative",
  "model_used": "nova-lite",
  "lr_confidence": 0.7902876978522118,
  "fallback": false,
  "routing_reason": "low_confidence",
  "cost_usd": 0.000006552,
  "latency_ms": 224.45
}
~~~

`latency_ms` measures application processing time. `cost_usd` is zero for LR-only predictions and null when token usage is unavailable. Invalid input returns HTTP 422. API Gateway exposes `GET /` and `POST /predict`. The local app also exposes `GET /health`.

## Reproduce the analysis

| Goal | What you need |
|---|---|
| Rebuild validation tables | Install `evaluation/requirements.txt` and run `python -m evaluation.report` using the included [aggregate scores](evaluation/scores.csv). |
| Recalculate predictions and metrics | Follow the [evaluation guide](evaluation/README.md). Source CSVs and response caches are excluded from the repository. Fresh Bedrock calls incur charges. |
| Retrain LR | Supply `data/inputs/train.csv` and `valid.csv` with `text` and `sentiment` columns. Use the steps below. |

<details>
<summary>Training and MLflow tracking</summary>

With the virtual environment active, start the tracking server:

~~~bash
python -m pip install -r evaluation/requirements.txt
mkdir -p mlflow_data
bash run_mlflow.sh
~~~

In a second terminal, activate the same environment and run `python classic_ml/train.py`. The script logs parameters, metrics and the fitted model to [local MLflow](http://127.0.0.1:5000). It also replaces `model/classic_pipeline.joblib`, the artifact Docker packages for inference.

</details>

## Deployment and monitoring

The [GitHub Actions workflow](.github/workflows/deploy-classic.yml) tests pull requests to `main` and relevant pushes. It runs pytest, validates Terraform, builds a Linux AMD64 container and checks the model and UI inside it with networking disabled.

Deployment requires a manual run on `main`. The workflow publishes the tested image to Amazon ECR and passes its immutable digest to Terraform. [Run #12](https://github.com/ngnma/sentiment_mlops/actions/runs/52810242905) deployed the service. The Lambda image digest matched ECR, and live requests exercised both model routes.

<details>
<summary>Deploy to your own AWS account</summary>

1. Review [bootstrap](infra/bootstrap/main.tf) and [application infrastructure](infra/classic_ml/main.tf). Set a unique state bucket name in both files and replace the SNS email address before provisioning resources.
2. Provision the S3 state bucket and DynamoDB lock table from `infra/bootstrap`. Create the Terraform-managed `sentiment-classic` ECR repository before the first image push. The workflow assumes it exists.
3. Configure the repository secrets `AWS_ACCESS_KEY_ID` and `AWS_SECRET_ACCESS_KEY` for the deployment identity. The Lambda execution role separately grants access to Nova Lite.
4. Review the infrastructure changes, then select **Actions → Hybrid sentiment CI and manual deployment → Run workflow → main**. The workflow applies Terraform automatically. Confirm the SNS email subscription and check the API URL from Terraform outputs.

The endpoint is public. Requests can generate charges. Budget alerts do not cap spending.

</details>

### What happens when Bedrock fails?

The API can still return HTTP 200 using LR. The [CloudWatch dashboard](infra/classic_ml/monitoring.tf) therefore tracks fallback among routed predictions separately from API errors. It also shows throughput, P50/P95 latency, routing share and estimated token cost. Prediction logs omit review text.

![CloudWatch counts of completed and routed predictions during live demo testing](assets/cloudwatch.png)

*Five-minute counts from smoke tests in London. The chart verifies metric collection at low volume. It does not measure load capacity.*

SNS alerts cover three conditions in a five-minute window:

- More than 15% fallback across at least 10 routed predictions.
- More than 5% server errors across at least 20 API requests.
- Two or more Lambda execution errors.

**Known limitation.** A cold routed request took 11.6 seconds during deployment verification. A subsequent warm request took 223 ms. These are individual observations. Production quality monitoring would also require labelled feedback.

## License

MIT
