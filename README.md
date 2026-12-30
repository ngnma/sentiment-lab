<div align="center">

# Sentiment Lab

**Hybrid sentiment analysis on AWS — 87.67% macro F1 with 44.8% fewer LLM calls.**

Give it a product review to determine its sentiment. Logistic regression reads it first.<br>
If it's 85% confident or less, LLM gets a second look.

[![Open the live demo](https://img.shields.io/badge/Open_the_live_demo-174c41?style=for-the-badge)](https://s689h8n31g.execute-api.eu-west-2.amazonaws.com/)

[![CI](https://github.com/ngnma/sentiment_mlops/actions/workflows/deploy-classic.yml/badge.svg?branch=main)](https://github.com/ngnma/sentiment_mlops/actions/workflows/deploy-classic.yml)
![Python](https://img.shields.io/badge/Python-3.12-3776AB?logo=python&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)
![AWS Lambda](https://img.shields.io/badge/AWS-Lambda-ec7211)

</div>
How often does a product review need an LLM? This service classifies every review with logistic regression (LR) and asks Amazon Nova Lite for a second opinion when LR confidence is low.

On **916 product reviews**, the hybrid policy used **44.8% fewer LLM calls** than sending every review to Nova Lite. Macro F1 was **87.67%**, just **0.12 percentage points** below full LLM coverage and **7.67 points** above LR alone.

| High confidence · LR answers directly | Low confidence · Nova Lite answers |
|:---:|:---:|
| [![Headphones review classified as positive by LR at 86.4% confidence](assets/lr.png)](assets/lr.png) | [![Mixed kettle review classified as negative by Nova Lite after LR scored 79.0%](assets/lite.png)](assets/lite.png) |

The screenshots show individual live requests. The demo may send review text to Amazon Bedrock.

## Evaluation

| Policy | Macro F1 | Negative recall | LLM calls | Estimated LLM cost per 1,000 reviews |
|---|---:|---:|---:|---:|
| Logistic regression | 80% | 75% | 0 | $0 |
| Nova Lite on every review | 87% | 90% | 916 | $0.00883 |
| **Hybrid** | **87%** | **88%** | **506** | **$0.00457** |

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

## Deployment and monitoring

The [GitHub Actions workflow](.github/workflows/deploy-classic.yml) tests pull requests to `main` and relevant pushes. It runs pytest, validates Terraform, builds a container and checks the model and UI inside it with networking disabled.

The workflow publishes the tested image to Amazon ECR and passes its immutable digest to Terraform. The Lambda image digest matched ECR, and live requests exercised both model routes.

### Technical stack

| Layer | Technologies |
|---|---|
| Language and runtime | ![Python 3.12](https://img.shields.io/badge/Python_3.12-3776AB?logo=python&logoColor=white) |
| Model training and evaluation | ![scikit-learn](https://img.shields.io/badge/scikit--learn-F7931E?logo=scikitlearn&logoColor=white) ![pandas](https://img.shields.io/badge/pandas-150458?logo=pandas&logoColor=white) ![Joblib](https://img.shields.io/badge/Joblib-475569) |
| Experiment tracking | ![MLflow](https://img.shields.io/badge/MLflow-0194E2?logo=mlflow&logoColor=white) ![SQLite](https://img.shields.io/badge/SQLite-003B57?logo=sqlite&logoColor=white) |
| LLM inference | ![Amazon Bedrock](https://img.shields.io/badge/Amazon_Bedrock-EC7211) ![Nova Lite](https://img.shields.io/badge/Nova_Lite-EC7211) ![Boto3](https://img.shields.io/badge/Boto3-475569) |
| API and validation | ![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white) ![Pydantic](https://img.shields.io/badge/Pydantic-E92063?logo=pydantic&logoColor=white) ![Mangum](https://img.shields.io/badge/Mangum-475569) ![Uvicorn](https://img.shields.io/badge/Uvicorn-475569) |
| Web interface | ![HTML5](https://img.shields.io/badge/HTML5-E34F26?logo=html5&logoColor=white) ![CSS](https://img.shields.io/badge/CSS-663399?logo=css&logoColor=white) ![JavaScript](https://img.shields.io/badge/JavaScript-323330?logo=javascript&logoColor=white) |
| Testing and CI/CD | ![pytest](https://img.shields.io/badge/pytest-0A9EDC?logo=pytest&logoColor=white) ![HTTPX](https://img.shields.io/badge/HTTPX-475569) ![GitHub Actions](https://img.shields.io/badge/GitHub_Actions-2088FF?logo=githubactions&logoColor=white) |
| Container packaging and storage | ![Docker](https://img.shields.io/badge/Docker-2496ED?logo=docker&logoColor=white) ![Amazon ECR](https://img.shields.io/badge/Amazon_ECR-EC7211) |
| Serverless hosting | ![AWS Lambda](https://img.shields.io/badge/AWS_Lambda-EC7211) ![API Gateway](https://img.shields.io/badge/API_Gateway-EC7211) ![IAM](https://img.shields.io/badge/IAM-EC7211) |
| Infrastructure and state | ![Terraform](https://img.shields.io/badge/Terraform-844FBA?logo=terraform&logoColor=white) ![Amazon S3](https://img.shields.io/badge/Amazon_S3-EC7211) ![DynamoDB](https://img.shields.io/badge/DynamoDB-EC7211) |
| Monitoring and alerts | ![CloudWatch](https://img.shields.io/badge/CloudWatch-EC7211) ![Amazon SNS](https://img.shields.io/badge/Amazon_SNS-EC7211) |

### Monitoring

The [Amazon CloudWatch dashboard](infra/classic_ml/monitoring.tf) tracks request volume, median and P95 latency, client and server error rates, and estimated Bedrock cost per 1,000 predictions. It also shows how often reviews go to Nova Lite and how often those requests fall back to logistic regression.

CloudWatch alarms trigger **Amazon SNS email alerts** when server errors, Lambda failures or the fallback rate exceed their thresholds.
