import hashlib
import json
from dataclasses import dataclass, field
from datetime import datetime, timezone
from enum import Enum

from .diff import FieldChange, diff_records
from .errors import InvalidEntryError, SerializationError

GENESIS_HASH = "0" * 64


class IssueCode(str, Enum):
    HASH_MISMATCH = "hash_mismatch"
    BROKEN_LINK = "broken_link"
    INDEX_GAP = "index_gap"


@dataclass(frozen=True)
class Issue:
    code: IssueCode
    index: int


@dataclass
class VerificationResult:
    checked_count: int
    issues: list = field(default_factory=list)

    @property
    def valid(self) -> bool:
        return not self.issues


@dataclass(frozen=True)
class AuditEntry:
    index: int
    record_id: str
    actor: str
    timestamp: str
    changes: list          # list of FieldChange dicts
    prev_hash: str
    hash: str

    def to_dict(self) -> dict:
        return dict(self.__dict__)

    @staticmethod
    def from_dict(data: dict) -> "AuditEntry":
        return AuditEntry(**data)


def canonical_json(obj) -> str:
    try:
        return json.dumps(obj, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
    except (TypeError, ValueError) as exc:
        raise SerializationError(str(exc)) from exc


def compute_hash(index, record_id, actor, timestamp, changes, prev_hash) -> str:
    payload = {
        "index": index, "record_id": record_id, "actor": actor,
        "timestamp": timestamp, "changes": changes, "prev_hash": prev_hash,
    }
    return hashlib.sha256(canonical_json(payload).encode("utf-8")).hexdigest()


def verify_entries(entries: list) -> VerificationResult:
    issues, prev = [], GENESIS_HASH
    for position, e in enumerate(entries):
        if e.index != position:
            issues.append(Issue(IssueCode.INDEX_GAP, e.index))
        if e.prev_hash != prev:
            issues.append(Issue(IssueCode.BROKEN_LINK, e.index))
        expected = compute_hash(e.index, e.record_id, e.actor, e.timestamp, e.changes, e.prev_hash)
        if expected != e.hash:
            issues.append(Issue(IssueCode.HASH_MISMATCH, e.index))
        prev = e.hash
    return VerificationResult(checked_count=len(entries), issues=issues)


class AuditLog:
    """Append-only, hash-chained log of field-level changes for any record."""

    def __init__(self, entries: list | None = None):
        self._entries: list[AuditEntry] = list(entries or [])

    @property
    def entries(self) -> list:
        return list(self._entries)

    @property
    def head_hash(self) -> str:
        return self._entries[-1].hash if self._entries else GENESIS_HASH

    def append(self, record_id: str, old: dict, new: dict, actor: str, timestamp: str | None = None):
        if not record_id or not actor:
            raise InvalidEntryError("record_id and actor are required")
        changes = diff_records(old, new)
        if not changes:
            return None
        change_dicts = [c.to_dict() for c in changes]
        ts = timestamp or datetime.now(timezone.utc).isoformat()
        index, prev = len(self._entries), self.head_hash
        entry = AuditEntry(index, record_id, actor, ts, change_dicts, prev,
                           compute_hash(index, record_id, actor, ts, change_dicts, prev))
        self._entries.append(entry)
        return entry

    def history(self, record_id: str) -> list:
        return [e for e in self._entries if e.record_id == record_id]

    def verify(self) -> VerificationResult:
        return verify_entries(self._entries)

    def to_json(self) -> str:
        return canonical_json([e.to_dict() for e in self._entries])

    @staticmethod
    def from_json(text: str) -> "AuditLog":
        return AuditLog([AuditEntry.from_dict(d) for d in json.loads(text)])