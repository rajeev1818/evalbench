from typing import Literal
from pydantic import BaseModel, ConfigDict

class EmailExtraction(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    customer_name: str | None
    order_id: str | None
    category: Literal[
        "billing",
        "delivery",
        "damaged_product",
        "technical",
        "general"
        ]
    intent: Literal[
        "refund",
        "replacement",
        "inquiry",
        "complaint",
        "other"
    ]
    priority: Literal["low", "medium", "high"]
    sentiment: Literal[
        "positive", "neutral", "negative"
    ]
    requested_action: str | None
    deadline: str | None

class RequestMetadata(BaseModel):
    model_config = ConfigDict(extra="forbid")
    model: str
    prompt_version: str
    mode: Literal[
    "unstructured",
    "json",
    "structured"
    ]
    latency_ms: int
    input_tokens: int | None
    output_tokens: int | None
    status: Literal[
    "success",
    "transport_error",
    "provider_error",
    "cancelled",
    "invalid_input",
    "api_error",
    "empty_output",
    "missing_output",
    "invalid_json",
    "validation_error",
    "refusal",
    "incomplete"
    ]
    error: str | None



class ExtractionResult(BaseModel):
    model_config = ConfigDict(extra="forbid")
    extraction: EmailExtraction | None
    metadata: RequestMetadata
    raw_output: str | None
