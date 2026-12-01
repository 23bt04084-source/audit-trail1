from dataclasses import dataclass
from enum import Enum
from typing import Any

from .errors import InvalidRecordError


class ChangeType(str, Enum):
    ADDED = "added"
    REMOVED = "removed"
    CHANGED = "changed"


@dataclass(frozen=True)
class FieldChange:
    path: str
    type: ChangeType
    old: Any = None
    new: Any = None

    def to_dict(self) -> dict:
        return {"path": self.path, "type": self.type.value, "old": self.old, "new": self.new}

    @staticmethod
    def from_dict(data: dict) -> "FieldChange":
        return FieldChange(data["path"], ChangeType(data["type"]), data["old"], data["new"])


def _flatten(data: dict, prefix: str = "") -> dict:
    flat = {}
    for key, value in data.items():
        path = f"{prefix}.{key}" if prefix else str(key)
        if isinstance(value, dict) and value:
            flat.update(_flatten(value, path))
        else:
            flat[path] = value
    return flat


def _differs(a, b) -> bool:
    # type check so that 1 vs True vs 1.0 are treated as changes
    return a != b or type(a) is not type(b)


def diff_records(old: dict, new: dict) -> list[FieldChange]:
    """Return field-level changes between two records (sorted by path)."""
    if not isinstance(old, dict) or not isinstance(new, dict):
        raise InvalidRecordError("records must be dicts")
    before, after = _flatten(old), _flatten(new)
    changes = []
    for path in sorted(before.keys() | after.keys()):
        if path not in before:
            changes.append(FieldChange(path, ChangeType.ADDED, None, after[path]))
        elif path not in after:
            changes.append(FieldChange(path, ChangeType.REMOVED, before[path], None))
        elif _differs(before[path], after[path]):
            changes.append(FieldChange(path, ChangeType.CHANGED, before[path], after[path]))
    return changes