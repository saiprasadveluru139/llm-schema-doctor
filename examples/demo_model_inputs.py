"""Runnable demo: check a Pydantic-style model and a Zod export directly.

Run: python examples/demo_model_inputs.py

The Pydantic side uses a stand-in class exposing the same
``model_json_schema()`` method a real Pydantic v2 model exposes, so the
demo runs with no dependencies; with a real model class the calls are
identical. The Zod side loads the bundled converter export
(``example_zod_export.json``, draft-07 spelling) and shows that its
recursive definition is only visible after normalization.
"""

import json
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent / "src"))

from llm_schema_doctor import (
    analyze_pydantic_model,
    analyze_zod_export,
    rewrite_pydantic_model_to_portable_subset,
)

ALL_PROVIDER_NAMES = ["openai", "anthropic", "gemini"]
ZOD_EXPORT_PATH = pathlib.Path(__file__).with_name("example_zod_export.json")


class ArticleSummaryModel:
    """Stand-in for a Pydantic v2 model (same model_json_schema method)."""

    @classmethod
    def model_json_schema(cls):
        return {
            "title": "ArticleSummaryModel",
            "type": "object",
            "properties": {
                "summary": {"type": "string", "minLength": 10, "maxLength": 500},
                "score": {"type": "number", "minimum": 0, "maximum": 1},
            },
            "required": ["summary"],
        }


def main():
    pydantic_report = analyze_pydantic_model(ArticleSummaryModel, ALL_PROVIDER_NAMES)
    for provider_name, findings in pydantic_report.findings_by_provider.items():
        print(f"pydantic model -> {provider_name}: {len(findings)} problem(s)")
    assert pydantic_report.has_problems

    portable_schema = rewrite_pydantic_model_to_portable_subset(
        ArticleSummaryModel, ALL_PROVIDER_NAMES
    )
    assert "minLength" not in portable_schema["properties"]["summary"]
    assert portable_schema["required"] == ["score", "summary"]
    print("pydantic model -> portable rewrite keeps the bounds as description notes.")

    zod_export = json.loads(ZOD_EXPORT_PATH.read_text(encoding="utf-8"))
    zod_report = analyze_zod_export(zod_export, ALL_PROVIDER_NAMES)
    for provider_name, findings in zod_report.findings_by_provider.items():
        print(f"zod export -> {provider_name}: {len(findings)} problem(s)")
    anthropic_keywords = {
        finding.keyword_name
        for finding in zod_report.findings_by_provider["anthropic"]
    }
    # The recursive Category definition is flagged only because the export's
    # draft-07 'definitions' spelling was normalized to '$defs' first.
    assert "$ref" in anthropic_keywords
    print("zod export -> recursive definition detected after normalization.")


if __name__ == "__main__":
    main()
