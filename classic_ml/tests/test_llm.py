from unittest.mock import Mock

from shared.llm import classify


def test_classification():
    client = Mock()
    block = {"text": " Negative\n"}
    response = {"stopReason": "end_turn", "usage": {"inputTokens": 150, "outputTokens": 5},
                "output": {"message": {"content": [block]}}}
    client.converse.return_value = response
    model = "amazon.nova-micro-v1:0"
    result = classify(client, model, "It broke")
    assert result["label"] == "negative"
    assert abs(result["cost_usd"] - 0.00000833) < 1e-12
    block["text"] = "positive or negative"
    assert classify(client, model, "It broke")["label"] is None
    block["text"] = "positive"
    response["stopReason"] = "max_tokens"
    assert classify(client, model, "It broke")["label"] is None


def test_lite_rejects_neutral_and_explanations():
    from shared.llm import BINARY, LITE

    client = Mock()
    for text in ("Neutral", "positive\n\nExplanation", ""):
        client.converse.return_value = {
            "stopReason": "end_turn", "usage": {"inputTokens": 50, "outputTokens": 2},
            "output": {"message": {"content": [{"text": text}]}}
        }
        assert classify(client, LITE, "Mixed review")["label"] is None
        assert client.converse.call_args.kwargs["system"] == [{"text": BINARY}]
