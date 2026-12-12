# Chandan Panda — AI & Automation for Accounts, Audit, Tax & Finance

![Chandan Panda, finance automation portfolio](og.png)

**CA Final student** who builds automation for the accounts and audit work most teams
still do by hand... and runs it on the live books, every day.

🔗 **Live showcase:** https://chandanpanda615-lab.github.io/projects/
🧪 **Try it yourself:** https://chandanpanda615-lab.github.io/projects/proof.html — run the booking gates and the FIFO knock-off on made-up invoices
⚖️ **GST demo:** https://chandanpanda615-lab.github.io/projects/gst.html — match a sales register against the e-invoice portal, same rules as the Python tool
💻 **The code:** https://github.com/chandanpanda615-lab/automation — cleaned of client data
📄 **Resume (PDF):** https://chandanpanda615-lab.github.io/projects/pdf/Chandan_Kumar_Panda_Resume.pdf

The thread across everything: **domain expertise turned into software.** Not generic
scripts — audit methodology, ICAI standards, and tax law encoded into tools that hold
up against messy, real-world data. Everything below is built and in real use unless
marked *in progress*.

> **On confidentiality:** Several tools were built for live audit engagements.
> Descriptions are deliberately generic — no client names, data, or proprietary code.

---

## 📑 Case studies (1 page each, with PDF)

| # | Case | Problem | Result | Read |
|---|---|---|---|---|
| 1 | **6 months of books, cleaned up in 30 days** | Health-scan startup, Apr–Sep books in Zoho Books, no handover | ₹4.5 Cr revenue moved to the scan month; 412 missing bank payments posted; bank reconciliation difference 0 | [Page](https://chandanpanda615-lab.github.io/projects/case-cleanup.html) · [PDF](https://chandanpanda615-lab.github.io/projects/pdf/Chandan_Panda_Case_1_Book_Cleanup.pdf) |
| 2 | **IFC testing, end to end** | ₹550+ Cr manufacturer, 8 processes, full cycle from process notes to report draft | ₹5.95 Cr revenue difference found between the Q1 lender report and the trial balance | [Page](https://chandanpanda615-lab.github.io/projects/case-ifc.html) · [PDF](https://chandanpanda615-lab.github.io/projects/pdf/Chandan_Panda_Case_2_IFC_Testing.pdf) |
| 3 | **Purchase bill booking into NetSuite** | ₹1,800+ Cr distributor, 10+ brands, 50+ hubs; by hand, 50 bills took 8–10 hours | ~150 bills a day in about 2 hours; 34 unbooked bills found (₹95.8 lakh) | [Page](https://chandanpanda615-lab.github.io/projects/case-bills.html) · [PDF](https://chandanpanda615-lab.github.io/projects/pdf/Chandan_Panda_Case_3_Bill_Booking.pdf) |
| 4 | **OCRia-nano-1.5 CPU OCR benchmark (400 invoices)** | Evaluate a 55 MB CPU OCR pipeline vs RapidOCR on 1,603 real B2B GST invoice pages ($0 GPU) | 98.8% exact invoice nos on `≥1,200 px` scans (3x faster than RapidOCR); 150–200 DPI gate cuts ~74% of errors | [Dashboard](https://chandanpanda615-lab.github.io/projects/case-ocria.html) · [Case Study](./projects/ocria-nano-invoice-benchmark/README.md) · [Code](./projects/ocria-nano-invoice-benchmark/pipeline.py) |

## 📒 Accounting Operations (the day job)

Purchase bills, prepayments, ledgers and assets in NetSuite for a distribution business.
Brand, vendor, customer and hub names are withheld. Counts are real.

| # | System | What it does | Result | Stack |
|---|---|---|---|---|
| A1 | **Purchase Bill Booking Pipeline** | Supplier invoice PDFs to NetSuite purchase bills: tax read (free text, then Gemini under a budget cap), e-invoice QR check, all-or-nothing gates, booked ledger against double booking | Grew from **1 brand to 10+** across 50+ hubs; **~150 bills a day** in about 2 hours; first go-live batch of 130 tied to the rupee | Python · PyMuPDF · zxing-cpp · Gemini · SQLite · NetSuite |
| A2 | **Vendor Prepayment Knock-off Bot** | Applies advances to open bills oldest-first (FIFO per hub) on the NetSuite screen, dry run by default | Sep 2026: 808 prepayments, 5 brands, **808/808 reconciled**, FIFO clean on 39 vendors | Python · Playwright |
| A3 | **GRN vs NetSuite Daily Reconciliation** | Hub goods-received lists against bookings, gaps to a per-hub missing-PDF chase list | Open chase items ~79 → 10 in a week | Python · pandas |
| A4 | **Customer Ledger Builder** | Per-customer ledgers from saved searches, checked against the reco and today's NetSuite balance before sending | 3,310 balances tied, zero variance; runs for a colleague with no Python installed | Python · pandas |
| A5 | **FAR Proof, Row by Row** | Each asset addition tied to a purchase invoice, its PDF and IT register serials | 194 clean + 14 doubtful of 208, tie-out passed; 691 of 713 IT rows linked | Python · PyMuPDF · Playwright |
| A6 | **ROC Strike-off Notices to Excel** | Scanned notices read by a vision model, every CIN checked against the MCA master locally | 40,553 rows, 130 left for review; 972 pages in < 2 hrs for ~$2.60 | Python · vision LLM |

## ⭐ Selected Work

| # | Project | What it does | Impact | Stack |
|---|---|---|---|---|
| 1 | **GST Reconciliation Engine** | Three-way GSTR-1 vs 3B vs books matching over 700+ invoices/mo | 5 hrs → <30 min per client/mo | Python · pandas · openpyxl |
| 2 | **Audit Program Generator** | RCMs → Q4 program mapping 45 controls to SAP T-codes & reviewers | Replaces manual drafting | Python · JSON · Excel |
| 3 | **Vendor Master Anomaly Detection** | 28-param engine, fuzzy matching on names/banks/PANs | Catches duplicate-payment & fraud risk | Python · pandas |
| 4 | **IFC Test-of-Design Mapper** | AI maps evidence files to control objectives + drafts tests | Compresses ToD evidence phase | Python · Claude API |
| 5 | **Employee & Payroll Audit** | PF/ESIC, UAN–PAN, duplicate/bank checks | Ghost-employee fraud detection | Python · pandas · Tkinter |
| 6 | **RCM Autofill (Claude Skill)** | Encodes CEAVOP/ICAI rules; auto-fills Risk & Control Matrices | Domain logic reused every engagement | Claude Skills |
| 7 | **PT Challan Extractor** | 20-state PDF challan parsing (incl. Gujarati), payroll cross-check | Replaced 2–3 days of data entry | Python · pdfplumber |
| 8 | **CMA OMSM Dashboard** | 9-tab interactive dashboard from 14 papers | Data-eng + front-end range | Python · HTML/JS |
| 9 | **Finance Slide-Deck Builders** | 28-slide DCF & ~30-slide Ind AS 116 decks from dense PDFs | 350-page packets → decks | Python · python-pptx · OCR |
| 10 | **CA Research Assistant (RAG)** *(prototype, 70%)* | Local RAG grounding answers in statute with exact citations | Next: Ollama for client-data safety | Python · ChromaDB · embeddings |

## 🛠️ Also Built & In Use

- **Bill-Discounting JV Maker** — bank tracker → NetSuite journal import, JV numbers written back; 260 JVs reconciled one for one (Python · .exe)
- **Oracle Fusion Attachment Downloader** — invoice PDFs when the API refuses SSO (Python · Playwright)
- **Portal PDF Recovery** — late-uploaded invoice PDFs fetched from the distribution portal (Python · REST API)
- **TDS Master vs Income-tax Act 2025** — NetSuite TDS list checked row by row against the new Act (Excel · tax law)
- [**OCRia-nano-1.5 Invoice OCR Benchmark (Case Study)**](./projects/ocria-nano-invoice-benchmark/README.md) — 400-invoice (1,603-page) CPU benchmark vs RapidOCR with resolution gate, QR rescue & smart rotation (Python · LiteParse · ONNX · zxing-cpp)
- **AI Work-Journal Generator** — rough notes → structured HTML/PDF work log (Python · Gemini)
- **Smart Prompt Builder (RTDCFF Skill)** — enforces structured prompting (Claude Skills)
- **Leave Reconciliation Script** — HR system vs physical register (Python · pandas)
- **FC Sheet-Mapping Extractor** — index map across Financial Control files (Python · openpyxl)

## 🚧 In Progress

- **Electronics Distributor Booking** (built, not live) — same gates for phone/laptop distributors; open bills wait on GSTIN and vendor-setup decisions
- **CA Inter Prediction Engine** (85%) — predicts high-probability exam questions; finishing MCQ extraction
- **LPG / BBPS Bulk ID Fetcher** (90%) — bulk consumer-ID verification via BBPS APIs
- **GSTR-3B Cell-Address Extractor** (80%) — robust parsing of merged-cell templates
- **Telegram StockWatch Bot** (80%) — vision-model motion alerts to Telegram

---

## What this work demonstrates

- **Real-world data resilience** — merged cells, multi-format files, regional scripts, broken PDFs.
- **Accounting rules as code** — GST slabs, IGST vs CGST+SGST, TDS, posting periods, FIFO knock-off, a ledger that refuses double booking.
- **Domain logic as code** — CEAVOP assertions, ICAI standards, GST rules, statutory citations.
- **Modern AI engineering** — RAG pipelines, reusable Claude Skills, vision & embedding models.
- **End-to-end delivery** — raw PDF/Excel in → Excel reports, dashboards, decks & alerts out.

📫 chandanpanda615@gmail.com · CA Finalist · Accounts, GST & Finance Automation
