"""Strict JSONL loading and validation for evaluation cases."""

from __future__ import annotations

import json
from collections import Counter
from pathlib import Path
from typing import Literal

from pydantic import BaseModel, ConfigDict, ValidationError

from .schemas import EmailExtraction


class EvaluationCase(BaseModel):
    model_config = ConfigDict(extra="forbid")

    id: str
    input: str
    expected: EmailExtraction
    difficulty: Literal["easy", "medium", "hard"]
    tags: list[str]
    description: str
    primary_scenario: str


class DatasetError(ValueError):
    """Raised when a dataset is not a valid non-empty JSONL dataset."""


def load_dataset(path: Path) -> list[EvaluationCase]:
    """Load and validate every JSONL record, reporting the exact bad line."""
    cases: list[EvaluationCase] = []
    seen_ids: set[str] = set()

    with path.open("r", encoding="utf-8") as file:
        for line_number, line in enumerate(file, start=1):
            if not line.strip():
                raise DatasetError(f"{path}:{line_number}: empty line is not a valid record")
            try:
                record = json.loads(line)
                case = EvaluationCase.model_validate(record)
            except json.JSONDecodeError as exc:
                raise DatasetError(f"{path}:{line_number}: invalid JSON: {exc.msg}") from exc
            except ValidationError as exc:
                raise DatasetError(f"{path}:{line_number}: invalid record: {exc}") from exc

            if not case.input.strip():
                raise DatasetError(f"{path}:{line_number}: input must not be empty")
            if not case.id.strip():
                raise DatasetError(f"{path}:{line_number}: id must not be empty")
            if case.id in seen_ids:
                raise DatasetError(f"{path}:{line_number}: duplicate id: {case.id!r}")
            seen_ids.add(case.id)
            cases.append(case)

    if not cases:
        raise DatasetError(f"{path}: dataset is empty")
    return cases


def analyze_dataset(cases: list[EvaluationCase]) -> dict:
    """Return descriptive statistics for a validated evaluation dataset."""
    total = len(cases)
    intents = Counter(case.expected.intent for case in cases)
    categories = Counter(case.expected.category for case in cases)
    difficulties = Counter(case.difficulty for case in cases)
    tags = Counter(tag for case in cases for tag in case.tags)
    nullable_fields = ("customer_name", "order_id", "requested_action", "deadline")
    null_counts = {
        field: sum(getattr(case.expected, field) is None for case in cases)
        for field in nullable_fields
    }
    majority_intent_count = max(intents.values(), default=0)

    return {
        "total_cases": total,
        "intent_distribution": dict(intents),
        "category_distribution": dict(categories),
        "difficulty_distribution": dict(difficulties),
        "tag_distribution": dict(tags),
        "null_counts": null_counts,
        "average_input_length": (
            sum(len(case.input) for case in cases) / total if total else 0.0
        ),
        "majority_class_baseline": (
            majority_intent_count / total if total else 0.0
        ),
    }


def validate_split_overlap(first: list[EvaluationCase], second: list[EvaluationCase]) -> None:
    """Reject ID or input-content overlap between two evaluation splits."""
    first_ids = {case.id for case in first}
    second_ids = {case.id for case in second}
    shared_ids = first_ids & second_ids
    if shared_ids:
        raise DatasetError(f"split overlap: shared ids: {sorted(shared_ids)!r}")

    first_inputs = {case.input.strip() for case in first}
    second_inputs = {case.input.strip() for case in second}
    shared_inputs = first_inputs & second_inputs
    if shared_inputs:
        raise DatasetError("split overlap: identical input content found across splits")
