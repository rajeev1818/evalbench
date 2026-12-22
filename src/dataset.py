"""Strict JSONL loading and validation for evaluation cases."""

from __future__ import annotations

import json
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
