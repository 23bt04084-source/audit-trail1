from audittrail import AuditLog, Translator

log = AuditLog()
listing = {"price": 5000000, "status": "available", "address": {"city": "Vadodara"}}

log.append("prop-101", {}, listing, actor="agent_ravi")
updated = {**listing, "price": 4800000, "status": "sold"}
log.append("prop-101", listing, updated, actor="agent_meera")

for locale in ("en", "hi", "gu"):
    tr = Translator(locale)
    print(f"--- {locale} ---")
    for entry in log.history("prop-101"):
        for change in entry.changes:
            from audittrail import FieldChange
            print(tr.describe_change(FieldChange.from_dict(change)))
    print(tr.describe_verification(log.verify()))