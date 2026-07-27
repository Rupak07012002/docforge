import pytest

from app.agents.json_utils import parse_json_response


def test_parses_plain_json():
    assert parse_json_response('{"a": 1}') == {"a": 1}


def test_strips_markdown_code_fence():
    text = '```json\n{"a": 1}\n```'
    assert parse_json_response(text) == {"a": 1}


def test_strips_bare_code_fence():
    text = '```\n{"a": 1}\n```'
    assert parse_json_response(text) == {"a": 1}


def test_raises_value_error_on_garbage():
    with pytest.raises(ValueError):
        parse_json_response("not json at all")
