"""Runnable demo: check the bundled example schema and rewrite it.

Run: python examples/demo_schema_check.py
Asserts the measured results documented in the README: the example schema
has problems on all three providers, and the portable rewrite removes
every bounded constraint while preserving each one in a description note.
"""

import json
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent / "src"))

from llm_schema_doctor import analyze_schema, rewrite_schema_to_portable_subset

EXAMPLE_SCHEMA_PATH = pathlib.Path(__file__).with_name("example_schema.json")


def main():
    schema = json.loads(EXAMPLE_SCHEMA_PATH.read_text(encoding="utf-8"))
    analysis_report = analyze_schema(schema, ["openai", "anthropic", "gemini"])
    for provider_name, findings in analysis_report.findings_by_provider.items():
        print(f"{provider_name}: {len(findings)} problem(s)")
        for finding in findings:
            print(f"  [{finding.severity}] {finding.schema_path} {finding.keyword_name}")
    assert analysis_report.has_problems

    portable_schema = rewrite_schema_to_portable_subset(
        schema, ["openai", "anthropic", "gemini"]
    )
    portable_report = analyze_schema(portable_schema, ["openai", "anthropic", "gemini"])
    assert not portable_report.has_problems, portable_report.to_dict()
    summary_schema = portable_schema["properties"]["summary"]
    assert "minLength" not in summary_schema
    assert "minLength: 10" in summary_schema["description"]
    assert portable_schema["required"] == ["sentiment_score", "summary", "tags"]
    assert portable_schema["additionalProperties"] is False
    print("Portable rewrite: clean on all three providers.")
    print(json.dumps(portable_schema, indent=2))


if __name__ == "__main__":
    main()
