"""Command line interface: `llm-schema-doctor check <schema-file>`."""

import argparse
import json
import sys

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
    check_parser.add_argument("schema_file_path")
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
    try:
        with open(parsed_arguments.schema_file_path, encoding="utf-8") as schema_file:
            schema = json.load(schema_file)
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
