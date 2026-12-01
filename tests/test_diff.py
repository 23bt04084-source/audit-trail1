import pytest
from audittrail import diff_records, ChangeType
from audittrail.errors import InvalidRecordError


def test_no_changes():
    assert diff_records({"a": 1}, {"a": 1}) == []

def test_changed_added_removed():
    changes = {c.path: c.type for c in diff_records({"a": 1, "b": 2}, {"a": 9, "c": 3})}
    assert changes == {"a": ChangeType.CHANGED, "b": ChangeType.REMOVED, "c": ChangeType.ADDED}

def test_nested_paths():
    changes = diff_records({"address": {"city": "A"}}, {"address": {"city": "B"}})
    assert changes[0].path == "address.city"

def test_type_change_detected():
    assert len(diff_records({"x": 1}, {"x": True})) == 1

def test_none_vs_missing_differ():
    assert diff_records({"x": None}, {})[0].type == ChangeType.REMOVED

def test_invalid_input():
    with pytest.raises(InvalidRecordError):
        diff_records(None, {})