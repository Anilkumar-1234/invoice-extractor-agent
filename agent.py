import json
import re
from datetime import datetime

def extract_amount(text, label):
    pattern = (
        rf"^[ \t]*{label}\b[ \t:=₹]*"
        r"(\d[\d,]*(?:\.\d{2})?)[ \t]*$"
    )
    match = re.search(pattern, text, re.IGNORECASE | re.MULTILINE)
    return float(match.group(1).replace(",", "")) if match else None

def extract_fields(text):
    lines = [line.strip() for line in text.splitlines() if line.strip()]
    date_match = re.search(
        r"Invoice Date:[ \t]*(\d{1,2} [A-Za-z]+ \d{4})\b",
        text,
        re.IGNORECASE
    )

    return {
        "vendor_name": lines[0] if lines else None,
        "invoice_date": (
            datetime.strptime(date_match.group(1), "%d %B %Y").date().isoformat()
            if date_match else None
        ),
        "total_amount": extract_amount(text, "Grand Total"),
        "tax_amount": extract_amount(text, "Tax")
    }

from datetime import date

def review_invoice(fields, today):
    reasons = []

    if fields["total_amount"] is None:
        reasons.append("Total amount is missing")

    invoice_date = fields["invoice_date"]
    if invoice_date and date.fromisoformat(invoice_date) > today:
        reasons.append("Invoice date is in the future")

    status = "NEEDS_HUMAN_REVIEW" if reasons else "AUTO_PROCESSED"
    return status, reasons

from io import BytesIO
from PIL import Image, UnidentifiedImageError
from fastapi import HTTPException

def read_invoice_document(content):
    if content.startswith(b"%PDF-"):
        return read_invoice_pdf(content)

    try:
        with Image.open(BytesIO(content)) as image:
            return ocr_image(image.convert("RGB"))
    except UnidentifiedImageError:
        raise HTTPException(400, "Upload a readable PDF or invoice image.")
import pymupdf
import subprocess
from PIL import Image

def read_invoice_pdf(pdf_bytes):
    pages = []

    with pymupdf.open(stream=pdf_bytes, filetype="pdf") as document:
        for page in document:
            picture = page.get_pixmap(
                dpi=300, colorspace=pymupdf.csRGB, alpha=False
            )
            image = Image.frombytes(
                "RGB", (picture.width, picture.height), picture.samples
            )
            pages.append(ocr_image(image))

    return "\n".join(pages)


def ocr_image(image):
    data = BytesIO()
    image.save(data, format="PNG")
    result = subprocess.run(
        ["tesseract", "stdin", "stdout", "-l", "eng"],
        input=data.getvalue(), capture_output=True, check=True
    )
    return result.stdout.decode()

import sqlite3
from datetime import datetime
from zoneinfo import ZoneInfo
from fastapi import FastAPI, UploadFile

from pathlib import Path
from fastapi import Depends

def processing_day():
    return datetime.now(ZoneInfo("Asia/Kolkata")).date()

def create_app(db_path="invoices.db"):
    with sqlite3.connect(db_path) as db:
        db.executescript(Path(__file__).with_name("schema.sql").read_text())
    app = FastAPI(title="Invoice Extractor Agent")

    @app.post("/invoices/upload")
    async def upload_invoice(file: UploadFile, today: date = Depends(processing_day)):
        content = await file.read()
        fields = extract_fields(read_invoice_document(content))

        status, reasons = review_invoice(fields, today)

        with sqlite3.connect(db_path) as db:
            row = db.execute("""
                INSERT INTO invoices (
                    filename, vendor_name, invoice_date, total_amount,
                    tax_amount, initial_status, review_reason
                ) VALUES (?, ?, ?, ?, ?, ?, ?)
            """, (
                file.filename, fields["vendor_name"], fields["invoice_date"],
                fields["total_amount"], fields["tax_amount"],
                status, " | ".join(reasons)
            ))
            invoice_id = row.lastrowid

        return {"id": invoice_id, **fields, "status": status, "reasons": reasons}

    return app
