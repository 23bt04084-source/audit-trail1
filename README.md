# Audit Trail Library

A small Python library for a property rental and resale agency. It records
**field-level changes** on any record and uses a **SHA-256 hash chain** to
detect if the history was tampered with. All messages support
**English, Hindi and Gujarati**.

## Features
- Field-level diff (added / removed / changed, nested fields supported)
- Append-only audit log with hash chain
- Tamper detection (modified, deleted or reordered entries)
- Localisation: no hard-coded user-facing strings (`en`, `hi`, `gu`)
- Automated tests with pytest

## Setup (Windows)
Requires Python 3.10+.

```powershell
git clone https://github.com/<23bt04084-source>/audit-trail1.git
cd audit-trail1
python -m venv .venv
.venv\Scripts\activate
python -m pip install pytest
```

On Mac/Linux, activate with `source .venv/bin/activate`.

## Run the tests
```powershell
python -m pytest -v
```

## Run the example
```powershell
python -m examples.property_example
```
This records changes to a property listing and prints the history and
verification result in English, Hindi and Gujarati.

## Web demo (runs locally)
A small browser page that uses the library: edit a property, view the history
in English/Hindi/Gujarati, and simulate tampering to see the hash chain detect it.

```powershell
python -m webapp.server
```

Then open `http://127.0.0.1:8000` in your browser. This address only works on
your own computer while the server is running, so it is not a public link.

**History intact:**

![Web demo: history intact](docs/web-demo-valid.png)

**Tampering detected:**

![Web demo: tampering detected](docs/web-demo-tampered.png)

## Usage
```python
from audittrail import AuditLog, Translator, FieldChange

log = AuditLog()
old = {"price": 5000000, "status": "available"}
new = {"price": 4800000, "status": "sold"}

log.append("prop-101", old, new, actor="agent_meera")

tr = Translator("gu")   # "en", "hi" or "gu"
for entry in log.history("prop-101"):
    for change in entry.changes:
        print(tr.describe_change(FieldChange.from_dict(change)))

print(tr.describe_verification(log.verify()))
```

## Project structure
```
audittrail/      library code (diff, chain, i18n, errors)
audittrail/locales/   en.json, hi.json, gu.json
examples/        example integration for property listings
tests/           pytest tests
docs/DESIGN.md   design note
```

## Adding a new language
1. Copy `audittrail/locales/en.json` to `xx.json` and translate the values.
2. Add `"xx"` to `SUPPORTED_LOCALES` in `audittrail/i18n.py`.
3. Run the tests. One of them checks that all locale files have the same keys.

## Limitations
- If someone deletes the **last** entries, the chain still looks valid. Store
  `log.head_hash` somewhere external to detect this.
- If someone changes an entry and recomputes every later hash, it can only be
  caught by comparing with that external `head_hash`.

See [docs/DESIGN.md](docs/DESIGN.md) for the full design note.

## Test report
![Test report](docs/test-report.png)