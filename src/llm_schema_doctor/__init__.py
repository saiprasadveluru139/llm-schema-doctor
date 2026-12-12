"""llm-schema-doctor: cross-provider portability linting for JSON Schemas."""

from llm_schema_doctor.portable_rewriter import rewrite_schema_to_portable_subset
from llm_schema_doctor.provider_profiles import ALL_PROVIDER_NAMES
from llm_schema_doctor.schema_analyzer import SchemaFinding, analyze_schema

__all__ = [
    "ALL_PROVIDER_NAMES",
    "SchemaFinding",
    "analyze_schema",
    "rewrite_schema_to_portable_subset",
]
__version__ = "0.1.0"
