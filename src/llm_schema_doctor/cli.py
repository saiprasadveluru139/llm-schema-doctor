"""Command line interface: `llm-schema-doctor check <schema-file>`."""

import argparse
import json
import sys

from llm_schema_doctor.model_input_helpers import (
    extract_json_schema_from_pydantic_model,
    extract_json_schema_from_zod_export,
    load_pydantic_model_class,
)
from llm_schema_doctor.portable_rewriter import rewrite_schema_to_portable_subset
from llm_schema_doctor.provider_profiles import ALL_PROVIDER_NAMES
from llm_schema_doctor.schema_analyzer import analyze_schema


def _format_text_report(analysis_report):
    lines = []
    for provider_name, findings in analysis_report.findings_by_provider.items():
        if not findings:
            lines.append(f"{provider_name}: OK — no portability problems found.")
            continue
        lines.append(f"{provider_name}: {len(findings)} problem(s)")
        for finding in findings:
            lines.append(
                f"  [{finding.severity}] {finding.schema_path} "
                f"({finding.keyword_name}): {finding.explanation}"
            )
    return "\n".join(lines)


def main(argument_list=None):
    argument_parser = argparse.ArgumentParser(prog="llm-schema-doctor")
    subparsers = argument_parser.add_subparsers(dest="command_name", required=True)
    check_parser = subparsers.add_parser(
        "check", help="Check a JSON Schema file against provider subsets."
    )
    check_parser.add_argument("schema_file_path", nargs="?")
    check_parser.add_argument(
        "--pydantic-model",
        default=None,
        help=(
            "Check a Pydantic model class instead of a schema file, given as "
            "an import path like 'my_models:OrderSummary'. The module must be "
            "importable (run from the project directory, or set PYTHONPATH)."
        ),
    )
    check_parser.add_argument(
        "--zod-export",
        action="store_true",
        help=(
            "Treat the schema file as a Zod converter export "
            "(zod-to-json-schema or z.toJSONSchema output) and normalize its "
            "draft-07 definitions spelling before checking."
        ),
    )
    check_parser.add_argument(
        "--providers",
        default=",".join(ALL_PROVIDER_NAMES),
        help="Comma-separated providers (default: all).",
    )
    check_parser.add_argument("--format", choices=["text", "json"], default="text")
    check_parser.add_argument(
        "--rewrite-output-file-path",
        default=None,
        help="Also write a portable-subset rewrite of the schema to this file.",
    )
    parsed_arguments = argument_parser.parse_args(argument_list)

    provider_names = [
        provider_name.strip()
        for provider_name in parsed_arguments.providers.split(",")
        if provider_name.strip()
    ]
    if not provider_names:
        print("error: at least one provider is required", file=sys.stderr)
        return 2
    if parsed_arguments.pydantic_model and parsed_arguments.schema_file_path:
        print(
            "error: pass either a schema file or --pydantic-model, not both",
            file=sys.stderr,
        )
        return 2
    if parsed_arguments.pydantic_model and parsed_arguments.zod_export:
        print(
            "error: --zod-export applies to schema files, not --pydantic-model",
            file=sys.stderr,
        )
        return 2
    if not parsed_arguments.pydantic_model and not parsed_arguments.schema_file_path:
        print(
            "error: a schema file path or --pydantic-model is required",
            file=sys.stderr,
        )
        return 2
    try:
        if parsed_arguments.pydantic_model:
            model_class = load_pydantic_model_class(parsed_arguments.pydantic_model)
            schema = extract_json_schema_from_pydantic_model(model_class)
        else:
            with open(parsed_arguments.schema_file_path, encoding="utf-8") as schema_file:
                schema = json.load(schema_file)
            if parsed_arguments.zod_export:
                schema = extract_json_schema_from_zod_export(schema)
        analysis_report = analyze_schema(schema, provider_names)
    except (OSError, ValueError, json.JSONDecodeError) as error:
        print(f"error: {error}", file=sys.stderr)
        return 2

    if parsed_arguments.rewrite_output_file_path:
        portable_schema = rewrite_schema_to_portable_subset(schema, provider_names)
        with open(parsed_arguments.rewrite_output_file_path, "w", encoding="utf-8") as output_file:
            json.dump(portable_schema, output_file, indent=2)
            output_file.write("\n")

    if parsed_arguments.format == "json":
        print(json.dumps(analysis_report.to_dict(), indent=2))
    else:
        print(_format_text_report(analysis_report))
    return 1 if analysis_report.has_problems else 0


if __name__ == "__main__":
    raise SystemExit(main())
