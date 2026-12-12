"""llm-schema-doctor: cross-provider portability linting for JSON Schemas."""

from llm_schema_doctor.model_input_helpers import (
    analyze_pydantic_model,
    analyze_zod_export,
    extract_json_schema_from_pydantic_model,
    extract_json_schema_from_zod_export,
    load_pydantic_model_class,
    rewrite_pydantic_model_to_portable_subset,
    rewrite_zod_export_to_portable_subset,
)
from llm_schema_doctor.portable_rewriter import rewrite_schema_to_portable_subset
from llm_schema_doctor.provider_profiles import ALL_PROVIDER_NAMES
from llm_schema_doctor.schema_analyzer import SchemaFinding, analyze_schema

__all__ = [
    "ALL_PROVIDER_NAMES",
    "SchemaFinding",
    "analyze_pydantic_model",
    "analyze_schema",
    "analyze_zod_export",
    "extract_json_schema_from_pydantic_model",
    "extract_json_schema_from_zod_export",
    "load_pydantic_model_class",
    "rewrite_pydantic_model_to_portable_subset",
    "rewrite_schema_to_portable_subset",
    "rewrite_zod_export_to_portable_subset",
]
__version__ = "0.2.0"
