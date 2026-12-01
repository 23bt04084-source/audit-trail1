import json
from functools import lru_cache
from pathlib import Path

from .diff import ChangeType
from .errors import MissingTranslationError, UnsupportedLocaleError

SUPPORTED_LOCALES = ("en", "hi", "gu")
DEFAULT_LOCALE = "en"
_LOCALE_DIR = Path(__file__).parent / "locales"


@lru_cache(maxsize=None)
def _load(locale: str) -> dict:
    with open(_LOCALE_DIR / f"{locale}.json", encoding="utf-8") as fh:
        return json.load(fh)


class Translator:
    def __init__(self, locale: str = DEFAULT_LOCALE):
        if locale not in SUPPORTED_LOCALES:
            raise UnsupportedLocaleError(locale)
        self.locale = locale
        self._messages = _load(locale)
        self._fallback = _load(DEFAULT_LOCALE)

    def t(self, key: str, **params) -> str:
        template = self._messages.get(key) or self._fallback.get(key)
        if template is None:
            raise MissingTranslationError(key)
        try:
            return template.format(**params)
        except KeyError as exc:
            raise MissingTranslationError(f"{key}: missing param {exc}") from exc

    def field_label(self, path: str) -> str:
        key = f"field.{path}"
        return self._messages.get(key) or self._fallback.get(key) or path

    def describe_change(self, change) -> str:
        return self.t(
            f"change.{ChangeType(change.type).value}",
            field=self.field_label(change.path), old=change.old, new=change.new,
        )

    def describe_verification(self, result) -> str:
        if result.valid:
            return self.t("verify.ok", count=result.checked_count)
        return "\n".join(self.t(f"verify.{i.code.value}", index=i.index) for i in result.issues)