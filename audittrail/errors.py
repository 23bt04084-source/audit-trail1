class AuditTrailError(Exception):
    """Base error. Carries a machine-readable code, never user-facing text."""
    code = "audit_error"

    def __init__(self, detail: str = ""):
        super().__init__(f"{self.code}: {detail}" if detail else self.code)
        self.detail = detail

class InvalidRecordError(AuditTrailError):
    code = "invalid_record"

class InvalidEntryError(AuditTrailError):
    code = "invalid_entry"

class SerializationError(AuditTrailError):
    code = "serialization_failed"

class UnsupportedLocaleError(AuditTrailError):
    code = "unsupported_locale"

class MissingTranslationError(AuditTrailError):
    code = "missing_translation"