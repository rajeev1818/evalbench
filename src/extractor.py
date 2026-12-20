
from __future__ import annotations

import json
import os
import time
from enum import StrEnum
from typing import Any

from dotenv import load_dotenv
from openai import APIConnectionError, APIStatusError, APITimeoutError, AuthenticationError, OpenAI, RateLimitError
from pydantic import ValidationError

try:
    from .prompts import system_prompt
    from .schemas import EmailExtraction, RequestMetadata, ExtractionResult
except ImportError:
    from prompts import system_prompt
    from schemas import EmailExtraction, RequestMetadata, ExtractionResult


class ExtractionMode(StrEnum):
    UNSTRUCTURED = "unstructured"
    JSON = "json"
    STRUCTURED = "structured"

class OutputClassificationError(ValueError):
    def __init__(self, status: str, message: str):
        super().__init__(message)
        self.status = status



def _error_text(error: Any) -> str | None:
    if error is None:
        return None
    if isinstance(error, str):
        return error
    if isinstance(error, dict):
        return json.dumps(error, default=str, sort_keys=True)
    return str(error)


def _get(value: Any, name: str, default: Any = None) -> Any:
    return getattr(value, name, default) if value is not None else default


def _metadata(*, model: str, mode: ExtractionMode, started: float, response: Any = None,
              status: str, error: Any = None) -> RequestMetadata:
    usage = _get(response, "usage")
    return RequestMetadata(model=model, prompt_version="v1", mode=mode.value,
        latency_ms=round((time.perf_counter() - started) * 1000),
        input_tokens=_get(usage, "input_tokens"), output_tokens=_get(usage, "output_tokens"),
        status=status, error=_error_text(error if error is not None else (_get(response, "error") or _get(response, "incomplete_details"))))


def _provider_status(response: Any) -> tuple[str, str | None]:
    provider_status = _get(response, "status")
    details = _get(response, "incomplete_details")
    if provider_status == "completed":
        return "completed", None
    if provider_status in ("incomplete", "queued", "in_progress"):
        return "incomplete", _error_text(details) or f"provider status: {provider_status}"
    if provider_status == "cancelled":
        return "cancelled", "provider cancelled the request"
    if provider_status == "failed":
        return "provider_error", _error_text(_get(response, "error")) or "provider reported failure"
    return "provider_error", "missing or unknown provider status"


def _parse_output(response: Any, mode: ExtractionMode) -> tuple[EmailExtraction, str | None]:
    raw = _get(response, "output_text")
    if not raw:
        raise ValueError("provider returned no output text")
    data = json.loads(raw)  # decoding and schema validation are intentionally separate
    return EmailExtraction.model_validate(data), raw


def extract_email(email: str, mode: ExtractionMode, *, client: Any = None,
                  model: str | None = None) -> ExtractionResult:
    """Extract one email without raising expected transport, parsing, or validation failures."""
    mode = ExtractionMode(mode)
    load_dotenv()
    model_name = model or os.environ.get("GROQ_MODEL", "openai/gpt-oss-120b")
    started = time.perf_counter()
    if not email or not email.strip():
        return ExtractionResult(extraction=None, raw_output=None, metadata=_metadata(
            model=model_name, mode=mode, started=started, status="invalid_input",
            error="email must not be empty"))
    api_client = client or OpenAI(api_key=os.environ["GROQ_API_KEY"], base_url="https://api.groq.com/openai/v1", timeout=30.0,max_retries=0)
    messages = [{"role": "system", "content": system_prompt}, {"role": "user", "content": email}]
    response = None
    try:
        if mode is ExtractionMode.STRUCTURED:
            format_spec = {
                "type": "json_schema",
                "name": "EmailExtraction",
                "strict": True,
                "schema": EmailExtraction.model_json_schema(),
            }
            response = api_client.responses.create(model=model_name, input=messages,
                                                   text={"format": format_spec})
        else:
            kwargs = {"text": {"format": {"type": "json_object"}}} if mode is ExtractionMode.JSON else {}
            response = api_client.responses.create(model=model_name, input=messages, **kwargs)
        raw = _get(response, "output_text")
        provider_status, status_detail = _provider_status(response)
        if provider_status != "completed":
            return ExtractionResult(extraction=None, raw_output=raw,
                metadata=_metadata(model=model_name, mode=mode, started=started, response=response,
                                   status=provider_status, error=status_detail))
        try:
            extraction, parsed_raw = _parse_output(response, mode)
        except json.JSONDecodeError as exc:
            return ExtractionResult(extraction=None, raw_output=raw, metadata=_metadata(model=model_name, mode=mode, started=started, response=response, status="invalid_json", error=exc))
        except ValidationError as exc:
            return ExtractionResult(extraction=None, raw_output=raw, metadata=_metadata(model=model_name, mode=mode, started=started, response=response, status="validation_error", error=exc))
        except ValueError as exc:
            status = exc.status if isinstance(exc, OutputClassificationError) else "refusal"
            return ExtractionResult(extraction=None, raw_output=raw, metadata=_metadata(model=model_name, mode=mode, started=started, response=response, status=status, error=exc))
        return ExtractionResult(extraction=extraction, raw_output=parsed_raw, metadata=_metadata(model=model_name, mode=mode, started=started, response=response, status="success"))
    except (APIConnectionError, APITimeoutError) as exc:
        status = "transport_error"
        captured_error = exc
    except (AuthenticationError, RateLimitError, APIStatusError) as exc:
        status = "provider_error"
        captured_error = exc
    return ExtractionResult(extraction=None, raw_output=_get(response, "output_text"),
        metadata=_metadata(model=model_name, mode=mode, started=started, response=response,
                           status=status, error=captured_error))
