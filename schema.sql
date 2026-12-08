CREATE TABLE invoices (
            id INTEGER PRIMARY KEY,
            filename TEXT NOT NULL,
            vendor_name TEXT,
            invoice_date TEXT,
            total_amount NUMERIC,
            tax_amount NUMERIC,
            initial_status TEXT NOT NULL,
            review_reason TEXT NOT NULL
        );

CREATE TABLE review_handoffs (
            invoice_id INTEGER PRIMARY KEY REFERENCES invoices(id),
            assigned_to TEXT NOT NULL,
            next_action TEXT NOT NULL,
            recorded_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
        );
