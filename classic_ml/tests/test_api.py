from unittest.mock import Mock

import pytest
from botocore.exceptions import ClientError, ReadTimeoutError
from fastapi.testclient import TestClient

from classic_ml import app

api = TestClient(app.app)


@pytest.fixture
def runtime(monkeypatch):
    runtime = Mock()
    monkeypatch.setattr(app, "client", lambda: runtime)
    monkeypatch.setattr(app, "predict_lr", lambda text: {"label": "negative", "score": .85})
    return runtime


def review():
    response = api.post("/predict", json={"text": "Private review"})
    assert response.status_code == 200
    return response.json()


@pytest.mark.parametrize("text", ["   ", 12, "a" * 5001])
def test_input(text):
    assert api.post("/predict", json={"text": text}).status_code == 422


def test_local_only(runtime, monkeypatch):
    monkeypatch.setattr(app, "predict_lr", lambda text: {"label": "positive", "score": .9})
    result = review()
    assert result["model_used"] == "lr" and not result["fallback"]
    runtime.converse.assert_not_called()


@pytest.mark.parametrize("reply, expected", [("positive", "nova-lite"), ("neutral", "lr")])
def test_routed(runtime, reply, expected, capsys):
    runtime.converse.return_value = {
        "stopReason": "end_turn", "usage": {"inputTokens": 25, "outputTokens": 2},
        "output": {"message": {"content": [{"text": reply}]}}
    }
    result = review()
    assert result["model_used"] == expected
    assert result["fallback"] == (expected == "lr")
    assert result["label"] == ("negative" if expected == "lr" else "positive")
    assert "Private review" not in capsys.readouterr().out


@pytest.mark.parametrize("error, reason", [
    (ReadTimeoutError(endpoint_url="test"), "timeout"),
    (ClientError({"Error": {"Code": "AccessDeniedException"}}, "Converse"), "bedrock_error"),
])
def test_failure(runtime, error, reason):
    runtime.converse.side_effect = error
    result = review()
    assert result["fallback"] and result["label"] == "negative"
    assert result["routing_reason"] == reason


@pytest.mark.parametrize("routed, fallback, details, expected", [
    (False, False, {}, {"RoutedPercent": 0, "UsdPerThousand": 0}),
    (True, False, {"cost_usd": .00001}, {"RoutedPercent": 100, "FallbackPercent": 0, "UsdPerThousand": .01}),
    (True, True, {"cost_usd": .00001}, {"RoutedPercent": 100, "FallbackPercent": 100, "UsdPerThousand": .01}),
    (True, True, {}, {"RoutedPercent": 100, "FallbackPercent": 100}),
])
def test_cloudwatch_metrics(routed, fallback, details, expected, capsys):
    import json

    response = Mock()
    response.model_dump.return_value = {"fallback": fallback}
    response.fallback = fallback
    app.log_prediction(response, routed, details)
    event = json.loads(capsys.readouterr().out)
    metrics = event["_aws"]["CloudWatchMetrics"][0]["Metrics"]
    assert {event_metric["Name"]: event[event_metric["Name"]] for event_metric in metrics} == expected


def test_home():
    response = api.get("/")
    assert response.status_code == 200
    assert response.headers["content-type"].startswith("text/html")
    assert "fetch('/predict'" in response.text
