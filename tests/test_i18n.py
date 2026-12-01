import json
import pytest
from audittrail import AuditLog, Translator
from audittrail.errors import UnsupportedLocaleError, MissingTranslationError
from audittrail.i18n import SUPPORTED_LOCALES, _LOCALE_DIR


def test_all_locales_have_same_keys():
    keys = {loc: set(json.load(open(_LOCALE_DIR / f"{loc}.json", encoding="utf-8")))
            for loc in SUPPORTED_LOCALES}
    assert keys["hi"] == keys["en"] and keys["gu"] == keys["en"]

@pytest.mark.parametrize("locale", SUPPORTED_LOCALES)
def test_every_locale_renders_changes_and_verification(locale):
    log = AuditLog()
    log.append("p1", {"price": 1}, {"price": 2}, "alice")
    tr = Translator(locale)
    assert tr.describe_change(
        __import__("audittrail").FieldChange.from_dict(log.entries[0].changes[0])
    )
    assert tr.describe_verification(log.verify())

def test_hindi_output_is_hindi():
    assert "इतिहास" in Translator("hi").t("verify.ok", count=1)

def test_unsupported_locale():
    with pytest.raises(UnsupportedLocaleError):
        Translator("fr")

def test_missing_key():
    with pytest.raises(MissingTranslationError):
        Translator("en").t("does.not.exist")

def test_unknown_field_falls_back_to_path():
    assert Translator("hi").field_label("some.new.field") == "some.new.field"