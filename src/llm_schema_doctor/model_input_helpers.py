"""Feed Pydantic models and Zod schema exports into the doctor.

Pydantic models are read through the methods the model class itself
provides — ``model_json_schema()`` on Pydantic v2 and ``schema()`` on
Pydantic v1 — so this package never imports Pydantic and works with
either major version (or with any class exposing the same methods).

Zod schemas live in TypeScript/JavaScript, so they reach this tool as
the JSON Schema a converter produced: ``zod-to-json-schema`` for Zod v3
or Zod v4's built-in ``z.toJSONSchema()``. Those exports use the older
draft-07 spelling — a top-level ``$schema`` declaration and shared
definitions under ``definitions`` with ``#/definitions/...`` references.
The normalizer rewrites that spelling to the ``$defs`` spelling the
analyzer and rewriter already understand, so a Zod export and a
hand-written schema take exactly the same path through the tool.
"""

import copy
import importlib

from llm_schema_doctor.portable_rewriter import rewrite_schema_to_portable_subset
from llm_schema_doctor.schema_analyzer import analyze_schema

ZOD_EXPORT_SCHEMA_DECLARATION_KEY = "$schema"
ZOD_EXPORT_DEFINITIONS_KEY = "definitions"
STANDARD_DEFINITIONS_KEY = "$defs"
ZOD_EXPORT_REFERENCE_PREFIX = "#/definitions/"
STANDARD_REFERENCE_PREFIX = "#/$defs/"


def extract_json_schema_from_pydantic_model(model_class):
    """Return the JSON Schema dict a Pydantic model class reports.

    Tries the Pydantic v2 method first, then the v1 method. Raises
    ValueError with a clear message when the class offers neither, or
    when the method does not return a JSON object.
    """
    model_json_schema_method = getattr(model_class, "model_json_schema", None)
    if callable(model_json_schema_method):
        schema = model_json_schema_method()
    else:
        schema_method = getattr(model_class, "schema", None)
        if not callable(schema_method):
            raise ValueError(
                "The given class does not look like a Pydantic model: it has "
                "neither a model_json_schema() method (Pydantic v2) nor a "
                "schema() method (Pydantic v1)."
            )
        schema = schema_method()
    if not isinstance(schema, dict):
        raise ValueError("The model's schema method did not return a JSON object.")
    return schema


def load_pydantic_model_class(model_import_path):
    """Load a model class from an import path like ``my_models:OrderSummary``.

    The module part may itself contain dots (``my_package.my_models:Order``).
    Import and attribute failures raise ValueError naming the path, so the
    CLI can report them as setup errors.
    """
    module_name, separator, class_name = model_import_path.partition(":")
    if not separator or not module_name or not class_name:
        raise ValueError(
            "A Pydantic model import path must look like "
            "'module_name:ClassName' (for example 'my_models:OrderSummary')."
        )
    try:
        model_module = importlib.import_module(module_name)
    except ImportError as error:
        raise ValueError(
            f"Could not import module '{module_name}' for the Pydantic model: {error}"
        ) from error
    model_class = getattr(model_module, class_name, None)
    if model_class is None:
        raise ValueError(
            f"Module '{module_name}' has no attribute named '{class_name}'."
        )
    return model_class


def analyze_pydantic_model(model_class, provider_names):
    """Analyze a Pydantic model class directly, without exporting by hand."""
    schema = extract_json_schema_from_pydantic_model(model_class)
    return analyze_schema(schema, provider_names)


def rewrite_pydantic_model_to_portable_subset(model_class, provider_names):
    """Return the portable-subset rewrite of a Pydantic model's schema."""
    schema = extract_json_schema_from_pydantic_model(model_class)
    return rewrite_schema_to_portable_subset(schema, provider_names)


def _normalize_zod_export_node(schema_node):
    if isinstance(schema_node, list):
        return [_normalize_zod_export_node(item_value) for item_value in schema_node]
    if not isinstance(schema_node, dict):
        if isinstance(schema_node, str) and schema_node.startswith(
            ZOD_EXPORT_REFERENCE_PREFIX
        ):
            return STANDARD_REFERENCE_PREFIX + schema_node[len(ZOD_EXPORT_REFERENCE_PREFIX):]
        return schema_node
    normalized_node = {}
    for keyword_name, keyword_value in schema_node.items():
        if keyword_name == ZOD_EXPORT_SCHEMA_DECLARATION_KEY:
            continue
        normalized_keyword_name = (
            STANDARD_DEFINITIONS_KEY
            if keyword_name == ZOD_EXPORT_DEFINITIONS_KEY
            else keyword_name
        )
        normalized_node[normalized_keyword_name] = _normalize_zod_export_node(keyword_value)
    return normalized_node


def extract_json_schema_from_zod_export(exported_schema):
    """Normalize a Zod converter's JSON Schema export to the standard spelling.

    Removes the top-level ``$schema`` declaration and renames
    ``definitions`` to ``$defs``, rewriting every ``#/definitions/...``
    reference to match. An export that already uses the standard spelling
    passes through unchanged in content. The caller's data is never mutated.
    """
    if not isinstance(exported_schema, dict):
        raise ValueError("A Zod schema export must be a JSON object.")
    return _normalize_zod_export_node(copy.deepcopy(exported_schema))


def analyze_zod_export(exported_schema, provider_names):
    """Analyze a Zod converter's JSON Schema export directly."""
    schema = extract_json_schema_from_zod_export(exported_schema)
    return analyze_schema(schema, provider_names)


def rewrite_zod_export_to_portable_subset(exported_schema, provider_names):
    """Return the portable-subset rewrite of a Zod export's schema."""
    schema = extract_json_schema_from_zod_export(exported_schema)
    return rewrite_schema_to_portable_subset(schema, provider_names)
