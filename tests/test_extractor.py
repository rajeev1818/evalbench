from types import SimpleNamespace
from unittest.mock import MagicMock

import pytest
from openai import APITimeoutError, RateLimitError

from src.extractor import ExtractionMode, extract_email


VALID_DATA = {
    "customer_name": "Rahul",
    "order_id": "ORD-48291",
    "category": "damaged_product",
    "intent": "replacement",
    "priority": "high",
    "sentiment": "negative",
    "requested_action": "replace the damaged product",
    "deadline": "before Friday",
}


def response(text, *, status="completed", **extra):
    return SimpleNamespace(
        output_text=text,
        status=status,
        usage=SimpleNamespace(input_tokens=10, output_tokens=8),
        **extra,
    )


def client_returning(fake_response):
    client = MagicMock()
    client.responses.create.return_value = fake_response
    return client


def test_valid_extraction():
    client = client_returning(response('{"customer_name":"Rahul","order_id":"ORD-48291","category":"damaged_product","intent":"replacement","priority":"high","sentiment":"negative","requested_action":"replace it","deadline":"Friday"}'))

    result = extract_email("Please replace my damaged order.", ExtractionMode.JSON, client=client, model="test-model")

    assert result.metadata.status == "success"
    assert result.extraction.order_id == "ORD-48291"


def test_invalid_json():
    result = extract_email("email", "json", client=client_returning(response("not json")), model="test-model")
    assert result.metadata.status == "invalid_json"


def test_invalid_enum():
    data = VALID_DATA | {"priority": "extremely urgent"}
    result = extract_email("email", "json", client=client_returning(response(__import__("json").dumps(data))), model="test-model")
    assert result.metadata.status == "validation_error"


def test_api_timeout():
    client = MagicMock()
    client.responses.create.side_effect = APITimeoutError(request=MagicMock())
    result = extract_email("email", "json", client=client, model="test-model")
    assert result.metadata.status == "transport_error"


def test_api_rate_limit():
    client = MagicMock()
    client.responses.create.side_effect = RateLimitError(message="limited", response=MagicMock(), body=None)
    result = extract_email("email", "json", client=client, model="test-model")
    assert result.metadata.status == "provider_error"


def test_model_refusal():
    result = extract_email("email", "json", client=client_returning(response("")), model="test-model")
    assert result.metadata.status == "refusal"


def test_incomplete_response():
    result = extract_email("email", "json", client=client_returning(response("", status="incomplete", incomplete_details={"reason": "max_output_tokens"})), model="test-model")
    assert result.metadata.status == "incomplete"
    assert "max_output_tokens" in result.metadata.error


def test_empty_email():
    client = MagicMock()
    result = extract_email("   ", "json", client=client, model="test-model")
    assert result.metadata.status == "invalid_input"
    client.responses.create.assert_not_called()


def test_unexpected_exception():
    client = MagicMock()
    client.responses.create.side_effect = RuntimeError("bug")
    with pytest.raises(RuntimeError, match="bug"):
        extract_email("email", "json", client=client, model="test-model")


def test_raw_output_preserved():
    raw = '{"priority":"high", "category":"damaged_product"}'
    result = extract_email("email", "json", client=client_returning(response(raw)), model="test-model")
    assert result.raw_output == raw
