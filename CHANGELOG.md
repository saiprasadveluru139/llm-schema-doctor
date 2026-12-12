# Changelog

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
