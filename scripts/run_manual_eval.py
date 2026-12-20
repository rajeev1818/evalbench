import json
import sys
from pathlib import Path
from statistics import mean

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from extractor import ExtractionMode, extract_email

rows = [json.loads(line) for line in (ROOT / "datasets/manual_eval.jsonl").read_text().splitlines()]
results = []
for row in rows:
    for mode in ExtractionMode:
        result = extract_email(row["input"], mode)
        results.append({
            "id": row["id"], "mode": mode.value, "expected_intent": row["expected"]["intent"],
            "expected_category": row["expected"]["category"], "status": result.metadata.status,
            "valid_json": result.metadata.status not in {"invalid_json", "empty_output", "missing_output"},
            "schema_valid": result.extraction is not None,
            "correct_intent": result.extraction is not None and result.extraction.intent == row["expected"]["intent"],
            "correct_category": result.extraction is not None and result.extraction.category == row["expected"]["category"],
            "latency_ms": result.metadata.latency_ms, "input_tokens": result.metadata.input_tokens or 0,
            "output_tokens": result.metadata.output_tokens or 0, "error": result.metadata.error,
        })

out = ROOT / "reports/manual_eval_results.json"
out.parent.mkdir(exist_ok=True)
out.write_text(json.dumps(results, indent=2))
lines = ["# Manual extraction evaluation", "", "Results are from 30 live requests (10 emails × 3 modes).", "", "| Metric | Prompt-only | JSON mode | Structured |", "| --- | ---: | ---: | ---: |"]
for label, key in [("Total requests", None), ("Valid JSON", "valid_json"), ("Schema-valid outputs", "schema_valid"), ("Correct intent", "correct_intent"), ("Correct category", "correct_category")]:
    values = []
    for mode in ExtractionMode:
        subset = [r for r in results if r["mode"] == mode.value]
        values.append(len(subset) if key is None else sum(r[key] for r in subset))
    lines.append(f"| {label} | {values[0]} | {values[1]} | {values[2]} |")
for label, key, fmt in [("Average latency", "latency_ms", "{:.1f} ms"), ("Total input tokens", "input_tokens", "{}"), ("Total output tokens", "output_tokens", "{}")]:
    values = []
    for mode in ExtractionMode:
        subset = [r for r in results if r["mode"] == mode.value]
        value = mean(r[key] for r in subset) if key == "latency_ms" else sum(r[key] for r in subset)
        values.append(fmt.format(value))
    lines.append(f"| {label} | {values[0]} | {values[1]} | {values[2]} |")
lines += ["", "## Per-request outcomes", "", "| ID | Mode | Status | Intent | Category | Latency |", "| --- | --- | --- | --- | --- | ---: |"]
for r in results:
    lines.append(f"| {r['id']} | {r['mode']} | {r['status']} | {'yes' if r['correct_intent'] else 'no'} | {'yes' if r['correct_category'] else 'no'} | {r['latency_ms']} ms |")
(ROOT / "reports/manual_eval_report.md").write_text("\n".join(lines) + "\n")
print((ROOT / "reports/manual_eval_report.md"))
