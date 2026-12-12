import importlib.util
import json
import pathlib
import subprocess
import sys

import pytest

from llm_schema_doctor import (
    analyze_pydantic_model,
    analyze_zod_export,
    extract_json_schema_from_pydantic_model,
    extract_json_schema_from_zod_export,
    load_pydantic_model_class,
    rewrite_pydantic_model_to_portable_subset,
    rewrite_zod_export_to_portable_subset,
)
from llm_schema_doctor.cli import main as cli_main
from example_pydantic_models import (
    FakePydanticVersionOneModel,
    FakePydanticVersionTwoModel,
    NotAModel,
)

ALL_PROVIDERS = ["openai", "anthropic", "gemini"]


def test_extracts_schema_from_pydantic_version_two_model():
    schema = extract_json_schema_from_pydantic_model(FakePydanticVersionTwoModel)
    assert schema["properties"]["summary"]["minLength"] == 10


def test_extracts_schema_from_pydantic_version_one_model():
    schema = extract_json_schema_from_pydantic_model(FakePydanticVersionOneModel)
    assert schema["properties"]["name"]["maxLength"] == 5


def test_non_model_class_is_a_clear_error():
    with pytest.raises(ValueError, match="does not look like a Pydantic model"):
        extract_json_schema_from_pydantic_model(NotAModel)


def test_load_pydantic_model_class_by_import_path():
    model_class = load_pydantic_model_class(
        "example_pydantic_models:FakePydanticVersionTwoModel"
    )
    assert model_class is FakePydanticVersionTwoModel


def test_load_pydantic_model_class_rejects_bad_paths():
    with pytest.raises(ValueError, match="must look like"):
        load_pydantic_model_class("no_colon_here")
    with pytest.raises(ValueError, match="Could not import"):
        load_pydantic_model_class("no_such_module_xyz:Thing")
    with pytest.raises(ValueError, match="has no attribute"):
        load_pydantic_model_class("example_pydantic_models:Missing")


def test_analyze_pydantic_model_reports_the_same_problems_as_its_schema():
    report = analyze_pydantic_model(FakePydanticVersionTwoModel, ALL_PROVIDERS)
    openai_keywords = {
        finding.keyword_name for finding in report.findings_by_provider["openai"]
    }
    assert {"minLength", "minimum", "required", "additionalProperties"} <= openai_keywords
    gemini_keywords = {
        finding.keyword_name for finding in report.findings_by_provider["gemini"]
    }
    assert gemini_keywords == {"minLength", "minimum"}


def test_rewrite_pydantic_model_returns_a_clean_portable_schema():
    portable_schema = rewrite_pydantic_model_to_portable_subset(
        FakePydanticVersionTwoModel, ALL_PROVIDERS
    )
    assert "minLength" not in portable_schema["properties"]["summary"]
    assert "minLength: 10" in portable_schema["properties"]["summary"]["description"]
    assert portable_schema["required"] == ["score", "summary"]
    assert portable_schema["additionalProperties"] is False


@pytest.mark.skipif(
    importlib.util.find_spec("pydantic") is None,
    reason="the real Pydantic package is not installed in this environment",
)
def test_real_pydantic_model_when_the_package_is_available():
    from pydantic import BaseModel, Field

    class RealSummaryModel(BaseModel):
        summary: str = Field(min_length=10)
        score: float = Field(ge=0)

    report = analyze_pydantic_model(RealSummaryModel, ["openai"])
    keywords = {
        finding.keyword_name for finding in report.findings_by_provider["openai"]
    }
    assert "minLength" in keywords


ZOD_EXPORT = {
    "$schema": "http://json-schema.org/draft-07/schema#",
    "type": "object",
    "properties": {
        "summary": {"type": "string", "minLength": 10},
        "category": {"$ref": "#/definitions/Category"},
    },
    "required": ["summary"],
    "definitions": {
        "Category": {
            "type": "object",
            "properties": {
                "label": {"type": "string", "maxLength": 20},
                "parent": {"$ref": "#/definitions/Category"},
            },
            "required": ["label"],
        }
    },
}


def test_zod_export_is_normalized_to_the_standard_spelling():
    schema = extract_json_schema_from_zod_export(ZOD_EXPORT)
    assert "$schema" not in schema
    assert "definitions" not in schema
    assert schema["properties"]["category"]["$ref"] == "#/$defs/Category"
    assert (
        schema["$defs"]["Category"]["properties"]["parent"]["$ref"]
        == "#/$defs/Category"
    )
    # The caller's export is never mutated.
    assert ZOD_EXPORT["properties"]["category"]["$ref"] == "#/definitions/Category"


def test_zod_export_recursion_is_detected_after_normalization():
    report = analyze_zod_export(ZOD_EXPORT, ["anthropic"])
    findings = report.findings_by_provider["anthropic"]
    assert any(finding.keyword_name == "$ref" for finding in findings)
    assert any(finding.keyword_name == "maxLength" for finding in findings)


def test_zod_export_rewrite_is_portable_and_keeps_notes():
    portable_schema = rewrite_zod_export_to_portable_subset(ZOD_EXPORT, ALL_PROVIDERS)
    assert "minLength" not in portable_schema["properties"]["summary"]
    assert "minLength: 10" in portable_schema["properties"]["summary"]["description"]
    report = analyze_zod_export(portable_schema, ["openai", "gemini"])
    assert not report.has_problems


def test_zod_export_must_be_a_json_object():
    with pytest.raises(ValueError, match="must be a JSON object"):
        extract_json_schema_from_zod_export(["not", "an", "object"])


def test_cli_checks_a_pydantic_model_by_import_path(capsys):
    exit_code = cli_main(
        ["check", "--pydantic-model", "example_pydantic_models:FakePydanticVersionTwoModel"]
    )
    captured_output = capsys.readouterr()
    assert exit_code == 1
    assert "openai" in captured_output.out


def test_cli_rejects_a_file_and_a_pydantic_model_together(capsys):
    exit_code = cli_main(
        [
            "check",
            "some_schema.json",
            "--pydantic-model",
            "example_pydantic_models:FakePydanticVersionTwoModel",
        ]
    )
    assert exit_code == 2
    assert "not both" in capsys.readouterr().err


def test_cli_unknown_pydantic_model_is_a_setup_error(capsys):
    exit_code = cli_main(["check", "--pydantic-model", "no_such_module_xyz:Thing"])
    assert exit_code == 2
    assert "Could not import" in capsys.readouterr().err


def test_cli_checks_a_zod_export_file(tmp_path, capsys):
    export_file_path = tmp_path / "zod_export.json"
    export_file_path.write_text(json.dumps(ZOD_EXPORT), encoding="utf-8")
    exit_code = cli_main(["check", str(export_file_path), "--zod-export"])
    captured_output = capsys.readouterr()
    assert exit_code == 1
    # Recursion is only visible after the definitions spelling is normalized.
    assert "$ref" in captured_output.out


def test_cli_pydantic_model_in_a_subprocess(tmp_path):
    """The documented workflow: run the CLI from a project directory."""
    models_file_path = tmp_path / "my_models.py"
    models_file_path.write_text(
        pathlib.Path(__file__).with_name("example_pydantic_models.py").read_text(
            encoding="utf-8"
        ),
        encoding="utf-8",
    )
    completed_process = subprocess.run(
        [
            sys.executable,
            "-m",
            "llm_schema_doctor.cli",
            "check",
            "--pydantic-model",
            "my_models:FakePydanticVersionTwoModel",
        ],
        cwd=tmp_path,
        capture_output=True,
        text=True,
    )
    assert completed_process.returncode == 1
    assert "openai" in completed_process.stdout
