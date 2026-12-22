import json

import pytest

from src.dataset import DatasetError, load_dataset, validate_split_overlap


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


def test_valid_dataset(tmp_path):
    path = write_jsonl(tmp_path, record("email_001"), record("email_002"))
    assert [case.id for case in load_dataset(path)] == ["email_001", "email_002"]


def test_reports_invalid_json_with_filename_and_line(tmp_path):
    path = tmp_path / "cases.jsonl"
    path.write_text(json.dumps(record()) + "\nnot json\n")
    with pytest.raises(DatasetError, match=r"cases\.jsonl:2: invalid JSON"):
        load_dataset(path)


def test_malformed_json(tmp_path):
    path = tmp_path / "bad.jsonl"
    path.write_text("{not valid json}\n")
    with pytest.raises(DatasetError, match=r"bad\.jsonl:1: invalid JSON"):
        load_dataset(path)


def test_reports_schema_error_with_line(tmp_path):
    bad = record()
    bad["expected"]["priority"] = "urgent"
    path = write_jsonl(tmp_path, bad)
    with pytest.raises(DatasetError, match=r"cases\.jsonl:1: invalid record"):
        load_dataset(path)


def test_invalid_expected_output(tmp_path):
    bad = record()
    bad["expected"]["category"] = "not-a-category"
    with pytest.raises(DatasetError, match=r"cases\.jsonl:1: invalid record"):
        load_dataset(write_jsonl(tmp_path, bad))


def test_rejects_duplicate_ids(tmp_path):
    path = write_jsonl(tmp_path, record(), record())
    with pytest.raises(DatasetError, match=r"cases\.jsonl:2: duplicate id"):
        load_dataset(path)


def test_duplicate_ids(tmp_path):
    with pytest.raises(DatasetError, match=r"cases\.jsonl:2: duplicate id"):
        load_dataset(write_jsonl(tmp_path, record(), record()))


def test_rejects_empty_input(tmp_path):
    path = write_jsonl(tmp_path, record(text="  \t"))
    with pytest.raises(DatasetError, match=r"cases\.jsonl:1: input must not be empty"):
        load_dataset(path)


def test_rejects_empty_dataset(tmp_path):
    path = tmp_path / "empty.jsonl"
    path.write_text("")
    with pytest.raises(DatasetError, match=r"empty\.jsonl: dataset is empty"):
        load_dataset(path)


def test_empty_input(tmp_path):
    with pytest.raises(DatasetError, match=r"cases\.jsonl:1: input must not be empty"):
        load_dataset(write_jsonl(tmp_path, record(text="\n  ")))


def test_split_overlap(tmp_path):
    train = load_dataset(write_jsonl(tmp_path, record("train_001", "Same email")))
    test = load_dataset(write_jsonl(tmp_path, record("test_001", "Same email")))
    with pytest.raises(DatasetError, match="identical input content"):
        validate_split_overlap(train, test)


def test_split_overlap_by_id(tmp_path):
    train = load_dataset(write_jsonl(tmp_path, record("shared", "Train email")))
    test = load_dataset(write_jsonl(tmp_path, record("shared", "Test email")))
    with pytest.raises(DatasetError, match="shared ids"):
        validate_split_overlap(train, test)
