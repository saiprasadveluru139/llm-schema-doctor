from llm_schema_doctor import analyze_schema


def test_clean_schema_has_no_problems():
    schema = {
        "type": "object",
        "properties": {"name": {"type": "string"}},
        "required": ["name"],
        "additionalProperties": False,
    }
    report = analyze_schema(schema, ["openai", "anthropic", "gemini"])
    assert not report.has_problems


def test_openai_rejects_bounds_and_missing_required():
    schema = {
        "type": "object",
        "properties": {
            "score": {"type": "number", "minimum": 0},
            "name": {"type": "string", "minLength": 2},
        },
        "required": ["score"],
    }
    findings = analyze_schema(schema, ["openai"]).findings_by_provider["openai"]
    keywords = {finding.keyword_name for finding in findings}
    assert "minimum" in keywords
    assert "minLength" in keywords
    assert "required" in keywords
    assert "additionalProperties" in keywords
    assert all(finding.severity == "rejected" for finding in findings)


def test_gemini_silently_drops_bounds_instead_of_rejecting():
    schema = {"type": "string", "minLength": 3, "maxLength": 9}
    findings = analyze_schema(schema, ["gemini"]).findings_by_provider["gemini"]
    assert len(findings) == 2
    assert all(finding.severity == "silently_dropped" for finding in findings)


def test_anthropic_rejects_recursive_reference():
    schema = {
        "type": "object",
        "properties": {"node": {"$ref": "#/$defs/Node"}},
        "$defs": {
            "Node": {
                "type": "object",
                "properties": {"child": {"$ref": "#/$defs/Node"}},
            }
        },
    }
    findings = analyze_schema(schema, ["anthropic"]).findings_by_provider["anthropic"]
    assert any(finding.keyword_name == "$ref" for finding in findings)
    # OpenAI profile does not reject recursion in this version.
    openai_findings = analyze_schema(schema, ["openai"]).findings_by_provider["openai"]
    assert not any(finding.keyword_name == "$ref" for finding in openai_findings)


def test_non_recursive_reference_is_not_flagged_for_anthropic():
    schema = {
        "type": "object",
        "properties": {"leaf": {"$ref": "#/$defs/Leaf"}},
        "$defs": {"Leaf": {"type": "string"}},
    }
    findings = analyze_schema(schema, ["anthropic"]).findings_by_provider["anthropic"]
    assert not any(finding.keyword_name == "$ref" for finding in findings)


def test_nested_schema_path_is_reported():
    schema = {
        "type": "object",
        "properties": {"inner": {"type": "object", "properties": {"count": {"type": "integer", "maximum": 5}}}},
        "required": ["inner"],
        "additionalProperties": False,
    }
    findings = analyze_schema(schema, ["anthropic"]).findings_by_provider["anthropic"]
    assert any("inner" in finding.schema_path and finding.keyword_name == "maximum" for finding in findings)


def test_unknown_provider_is_a_setup_error():
    try:
        analyze_schema({"type": "string"}, ["unknown-provider"])
    except ValueError as error:
        assert "Unknown provider" in str(error)
    else:
        raise AssertionError("expected ValueError")


def test_empty_provider_selection_is_a_setup_error():
    # An empty selection used to return a clean-looking report that had
    # checked nothing at all.
    try:
        analyze_schema({"type": "string"}, [])
    except ValueError as error:
        assert "At least one provider" in str(error)
    else:
        raise AssertionError("expected ValueError")


def test_repeated_provider_is_a_setup_error():
    # A repeated name (e.g. "openai,openai" typed for "openai,anthropic")
    # used to collapse silently, so the intended provider was never checked.
    try:
        analyze_schema({"type": "string"}, ["openai", "openai"])
    except ValueError as error:
        assert "openai" in str(error)
    else:
        raise AssertionError("expected ValueError")


def test_provider_names_as_a_single_string_is_a_setup_error():
    try:
        analyze_schema({"type": "string"}, "openai")
    except ValueError as error:
        assert "list" in str(error)
    else:
        raise AssertionError("expected ValueError")
