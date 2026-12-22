from src.dataset import EvaluationCase, analyze_dataset


def case(identifier, intent, category, text, *, tags, difficulty="easy", name=None):
    return EvaluationCase(
        id=identifier,
        input=text,
        expected={
            "customer_name": name,
            "order_id": None,
            "category": category,
            "intent": intent,
            "priority": "medium",
            "sentiment": "neutral",
            "requested_action": "Help",
            "deadline": None,
        },
        difficulty=difficulty,
        tags=tags,
        description="test",
        primary_scenario="test",
    )


def test_analyze_dataset_returns_requested_statistics():
    stats = analyze_dataset([
        case("1", "refund", "billing", "one", tags=["refund"]),
        case("2", "inquiry", "general", "three", tags=["missing"], name="A"),
        case("3", "refund", "billing", "12345", tags=["refund", "missing"], difficulty="hard"),
    ])

    assert stats["total_cases"] == 3
    assert stats["intent_distribution"] == {"refund": 2, "inquiry": 1}
    assert stats["category_distribution"] == {"billing": 2, "general": 1}
    assert stats["difficulty_distribution"] == {"easy": 2, "hard": 1}
    assert stats["tag_distribution"] == {"refund": 2, "missing": 2}
    assert stats["null_counts"] == {
        "customer_name": 2, "order_id": 3, "requested_action": 0, "deadline": 3,
    }
    assert stats["average_input_length"] == 13 / 3
    assert stats["majority_class_baseline"] == 2 / 3


def test_analyze_empty_dataset():
    stats = analyze_dataset([])
    assert stats["total_cases"] == 0
    assert stats["average_input_length"] == 0.0
    assert stats["majority_class_baseline"] == 0.0
