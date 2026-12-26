"""Rewrite a schema to the portable subset shared by the chosen providers.

Constraints a chosen provider would reject or silently drop are removed,
and each removed constraint is preserved as a human-readable note appended
to the nearest ``description`` so the intent is not lost — application-side
validators can be written from those notes. For providers that require it,
every property is added to ``required`` and ``additionalProperties`` is set
to ``false``. Recursive definitions are not unrolled in this version; the
analyzer reports them and the rewriter leaves them unchanged.
"""

import copy

from llm_schema_doctor.provider_profiles import (
    get_provider_profile,
    validate_provider_names,
)


def _combined_unsupported_keywords(provider_names):
    unsupported_keywords = set()
    requires_all_properties_required = False
    requires_additional_properties_false = False
    for provider_name in provider_names:
        provider_profile = get_provider_profile(provider_name)
        unsupported_keywords |= provider_profile.rejected_keywords
        unsupported_keywords |= provider_profile.silently_dropped_keywords
        requires_all_properties_required = (
            requires_all_properties_required
            or provider_profile.requires_all_properties_required
        )
        requires_additional_properties_false = (
            requires_additional_properties_false
            or provider_profile.requires_additional_properties_false
        )
    return (
        unsupported_keywords,
        requires_all_properties_required,
        requires_additional_properties_false,
    )


def _rewrite_node(schema_node, unsupported_keywords, require_all, require_no_additional):
    if isinstance(schema_node, list):
        return [
            _rewrite_node(item, unsupported_keywords, require_all, require_no_additional)
            for item in schema_node
        ]
    if not isinstance(schema_node, dict):
        return schema_node

    removed_constraint_notes = []
    rewritten_node = {}
    for keyword_name, keyword_value in schema_node.items():
        if keyword_name in unsupported_keywords:
            removed_constraint_notes.append(f"{keyword_name}: {keyword_value}")
        else:
            rewritten_node[keyword_name] = _rewrite_node(
                keyword_value, unsupported_keywords, require_all, require_no_additional
            )

    if removed_constraint_notes:
        constraint_note = (
            "Constraints not portable across the selected providers "
            "(enforce in application code): "
            + "; ".join(removed_constraint_notes)
            + "."
        )
        existing_description = rewritten_node.get("description")
        if isinstance(existing_description, str) and existing_description:
            rewritten_node["description"] = existing_description + " " + constraint_note
        else:
            rewritten_node["description"] = constraint_note

    properties = rewritten_node.get("properties")
    if isinstance(properties, dict) and properties:
        if require_all:
            rewritten_node["required"] = sorted(properties.keys())
        if require_no_additional:
            rewritten_node["additionalProperties"] = False
    return rewritten_node


def rewrite_schema_to_portable_subset(schema, provider_names):
    """Return a new schema dict portable across all named providers."""
    if not isinstance(schema, dict):
        raise ValueError("The schema must be a JSON object.")
    provider_names = validate_provider_names(provider_names)
    (
        unsupported_keywords,
        require_all,
        require_no_additional,
    ) = _combined_unsupported_keywords(provider_names)
    return _rewrite_node(
        copy.deepcopy(schema), unsupported_keywords, require_all, require_no_additional
    )
