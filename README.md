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
pip install llm-schema-doctor
```

## Quickstart

```bash
llm-schema-doctor check my_schema.json
llm-schema-doctor check my_schema.json --providers openai,anthropic
llm-schema-doctor check my_schema.json --format json
llm-schema-doctor check my_schema.json --rewrite-output-file-path portable_schema.json
llm-schema-doctor check --pydantic-model my_models:OrderSummary
llm-schema-doctor check zod_export.json --zod-export
```

Exit codes: `0` no portability problems, `1` problems found, `2` setup
error (missing file, invalid JSON, unknown provider, or an empty or
repeated provider selection) — so the check drops straight into CI.
The library functions raise `ValueError` for the same setup errors: an
empty or repeated provider selection never produces a clean-looking
report for providers that were not actually checked.

Runnable demos:

```bash
python examples/demo_schema_check.py
python examples/demo_model_inputs.py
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

## Pydantic and Zod inputs

Most schemas are authored as Pydantic models or Zod schemas, not as
hand-written JSON Schema files, so both are first-class inputs:

- **Pydantic** — pass the model class itself. The tool reads it through
  the model's own `model_json_schema()` method (Pydantic v2) or
  `schema()` method (Pydantic v1); this package never imports Pydantic,
  so either major version works:

  ```python
  from llm_schema_doctor import analyze_pydantic_model

  report = analyze_pydantic_model(OrderSummary, ["openai", "anthropic", "gemini"])
  ```

  On the command line, name the model by import path (the module must be
  importable — run from your project directory or set `PYTHONPATH`):

  ```bash
  llm-schema-doctor check --pydantic-model my_models:OrderSummary
  ```

- **Zod** — export the schema with your converter (`zod-to-json-schema`
  for Zod v3, or Zod v4's built-in `z.toJSONSchema()`), then check the
  export with `--zod-export`, or in Python with `analyze_zod_export`.
  Converter exports use the older draft-07 spelling (`definitions` and
  `#/definitions/...` references); the tool normalizes that spelling to
  `$defs` before checking, so a recursive definition in a Zod export is
  detected instead of silently missed.

## Python API

```python
from llm_schema_doctor import analyze_schema, rewrite_schema_to_portable_subset

report = analyze_schema(schema, ["openai", "anthropic", "gemini"])
for finding in report.findings:
    print(finding.provider_name, finding.severity, finding.schema_path, finding.keyword_name)
portable_schema = rewrite_schema_to_portable_subset(schema, ["openai", "anthropic", "gemini"])
```

## Stability

Version 1.0.0 is a stability declaration: no behaviour changed from
0.2.0. The stable 1.x surface — changed only in a major release — is
the three provider profiles (OpenAI strict, Anthropic, Gemini) and
their rejected / silently-dropped keyword sets, the schema analyzer's
finding shape (provider, severity, schema path, keyword) including
recursive-definition detection, the portable-subset rewriter's rules
(removed constraints preserved as description notes,
required/additionalProperties completion, input never mutated), the
Pydantic and Zod input helpers including the draft-07 export
normalization, the `check` command with its 0/1/2 exit codes and
text/JSON report forms, and the Python library API.

## Honest limits

- Provider subsets change; the profiles in
  `src/llm_schema_doctor/provider_profiles.py` are the documented subsets
  as of December 2026 and are data, not code — corrections are welcome as
  pull requests with a link to the provider documentation.
- Pydantic models are read through the model's own schema methods and
  Zod schemas through a converter's JSON Schema export; there is no
  TypeScript runtime here, so a Zod schema itself (not its export)
  cannot be read directly.
- Detection is static: a clean report means no *known* portability
  problem, not a guarantee a provider will accept every schema.

## Development

```bash
pip install -e ".[dev]"
pytest
```

## License

MIT
