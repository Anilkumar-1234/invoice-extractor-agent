# Invoice Extractor Agent

A junior accountant uploads a PDF or PNG. The FastAPI endpoint extracts the vendor, invoice date, total and tax, writes a SQLite row and returns its ID and review reasons. A blank total or a future invoice date sends the invoice to a person.

## Engineering & AI Log

| Entry | Evidence |
|---|---|
| Tools used | Google Colab and Python for the original build. FastAPI and TestClient/httpx for uploads. PyMuPDF and Pillow for page rendering and images. Tesseract via pytesseract for the original OCR. The packaged replay calls the same Tesseract engine directly. SQLite stores outcomes and handoffs. Pandas displayed the original queue and exported the CSV. ChatGPT helped draft and test the workflow. |
| AI contributions | AI drafted the upload route, amount/date extraction patterns, two review checks, SQLite inserts, mock documents, SQL queries and assertions. AI later reorganized the notebook, built the replay test, and drafted the Pilot Pack and demo script from the supplied evidence. |
| Design decision | The candidate chose Python and Colab because of greater familiarity with Python than Java. Spring Boot was the alternative considered. SQLite provided the required SQL store within one notebook runtime. A separate handoff table links staff action to an invoice ID and keeps the initial outcome available for counting. |
| Hardest documented bug | The original upload failed before OCR with a KeyError. The failing input, discarded code, fix and verification are below. During packaging, a second issue surfaced: the exported cell order referenced invoice_text and read_invoice_document before their definitions. The standalone notebook initializes the helpers before the first upload. |

### Rejected AI-generated code

```python
filename = "01-clean.pdf"
invoice_bytes = uploaded[filename]
```

Colab supplied the key `samples_01-clean.pdf`. The lookup raised `KeyError: '01-clean.pdf'`. The candidate selected the actual PDF key from the upload mapping and reran the request. SQL row 1 kept that filename and saved 1180 total and 180 tax. The packaged test uses the recorded filename and checks both amounts and the filename on readback.

## Run in Colab

Upload Invoice_Extractor_Agent.ipynb to Colab. Run from top to bottom. Its setup unpacks the same five bundled samples and source files into a temporary folder. The first replay setup creates a fresh database. Use the named cells to run individual uploads, inspect the original, record a handoff and show counts. Restart from the replay setup for a new demo.

## Run as a service or test locally

Use Python 3.10+ with Tesseract OCR and English language data installed. From the extracted repository folder:

```sh
python -m pip install -r requirements.txt
python test_demo.py
python -m uvicorn agent:create_app --factory
```

Open http://127.0.0.1:8000/docs and select POST /invoices/upload. Choose a file from samples. The live service uses today's date in Asia/Kolkata and writes invoices.db in the working folder. The repeatable replay sets the processing day to 8 December 2026, the date of the recorded run. On or after 9 December the dated fixture no longer triggers the future-date rule in live mode.

## Recorded outcomes

| SQL ID | Input | Total | Tax | Result |
|---|---|---:|---:|---|
| 1 | samples_01-clean.pdf | 1180 | 180 | Auto-processed |
| 2 | 04-missing-total.pdf | NULL | 180 | Review. Senior accountant assigned to request corrected copy. |
| 3 | 05-future-date.pdf | 1180 | 180 | Review. Date falls after the processing day. |
| 4 | 02-messy-layout.pdf | 2360 | 360 | Auto-processed |
| 5 | 03-scanned.png | 590 | 90 | Auto-processed |

Five uploads = three automatic + two reviewed. No inputs were corrected, merged or rejected in this run. One internal handoff was recorded. Vendor confirmation remains pending. The original database and CSV are in evidence/. The schema is in schema.sql. See Pilot-Pack.pdf and Demo-Script.md for the pilot and walkthrough.

## Scope

These mock layouts put the vendor on the first nonblank line, use English dates, and label the grand total and tax. OCR quality and different invoice wording can affect extraction. The five fixtures demonstrate the rules. Pilot accuracy and review rates require an independently checked, representative batch.
