"""Stand-in Pydantic models for the helper tests.

These classes expose exactly the methods Pydantic models expose —
``model_json_schema()`` (v2) and ``schema()`` (v1) — returning fixed
schema dictionaries, so the tests exercise the helpers' contract
without requiring Pydantic to be installed. A separate test uses the
real Pydantic package when it happens to be available.
"""


class FakePydanticVersionTwoModel:
    @classmethod
    def model_json_schema(cls):
        return {
            "type": "object",
            "properties": {
                "summary": {"type": "string", "minLength": 10},
                "score": {"type": "number", "minimum": 0},
            },
            "required": ["summary"],
        }


class FakePydanticVersionOneModel:
    @classmethod
    def schema(cls):
        return {
            "type": "object",
            "properties": {"name": {"type": "string", "maxLength": 5}},
            "required": ["name"],
        }


class NotAModel:
    pass
