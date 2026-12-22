import json

import pytest

from src.dataset import DatasetError, load_dataset


def record(identifier="email_001", text="Please refund order ORD-123."):
    return {
        "id": identifier,
        "input": text,
        "expected": {
            "customer_name": None, "order_id": "ORD-123", "category": "billing",
            "intent": "refund", "priority": "medium", "sentiment": "neutral",
            "requested_action": "Refund order", "deadline": None,
        },
        "difficulty": "easy", "tags": ["refund"], "description": "test case",
        "primary_scenario": "straightforward",
    }


def write_jsonl(tmp_path, *records):
    path = tmp_path / "cases.jsonl"
    path.write_text("".join(json.dumps(item) + "\n" for item in records))
    return path


def test_loads_jsonl_records(tmp_path):
    cases = load_dataset(write_jsonl(tmp_path, record()))
    assert len(cases) == 1
    assert cases[0].id == "email_001"


def test_reports_invalid_json_with_filename_and_line(tmp_path):
    path = tmp_path / "cases.jsonl"
    path.write_text(json.dumps(record()) + "\nnot json\n")
    with pytest.raises(DatasetError, match=r"cases\.jsonl:2: invalid JSON"):
        load_dataset(path)


def test_reports_schema_error_with_line(tmp_path):
    bad = record()
    bad["expected"]["priority"] = "urgent"
    path = write_jsonl(tmp_path, bad)
    with pytest.raises(DatasetError, match=r"cases\.jsonl:1: invalid record"):
        load_dataset(path)


def test_rejects_duplicate_ids(tmp_path):
    path = write_jsonl(tmp_path, record(), record())
    with pytest.raises(DatasetError, match=r"cases\.jsonl:2: duplicate id"):
        load_dataset(path)


def test_rejects_empty_input(tmp_path):
    path = write_jsonl(tmp_path, record(text="  \t"))
    with pytest.raises(DatasetError, match=r"cases\.jsonl:1: input must not be empty"):
        load_dataset(path)


def test_rejects_empty_dataset(tmp_path):
    path = tmp_path / "empty.jsonl"
    path.write_text("")
    with pytest.raises(DatasetError, match=r"empty\.jsonl: dataset is empty"):
        load_dataset(path)
