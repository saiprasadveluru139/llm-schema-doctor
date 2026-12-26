import json

from llm_schema_doctor import analyze_schema, rewrite_schema_to_portable_subset
from llm_schema_doctor.cli import main


def test_rewrite_removes_bounds_and_preserves_them_in_description():
    schema = {
        "type": "object",
        "properties": {"summary": {"type": "string", "minLength": 10}},
        "required": ["summary"],
        "additionalProperties": False,
    }
    portable = rewrite_schema_to_portable_subset(schema, ["openai", "anthropic", "gemini"])
    assert "minLength" not in portable["properties"]["summary"]
    assert "minLength: 10" in portable["properties"]["summary"]["description"]
    assert not analyze_schema(portable, ["openai", "anthropic", "gemini"]).has_problems
    # The caller's schema is never mutated.
    assert schema["properties"]["summary"]["minLength"] == 10


def test_rewrite_rejects_empty_and_repeated_provider_selections():
    schema = {"type": "integer", "minimum": 1}
    for provider_names in ([], ["gemini", "gemini"]):
        try:
            rewrite_schema_to_portable_subset(schema, provider_names)
        except ValueError:
            pass
        else:
            raise AssertionError(f"expected ValueError for {provider_names}")


def test_rewrite_for_gemini_only_still_removes_dropped_bounds():
    schema = {"type": "integer", "minimum": 1}
    portable = rewrite_schema_to_portable_subset(schema, ["gemini"])
    assert "minimum" not in portable
    assert "minimum: 1" in portable["description"]


def test_cli_exit_codes_and_rewrite_output(tmp_path, capsys):
    schema_path = tmp_path / "schema.json"
    schema_path.write_text(json.dumps({"type": "string", "minLength": 2}), encoding="utf-8")
    assert main(["check", str(schema_path)]) == 1
    rewrite_path = tmp_path / "portable.json"
    assert (
        main(
            [
                "check",
                str(schema_path),
                "--rewrite-output-file-path",
                str(rewrite_path),
            ]
        )
        == 1
    )
    portable = json.loads(rewrite_path.read_text(encoding="utf-8"))
    assert "minLength" not in portable
    clean_path = tmp_path / "clean.json"
    clean_path.write_text(json.dumps({"type": "string"}), encoding="utf-8")
    assert main(["check", str(clean_path)]) == 0
    assert main(["check", str(tmp_path / "missing.json")]) == 2
    capsys.readouterr()


def test_cli_json_format(tmp_path, capsys):
    schema_path = tmp_path / "schema.json"
    schema_path.write_text(json.dumps({"type": "string", "pattern": "^a"}), encoding="utf-8")
    assert main(["check", str(schema_path), "--format", "json", "--providers", "gemini"]) == 1
    report = json.loads(capsys.readouterr().out)
    assert report["providers"]["gemini"][0]["severity"] == "silently_dropped"


def test_demo_script_runs():
    import pathlib
    import subprocess
    import sys

    demo_path = pathlib.Path(__file__).resolve().parent.parent / "examples" / "demo_schema_check.py"
    completed_process = subprocess.run(
        [sys.executable, str(demo_path)], capture_output=True, text=True
    )
    assert completed_process.returncode == 0, completed_process.stderr
    assert "clean on all three providers" in completed_process.stdout
