"""Small web server that exposes the audittrail library to a browser page."""
import copy
import json
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse

from audittrail import AuditLog, FieldChange, Translator
from audittrail.chain import AuditEntry
from audittrail.errors import AuditTrailError
from audittrail.i18n import DEFAULT_LOCALE

HOST, PORT = "127.0.0.1", 8000
STATIC_DIR = (Path(__file__).parent / "static").resolve()
DATA_FILE = (Path(__file__).parent / "data" / "demo_state.json").resolve()
RECORD_ID = "prop-101"
INITIAL_RECORD = {
    "price": 5000000,
    "status": "available",
    "address": {"city": "Vadodara"},
    "owner": {"name": "Ravi Patel"},
}
CONTENT_TYPES = {
    ".html": "text/html; charset=utf-8",
    ".json": "application/json; charset=utf-8",
    ".css": "text/css; charset=utf-8",
    ".js": "text/javascript; charset=utf-8",
}


class RequestError(Exception):
    """Bad request from the browser. Carries a code, never user-facing text."""

    def __init__(self, code: str):
        super().__init__(code)
        self.code = code

def read_index(body: dict) -> int:
    try:
        return int(body["index"])
    except (KeyError, TypeError, ValueError):
        raise RequestError("invalid_request")

class DemoState:
    """Holds one demo property record and its audit log, saved to a JSON file."""

    def __init__(self, data_file: Path):
        self.data_file = data_file
        if not self._load():
            self.reset()

    def reset(self):
        self.record = copy.deepcopy(INITIAL_RECORD)
        self.log = AuditLog()
        self.log.append(RECORD_ID, {}, copy.deepcopy(self.record), actor="system")
        self._save()

    def _save(self):
        self.data_file.parent.mkdir(parents=True, exist_ok=True)
        payload = {"record": self.record, "log": json.loads(self.log.to_json())}
        temp_file = self.data_file.with_suffix(".tmp")
        temp_file.write_text(
            json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8"
        )
        temp_file.replace(self.data_file)

    def _load(self) -> bool:
        """Load saved state. Returns False if there is no usable file."""
        if not self.data_file.is_file():
            return False
        try:
            payload = json.loads(self.data_file.read_text(encoding="utf-8"))
            self.record = payload["record"]
            self.log = AuditLog(
                [AuditEntry.from_dict(row) for row in payload["log"]]
            )
            return True
        except (OSError, ValueError, KeyError, TypeError):
            return False

    def update(self, form: dict) -> bool:
        """Apply form values. Returns False when nothing changed."""
        try:
            price = int(form["price"])
        except (KeyError, TypeError, ValueError):
            raise RequestError("invalid_price")
        new_record = {
            "price": price,
            "status": str(form.get("status", "")).strip(),
            "address": {"city": str(form.get("city", "")).strip()},
            "owner": {"name": str(form.get("owner_name", "")).strip()},
        }
        actor = str(form.get("actor", "")).strip()
        entry = self.log.append(RECORD_ID, self.record, new_record, actor)
        if entry is None:
            return False
        self.record = new_record
        self._save()
        return True

    def tamper(self, index: int):
        """Simulate an attacker editing one old entry without fixing its hash."""
        rows = copy.deepcopy([e.to_dict() for e in self.log.entries])
        if not 0 <= index < len(rows):
            raise RequestError("invalid_request")
        rows[index]["changes"][0]["new"] = "TAMPERED"
        self.log = AuditLog([AuditEntry.from_dict(r) for r in rows])
        self._save()


STATE = DemoState(DATA_FILE)
LOCK = threading.Lock()


def build_state(locale: str, changed: bool = True) -> dict:
    translator = Translator(locale)
    entries = [
        {
            "index": e.index,
            "actor": e.actor,
            "timestamp": e.timestamp,
            "hash": e.hash,
            "messages": [
                translator.describe_change(FieldChange.from_dict(c)) for c in e.changes
            ],
        }
        for e in STATE.log.entries
    ]
    result = STATE.log.verify()
    return {
        "record": STATE.record,
        "entries": entries,
        "head_hash": STATE.log.head_hash,
        "changed": changed,
        "verification": {
            "valid": result.valid,
            "message": translator.describe_verification(result),
        },
    }


class Handler(BaseHTTPRequestHandler):
    def _send_bytes(self, status: int, content_type: str, body: bytes):
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def _send_json(self, payload: dict, status: int = 200):
        body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        self._send_bytes(status, CONTENT_TYPES[".json"], body)

    def _read_json_body(self) -> dict:
        length = int(self.headers.get("Content-Length") or 0)
        raw = self.rfile.read(length) if length else b"{}"
        try:
            data = json.loads(raw)
        except json.JSONDecodeError:
            raise RequestError("invalid_request")
        if not isinstance(data, dict):
            raise RequestError("invalid_request")
        return data

    def _serve_static(self, url_path: str):
        relative = "index.html" if url_path in ("", "/") else url_path.lstrip("/")
        target = (STATIC_DIR / relative).resolve()
        if STATIC_DIR not in target.parents or not target.is_file():
            self._send_json({"code": "not_found"}, 404)
            return
        content_type = CONTENT_TYPES.get(target.suffix, "application/octet-stream")
        self._send_bytes(200, content_type, target.read_bytes())

    def _handle_api(self, path: str, locale: str, body_reader):
        try:
            with LOCK:
                changed = True
                if path == "/api/update":
                    changed = STATE.update(body_reader())
                elif path == "/api/tamper":
                    STATE.tamper(read_index(body_reader()))
                elif path == "/api/reset":
                    STATE.reset()
                elif path != "/api/state":
                    raise RequestError("not_found")
                payload = build_state(locale, changed)
            self._send_json(payload)
        except (RequestError, AuditTrailError) as error:
            self._send_json({"code": error.code}, 400)

    def do_GET(self):
        parsed = urlparse(self.path)
        if parsed.path.startswith("/api/"):
            locale = parse_qs(parsed.query).get("locale", [DEFAULT_LOCALE])[0]
            self._handle_api(parsed.path, locale, self._read_json_body)
        else:
            self._serve_static(parsed.path)

    def do_POST(self):
        parsed = urlparse(self.path)
        locale = parse_qs(parsed.query).get("locale", [DEFAULT_LOCALE])[0]
        self._handle_api(parsed.path, locale, self._read_json_body)


def main():
    server = ThreadingHTTPServer((HOST, PORT), Handler)
    print(f"Running on http://{HOST}:{PORT}  (press Ctrl+C to stop)")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()


if __name__ == "__main__":
    main()