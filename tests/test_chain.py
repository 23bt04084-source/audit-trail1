import pytest
from audittrail import AuditLog, GENESIS_HASH
from audittrail.chain import AuditEntry, IssueCode
from audittrail.errors import InvalidEntryError, SerializationError


def make_log():
    log = AuditLog()
    log.append("p1", {}, {"price": 100}, "alice", timestamp="2026-01-01T00:00:00+00:00")
    log.append("p1", {"price": 100}, {"price": 120}, "bob", timestamp="2026-01-02T00:00:00+00:00")
    log.append("p1", {"price": 120}, {"price": 150}, "carol", timestamp="2026-01-03T00:00:00+00:00")
    return log

def reload_tampered(log, mutate):
    rows = [e.to_dict() for e in log.entries]
    mutate(rows)
    return AuditLog([AuditEntry.from_dict(r) for r in rows])

def test_first_entry_links_to_genesis():
    assert make_log().entries[0].prev_hash == GENESIS_HASH

def test_valid_chain():
    assert make_log().verify().valid

def test_no_change_creates_no_entry():
    log = AuditLog()
    assert log.append("p1", {"a": 1}, {"a": 1}, "alice") is None
    assert log.entries == []

def test_modified_content_detected():
    def mutate(rows): rows[1]["changes"][0]["new"] = 1
    result = reload_tampered(make_log(), mutate).verify()
    assert not result.valid
    assert any(i.code == IssueCode.HASH_MISMATCH and i.index == 1 for i in result.issues)

def test_deleted_middle_entry_detected():
    result = reload_tampered(make_log(), lambda rows: rows.pop(1)).verify()
    assert not result.valid

def test_reordered_entries_detected():
    def mutate(rows): rows[0], rows[1] = rows[1], rows[0]
    assert not reload_tampered(make_log(), mutate).verify().valid

def test_json_roundtrip_still_valid():
    log = make_log()
    assert AuditLog.from_json(log.to_json()).verify().valid

def test_history_filters_by_record():
    log = make_log()
    log.append("p2", {}, {"price": 1}, "dave")
    assert len(log.history("p2")) == 1

def test_requires_actor():
    with pytest.raises(InvalidEntryError):
        AuditLog().append("p1", {}, {"a": 1}, actor="")

def test_unserializable_value_rejected():
    with pytest.raises(SerializationError):
        AuditLog().append("p1", {}, {"a": object()}, "alice")