import json
from pathlib import Path
from fastapi.responses import HTMLResponse
from functools import lru_cache
from time import perf_counter, time
from typing import Literal

from botocore.exceptions import BotoCoreError, ClientError, ConnectTimeoutError, ReadTimeoutError
from fastapi import FastAPI
from mangum import Mangum
from pydantic import BaseModel, ConfigDict, Field

from classic_ml.predict import predict as predict_lr
from shared.llm import LITE, bedrock, classify
from shared.router import use_llm

app = FastAPI()
THRESHOLD = 0.85


@lru_cache
def client():
    return bedrock(read_timeout=2)


class PredictRequest(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)
    text: str = Field(min_length=1, max_length=5000)


class PredictResponse(BaseModel):
    label: Literal["positive", "negative"]
    model_used: Literal["lr", "nova-lite"]
    lr_confidence: float = Field(ge=0, le=1)
    fallback: bool
    routing_reason: Literal["high_confidence", "low_confidence", "invalid_output",
                            "timeout", "bedrock_error"]
    cost_usd: float | None = Field(default=None, ge=0)
    latency_ms: float = Field(ge=0)


@app.get("/", response_class=HTMLResponse, include_in_schema=False)
def home():
    return Path(__file__).with_name("index.html").read_text(encoding="utf-8")


@app.get("/health")
def health():
    return {"status": "ok"}


@app.post("/predict")
def predict(request: PredictRequest) -> PredictResponse:
    start = perf_counter()
    lr = predict_lr(request.text)
    label, model, reason = lr["label"], "lr", "high_confidence"
    routed = use_llm(lr["score"], THRESHOLD)
    details = {}
    if routed:
        try:
            result = classify(client(), LITE, request.text)
            details = {"llm_ms": result["latency_ms"], "cost_usd": result["cost_usd"]}
            if result["label"] is None:
                reason = "invalid_output"
            else:
                label, model, reason = result["label"], "nova-lite", "low_confidence"
        except (ConnectTimeoutError, ReadTimeoutError):
            reason = "timeout"
        except (BotoCoreError, ClientError) as error:
            reason = "bedrock_error"
            details["error"] = (error.response["Error"]["Code"] if isinstance(error, ClientError)
                                else type(error).__name__)

    response = PredictResponse(label=label, model_used=model, lr_confidence=lr["score"],
                               cost_usd=details.get("cost_usd") if routed else 0,
                               fallback=routed and model == "lr", routing_reason=reason,
                               latency_ms=round((perf_counter() - start) * 1000, 2))
    log_prediction(response, routed, details)
    return response


def log_prediction(response, routed, details):
    # CloudWatch averages these samples. Only routed requests count towards fallback.
    metrics = {"RoutedPercent": 100 if routed else 0}
    if routed:
        metrics["FallbackPercent"] = 100 if response.fallback else 0
    if not routed or "cost_usd" in details:
        metrics["UsdPerThousand"] = 1000 * details.get("cost_usd", 0)

    metadata = {
        "Timestamp": int(time() * 1000),
        "CloudWatchMetrics": [{
            "Namespace": "Sentiment/Hybrid",
            "Dimensions": [[]],
            "Metrics": [{"Name": name} for name in metrics],
        }],
    }
    print(json.dumps({"_aws": metadata, "event": "prediction", **metrics,
                      **response.model_dump(), **details}))


handler = Mangum(app)
