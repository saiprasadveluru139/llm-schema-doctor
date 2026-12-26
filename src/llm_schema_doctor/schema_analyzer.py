"""Walk a JSON Schema and report per-provider portability findings."""

from dataclasses import dataclass, field

from llm_schema_doctor.provider_profiles import (
    SEVERITY_REJECTED,
    SEVERITY_SILENTLY_DROPPED,
    get_provider_profile,
    validate_provider_names,
)


@dataclass(frozen=True)
class SchemaFinding:
    provider_name: str
    severity: str
    schema_path: str
    keyword_name: str
    explanation: str

    def to_dict(self):
        return {
            "provider": self.provider_name,
            "severity": self.severity,
            "schema_path": self.schema_path,
            "keyword": self.keyword_name,
            "explanation": self.explanation,
        }


@dataclass
class SchemaAnalysisReport:
    findings_by_provider: dict = field(default_factory=dict)

    @property
    def findings(self):
        all_findings = []
        for provider_findings in self.findings_by_provider.values():
            all_findings.extend(provider_findings)
        return all_findings

    @property
    def has_problems(self):
        return any(self.findings_by_provider.values())

    def to_dict(self):
        return {
            "providers": {
                provider_name: [finding.to_dict() for finding in findings]
                for provider_name, findings in self.findings_by_provider.items()
            },
            "finding_count": len(self.findings),
        }


def _collect_reference_targets(schema_node, reference_targets):
    if isinstance(schema_node, dict):
        reference_value = schema_node.get("$ref")
        if isinstance(reference_value, str):
            reference_targets.add(reference_value)
        for child_value in schema_node.values():
            _collect_reference_targets(child_value, reference_targets)
    elif isinstance(schema_node, list):
        for child_value in schema_node:
            _collect_reference_targets(child_value, reference_targets)


def _definition_is_recursive(definition_name, definitions_by_name):
    """A definition is recursive if following its $refs returns to it."""
    visited_definition_names = set()
    definition_names_to_visit = [definition_name]
    while definition_names_to_visit:
        current_definition_name = definition_names_to_visit.pop()
        if current_definition_name == definition_name and visited_definition_names:
            return True
        if current_definition_name in visited_definition_names:
            continue
        visited_definition_names.add(current_definition_name)
        definition_node = definitions_by_name.get(current_definition_name)
        if definition_node is None:
            continue
        reference_targets = set()
        _collect_reference_targets(definition_node, reference_targets)
        for reference_target in reference_targets:
            if reference_target.startswith("#/$defs/"):
                referenced_name = reference_target[len("#/$defs/"):]
                if referenced_name == definition_name:
                    return True
                definition_names_to_visit.append(referenced_name)
    return False


def _walk_schema(schema_node, schema_path, provider_profile, findings):
    if isinstance(schema_node, list):
        for item_index, item_value in enumerate(schema_node):
            _walk_schema(item_value, f"{schema_path}[{item_index}]", provider_profile, findings)
        return
    if not isinstance(schema_node, dict):
        return

    for keyword_name in sorted(schema_node.keys()):
        if keyword_name in provider_profile.rejected_keywords:
            findings.append(
                SchemaFinding(
                    provider_name=provider_profile.provider_name,
                    severity=SEVERITY_REJECTED,
                    schema_path=schema_path,
                    keyword_name=keyword_name,
                    explanation=(
                        f"{provider_profile.display_name} rejects the "
                        f"'{keyword_name}' constraint; the request fails "
                        f"instead of producing output."
                    ),
                )
            )
        elif keyword_name in provider_profile.silently_dropped_keywords:
            findings.append(
                SchemaFinding(
                    provider_name=provider_profile.provider_name,
                    severity=SEVERITY_SILENTLY_DROPPED,
                    schema_path=schema_path,
                    keyword_name=keyword_name,
                    explanation=(
                        f"{provider_profile.display_name} accepts but does "
                        f"not enforce '{keyword_name}'; the constraint is "
                        f"silently dropped."
                    ),
                )
            )

    properties = schema_node.get("properties")
    if isinstance(properties, dict) and properties:
        if provider_profile.requires_all_properties_required:
            required_property_names = set(schema_node.get("required") or [])
            missing_property_names = sorted(set(properties) - required_property_names)
            if missing_property_names:
                findings.append(
                    SchemaFinding(
                        provider_name=provider_profile.provider_name,
                        severity=SEVERITY_REJECTED,
                        schema_path=schema_path,
                        keyword_name="required",
                        explanation=(
                            f"{provider_profile.display_name} requires every "
                            f"property to be listed in 'required'; missing: "
                            f"{', '.join(missing_property_names)}."
                        ),
                    )
                )
        if provider_profile.requires_additional_properties_false:
            if schema_node.get("additionalProperties") is not False:
                findings.append(
                    SchemaFinding(
                        provider_name=provider_profile.provider_name,
                        severity=SEVERITY_REJECTED,
                        schema_path=schema_path,
                        keyword_name="additionalProperties",
                        explanation=(
                            f"{provider_profile.display_name} requires "
                            f"'additionalProperties: false' on every object."
                        ),
                    )
                )

    for keyword_name, child_value in schema_node.items():
        child_path = f"{schema_path}.{keyword_name}" if schema_path != "$" else f"$.{keyword_name}"
        _walk_schema(child_value, child_path, provider_profile, findings)


def analyze_schema(schema, provider_names):
    """Return a SchemaAnalysisReport for the given provider names."""
    if not isinstance(schema, dict):
        raise ValueError("The schema must be a JSON object.")
    provider_names = validate_provider_names(provider_names)
    findings_by_provider = {}
    for provider_name in provider_names:
        provider_profile = get_provider_profile(provider_name)
        findings = []
        _walk_schema(schema, "$", provider_profile, findings)
        if provider_profile.rejects_recursive_references:
            definitions_by_name = schema.get("$defs") or schema.get("definitions") or {}
            if isinstance(definitions_by_name, dict):
                for definition_name in sorted(definitions_by_name):
                    if _definition_is_recursive(definition_name, definitions_by_name):
                        findings.append(
                            SchemaFinding(
                                provider_name=provider_profile.provider_name,
                                severity=SEVERITY_REJECTED,
                                schema_path=f"$.$defs.{definition_name}",
                                keyword_name="$ref",
                                explanation=(
                                    f"{provider_profile.display_name} rejects "
                                    f"recursive references; definition "
                                    f"'{definition_name}' refers to itself."
                                ),
                            )
                        )
        findings_by_provider[provider_name] = findings
    return SchemaAnalysisReport(findings_by_provider=findings_by_provider)
