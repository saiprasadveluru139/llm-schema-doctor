# llm-schema-doctor

A cross-provider portability linter for structured-output JSON Schemas.

The same schema behaves differently on every provider: one provider
rejects it with a 400 error, another accepts it and silently ignores the
constraints you cared about, and the failure only surfaces at API-call
time in production. This tool tells you at build time — offline, with no
API keys — exactly which constraints each provider will reject, silently
drop, or enforce, and it can rewrite the schema to the portable subset
shared by the providers you target.

## Install

```bash
pip install llm-schema-doctor   # forthcoming — until the first PyPI release lands, install from GitHub:
pip install git+https://github.com/saiprasadveluru139/llm-schema-doctor
```

## Quickstart

```bash
llm-schema-doctor check my_schema.json
llm-schema-doctor check my_schema.json --providers openai,anthropic
llm-schema-doctor check my_schema.json --format json
llm-schema-doctor check my_schema.json --rewrite-output-file-path portable_schema.json
```

Exit codes: `0` no portability problems, `1` problems found, `2` setup
error (missing file, invalid JSON, unknown provider) — so the check drops
straight into CI.

Runnable demo:

```bash
python examples/demo_schema_check.py
```

The bundled example schema (a summary with length bounds, a score with
numeric bounds, and a tag list with a size bound, where only one property
is listed as required) has problems on all three providers; the portable
rewrite of it is clean on all three.

## What each provider does (profiles as of December 2026)

- **OpenAI strict structured outputs** — rejects numeric bounds
  (`minimum`, `maximum`, `exclusiveMinimum`, `exclusiveMaximum`,
  `multipleOf`), string bounds (`minLength`, `maxLength`, `pattern`),
  and array bounds (`minItems`, `maxItems`, `uniqueItems`). Every object
  must list every property in `required` and set
  `additionalProperties: false`.
- **Anthropic structured outputs** — rejects the same numeric and string
  bounds, and rejects recursive `$ref` definitions.
- **Gemini structured outputs** — accepts numeric, string, and array
  bounds but does not enforce them during generation: the constraint is
  silently dropped, so the same schema validates less than you think.
  Enforce dropped bounds in application code.

## The portable rewrite

`rewrite_schema_to_portable_subset(schema, provider_names)` (or the CLI's
`--rewrite-output-file-path`) returns a new schema — the input is never
mutated — in which:

- every constraint a selected provider would reject or silently drop is
  removed, and preserved as a note appended to the nearest `description`
  (for example `Constraints not portable across the selected providers
  (enforce in application code): minLength: 10.`), so the intent survives
  for whoever writes the application-side validator;
- for providers that require it, every property is added to `required`
  and `additionalProperties` is set to `false`.

Recursive definitions are reported by the analyzer but are **not**
unrolled by the rewriter in this version — unrolling a recursive
structure is a modelling decision, not a mechanical rewrite.

## Python API

```python
from llm_schema_doctor import analyze_schema, rewrite_schema_to_portable_subset

report = analyze_schema(schema, ["openai", "anthropic", "gemini"])
for finding in report.findings:
    print(finding.provider_name, finding.severity, finding.schema_path, finding.keyword_name)
portable_schema = rewrite_schema_to_portable_subset(schema, ["openai", "anthropic", "gemini"])
```

## Honest limits

- Provider subsets change; the profiles in
  `src/llm_schema_doctor/provider_profiles.py` are the documented subsets
  as of December 2026 and are data, not code — corrections are welcome as
  pull requests with a link to the provider documentation.
- This version checks JSON Schema documents directly. Export a Pydantic
  model with `model_json_schema()` or a Zod schema with a JSON Schema
  converter first, then check the result.
- Detection is static: a clean report means no *known* portability
  problem, not a guarantee a provider will accept every schema.

## Development

```bash
pip install -e ".[dev]"
pytest
```

## License

MIT
