# Changelog

## Unreleased

- Provider selection is now validated in the library API as well as the
  CLI: an empty provider list, a repeated provider name, and provider
  names passed as a single string are setup errors (`ValueError`, CLI
  exit 2) instead of silently producing a clean-looking report that
  checked nothing, or collapsing a mistyped duplicate (for example
  `openai,openai` where `anthropic` was meant) so an intended provider
  was never checked. Applies to both `analyze_schema` and
  `rewrite_schema_to_portable_subset`.
- README install section corrected: the package is published on PyPI,
  so the stale "forthcoming / install from GitHub" note is removed.

## 1.0.0 — 2026-12-12

Stability declaration — no behaviour change from 0.2.0. The stable 1.x
surface, changed only in a major release, is: the three provider profiles
(OpenAI strict, Anthropic, Gemini) and their rejected / silently-dropped
keyword sets, the schema analyzer's finding shape (provider, severity,
schema path, keyword) including recursive-definition detection, the
portable-subset rewriter's rules (removed constraints preserved as
description notes, required/additionalProperties completion, input never
mutated), the Pydantic and Zod input helpers including the draft-07
export normalization, the `check` command with its 0/1/2 exit codes and
text/JSON report forms, and the Python library API. Development Status
moves to Beta.

## 0.2.0 — 2026-12-12

Pydantic and Zod input helpers — the two ways schemas are actually
authored, instead of hand-written JSON Schema files.

- Pydantic: `analyze_pydantic_model` / `rewrite_pydantic_model_to_portable_subset`
  read a model class through its own `model_json_schema()` (Pydantic v2)
  or `schema()` (Pydantic v1) method — the package never imports Pydantic,
  so either major version works. `load_pydantic_model_class` resolves an
  import path like `my_models:OrderSummary`, and the CLI gained
  `check --pydantic-model my_models:OrderSummary` (the module must be
  importable; import and attribute failures are setup errors, exit 2).
- Zod: converter exports (zod-to-json-schema for Zod v3, Zod v4's
  `z.toJSONSchema()`) use the draft-07 spelling — a top-level `$schema`
  declaration and `definitions` with `#/definitions/...` references.
  `extract_json_schema_from_zod_export` normalizes that spelling to
  `$defs` / `#/$defs/...`, so recursive definitions in a Zod export are
  detected instead of silently missed; `analyze_zod_export` /
  `rewrite_zod_export_to_portable_subset` wrap it, and the CLI gained
  `check --zod-export <file>`. The caller's export is never mutated.
- Runnable demo (`examples/demo_model_inputs.py`) over a stand-in
  Pydantic-style model and the bundled Zod export
  (`examples/example_zod_export.json`): the model's bounds are flagged on
  all three providers, and the Zod export's recursive definition is
  flagged for Anthropic after normalization.
- Tests: 29 total (12 before), including a test against the real
  Pydantic package that runs when Pydantic is installed and skips
  cleanly when it is not.

## 0.1.0 — 2026-12-12

First release.

- Provider profiles for OpenAI strict structured outputs, Anthropic
  structured outputs, and Gemini structured outputs, encoded as data:
  which constraint keywords each provider rejects, which it accepts but
  silently does not enforce, whether recursive references are rejected,
  and OpenAI strict mode's all-properties-required and
  `additionalProperties: false` rules.
- Schema analyzer: walks a JSON Schema (including nested objects, arrays,
  and `$defs`) and reports a finding per problem with the provider, the
  severity (`rejected` / `silently_dropped`), the schema path, and the
  keyword; recursive definitions are detected by following `$ref` chains.
- Portable rewriter: removes every constraint a selected provider would
  reject or drop, preserves each removed constraint as a note appended to
  the nearest `description`, adds all properties to `required` and sets
  `additionalProperties: false` where a selected provider requires it,
  and never mutates the caller's schema. Recursive definitions are
  reported, not unrolled.
- CLI: `llm-schema-doctor check <schema-file>` with `--providers`,
  `--format text|json`, and `--rewrite-output-file-path`; exit codes
  0 (clean) / 1 (problems) / 2 (setup error).
- Runnable demo (`examples/demo_schema_check.py`) over a bundled example
  schema: problems on all three providers, and a portable rewrite that
  checks clean on all three.
