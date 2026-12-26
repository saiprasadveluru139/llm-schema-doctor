"""Provider profiles: which JSON Schema constraints each structured-output
provider rejects, silently drops, or enforces.

The profiles encode the documented subsets as of December 2026:

- OpenAI strict structured outputs require every object property to be
  listed in ``required`` and ``additionalProperties`` to be ``false``, and
  do not support numeric bounds, string-length bounds, patterns, or array
  size bounds.
- Anthropic structured outputs reject recursive references and reject
  numeric and string-length bounds.
- Gemini accepts many bounded constraints but does not enforce them:
  length and numeric bounds are silently ignored at generation time.

A finding therefore has one of two severities per provider: ``rejected``
(the provider refuses the schema) or ``silently_dropped`` (the provider
accepts the schema but does not enforce the constraint).
"""

from dataclasses import dataclass, field

SEVERITY_REJECTED = "rejected"
SEVERITY_SILENTLY_DROPPED = "silently_dropped"


@dataclass(frozen=True)
class ProviderProfile:
    provider_name: str
    display_name: str
    rejected_keywords: frozenset
    silently_dropped_keywords: frozenset
    rejects_recursive_references: bool
    requires_all_properties_required: bool
    requires_additional_properties_false: bool
    notes: tuple = field(default_factory=tuple)


_NUMERIC_BOUND_KEYWORDS = frozenset(
    {"minimum", "maximum", "exclusiveMinimum", "exclusiveMaximum", "multipleOf"}
)
_STRING_BOUND_KEYWORDS = frozenset({"minLength", "maxLength", "pattern"})
_ARRAY_BOUND_KEYWORDS = frozenset({"minItems", "maxItems", "uniqueItems"})

PROVIDER_PROFILES = {
    "openai": ProviderProfile(
        provider_name="openai",
        display_name="OpenAI strict structured outputs",
        rejected_keywords=_NUMERIC_BOUND_KEYWORDS
        | _STRING_BOUND_KEYWORDS
        | _ARRAY_BOUND_KEYWORDS,
        silently_dropped_keywords=frozenset(),
        rejects_recursive_references=False,
        requires_all_properties_required=True,
        requires_additional_properties_false=True,
        notes=(
            "Strict mode requires every property in 'required' and "
            "'additionalProperties: false' on every object.",
        ),
    ),
    "anthropic": ProviderProfile(
        provider_name="anthropic",
        display_name="Anthropic structured outputs",
        rejected_keywords=_NUMERIC_BOUND_KEYWORDS | _STRING_BOUND_KEYWORDS,
        silently_dropped_keywords=frozenset(),
        rejects_recursive_references=True,
        requires_all_properties_required=False,
        requires_additional_properties_false=False,
        notes=(
            "Recursive $ref structures and numeric/string bounds are "
            "rejected with a 400 error.",
        ),
    ),
    "gemini": ProviderProfile(
        provider_name="gemini",
        display_name="Gemini structured outputs",
        rejected_keywords=frozenset(),
        silently_dropped_keywords=_NUMERIC_BOUND_KEYWORDS
        | _STRING_BOUND_KEYWORDS
        | _ARRAY_BOUND_KEYWORDS,
        rejects_recursive_references=False,
        requires_all_properties_required=False,
        requires_additional_properties_false=False,
        notes=(
            "Bounds are accepted in the schema but not enforced during "
            "generation, so validation must happen in application code.",
        ),
    ),
}

ALL_PROVIDER_NAMES = tuple(PROVIDER_PROFILES.keys())


def get_provider_profile(provider_name):
    try:
        return PROVIDER_PROFILES[provider_name]
    except KeyError:
        raise ValueError(
            f"Unknown provider {provider_name!r}; choose from "
            f"{', '.join(ALL_PROVIDER_NAMES)}"
        ) from None


def validate_provider_names(provider_names):
    """Return provider names as a list, rejecting unusable selections.

    An empty selection would otherwise produce a clean-looking report
    that checked nothing, and a repeated name (for example a mistyped
    ``openai,openai`` where ``anthropic`` was meant) would silently
    collapse into one entry, so a provider the caller intended to check
    would never be checked at all. Both are setup errors.
    """
    if isinstance(provider_names, (str, bytes)):
        raise ValueError(
            "Provider names must be passed as a list of names, not a "
            f"single string; pass [{provider_names!r}] instead."
        )
    validated_provider_names = list(provider_names)
    if not validated_provider_names:
        raise ValueError("At least one provider name is required.")
    seen_provider_names = set()
    duplicate_provider_names = []
    for provider_name in validated_provider_names:
        if (
            provider_name in seen_provider_names
            and provider_name not in duplicate_provider_names
        ):
            duplicate_provider_names.append(provider_name)
        seen_provider_names.add(provider_name)
    if duplicate_provider_names:
        raise ValueError(
            "Provider names must not be repeated; repeated: "
            + ", ".join(sorted(duplicate_provider_names))
        )
    return validated_provider_names
