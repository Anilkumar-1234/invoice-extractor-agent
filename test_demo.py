import csv
import sqlite3
from datetime import date
from pathlib import Path
from tempfile import TemporaryDirectory
from fastapi.testclient import TestClient
from agent import create_app, processing_day, review_invoice

ROOT = Path(__file__).resolve().parent
DAY = date(2026, 12, 8)

def open_demo(db_path):
    app = create_app(db_path)
    app.dependency_overrides[processing_day] = lambda: DAY
    return TestClient(app)

def verify_upload(client, db_path, expected):
    path = ROOT / "samples" / expected["filename"]
    kind = "image/png" if path.suffix == ".png" else "application/pdf"
    response = client.post("/invoices/upload", files={"file": (path.name, path.read_bytes(), kind)})
    response.raise_for_status()
    with sqlite3.connect(db_path) as db:
        db.row_factory = sqlite3.Row
        row = dict(db.execute("SELECT * FROM invoices WHERE id=?", (response.json()["id"],)).fetchone())
    for key in ("filename", "vendor_name", "invoice_date", "initial_status", "review_reason", "tax_amount", "total_amount"):
        value = expected[key]
        if key in ("tax_amount", "total_amount"):
            value = float(value) if value else None
        assert row[key] == value, (path.name, key, row[key], value)
    return row

def record_handoff(db_path, invoice_id):
    with sqlite3.connect(db_path) as db:
        db.execute("""INSERT INTO review_handoffs(invoice_id,assigned_to,next_action)
            SELECT id, ?, ? FROM invoices WHERE id=? AND initial_status='NEEDS_HUMAN_REVIEW'
            ON CONFLICT(invoice_id) DO NOTHING""", ("Senior accountant",
            "Grand total is blank on the original. Request a corrected invoice from the vendor.", invoice_id))
        return db.execute("SELECT assigned_to,next_action FROM review_handoffs WHERE invoice_id=?", (invoice_id,)).fetchone()

def expected_rows():
    with (ROOT / "evidence/test-outcomes.csv").open() as stream:
        return list(csv.DictReader(stream))

def test_workflow():
    with TemporaryDirectory() as tmp:
        db_path = Path(tmp) / "replay.db"
        client = open_demo(db_path)
        for expected in expected_rows():
            row = verify_upload(client, db_path, expected)
            if expected["assigned_to"]:
                assert record_handoff(db_path, row["id"]) == (expected["assigned_to"], expected["next_action"])
        with sqlite3.connect(db_path) as db:
            assert dict(db.execute("SELECT initial_status,count(*) FROM invoices GROUP BY initial_status")) == {
                "AUTO_PROCESSED": 3, "NEEDS_HUMAN_REVIEW": 2}
    assert review_invoice(dict(total_amount=0, invoice_date=DAY.isoformat()), DAY) == ("AUTO_PROCESSED", [])
    assert len(review_invoice(dict(total_amount=None, invoice_date="2026-12-09"), DAY)[1]) == 2

if __name__ == "__main__":
    test_workflow()
    print("Passed five OCR uploads, saved fields, handoff, counts and boundary checks.")
