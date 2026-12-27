# 4-Step Invoice Pre-Check Pipeline (`gemini-decision-2`)

A lightweight, production-tested pre-check gate that screens, auto-rotates, verifies, and triages uploaded invoices **before** sending them to OCR, vision LLMs, or ERP booking.

> **Privacy note:** All client, company, vendor, invoice, and document identifiers are removed or masked. No raw images, CSV datasets, or API outputs are stored in this repository.

---

## Why This Exists

Sending every uploaded file straight to an OCR tool or vision LLM wastes money and introduces errors:
- Duplicate files booked twice
- Blank, cropped, or pitch-black photos wasting tokens
- Wrong-vendor bills or freight slips entering the system
- Outbound sales bills mixed up as inbound purchases
- Hours of manual cleanup later

Filtering first with a **Decision Model** (`gemini-decision-2`, `$0.10 / 1M` input tokens, **`$0.00` output tokens**) keeps bad files out of the pipeline before extraction starts.

---

## The 4-Stage Pipeline

```text
Stage 1 — Free Python Pre-Checks (0 API calls | $0.00)
  ├── Confirm valid image MIME type (JPEG / PNG)
  ├── Reject tiny or broken uploads (< 10 KB)
  └── MD5 hash deduplication

Stage 2 — Orientation Check + Auto-Rotate (1 low-res call | ~$0.00005/image)
  ├── gemini-decision-2 classifies: upright_0 / rotated_90_cw / upside_down_180 / rotated_90_ccw
  └── Free lossless auto-rotate upright in Python (Pillow)

Stage 3 — Single High-Res Bundled Check (1 high-res call | ~$0.00027/image)
  ├── Sends expected CSV metadata (text) + upright image ONCE in a single call
  ├── Runs 22 atomic checks: compliance, quality, GST slab, CSV cross-check
  └── Returns calibrated probabilities only (0 output tokens)

Stage 4 — Simple Rule-Based Routing (0 API calls | $0.00)
  ├── AUTO_PASS     → Send ONLY clean invoices to OCR / ERP extraction
  └── NEEDS_REVIEW  → Route to manual review with exact failure reasons
```

---

## Results on a 24-File Candidate List

| Category | Count | Summary |
|---|---:|---|
| Stage 1 Free Skips | **14** | Duplicate files (MD5) + tiny corrupt/placeholder uploads (`< 10 KB`) |
| **`AUTO_PASS`** | **5** | Clean GST tax invoices matching CSV fields (one also matched a handwritten GRN note) |
| **`NEEDS_REVIEW`** | **5** | 1 pitch-black photo • 1 old outbound sales bill (blank buyer GSTIN) • 1 sideways freight consignment note • 1 sideways, cropped dispatch slip for the wrong invoice • 1 old handwritten local shop slip |

- **Manual verification:** `10 / 10` verdicts matched reality (`100%`)
- **Orientation fix:** `2 / 2` sideways photos rotated upright cleanly
- **Repeatability:** Re-running the same verification checks returned **`|diff| = 0.0000`** across 24 checks (run once per invoice, no repeat voting needed)
- **Measured cost (10 unique images):** **`$0.00323`** (~**₹0.27** total)

---

## Cost at Scale (Image Invoices)

| Unique Image Invoices | Est. USD (`~$0.00032/img`) | Approx. INR |
|---:|---:|---:|
| 100 | ~$0.032 | **~₹2.70** |
| 1,000 | ~$0.32 | **~₹27** |
| 10,000 | ~$3.20 | **~₹270** |

*(Multi-page PDFs use more input tokens than single images — test a small sample before estimating PDF batch costs.)*

---

## Files in This Folder

- [`invoice_triage_process.html`](invoice_triage_process.html) — Standalone, client-safe 1-page visual guide with masked sample API responses
- [`invoice_pipeline.py`](invoice_pipeline.py) — Clean, generic 4-stage Python template (`GEMINI_API_KEY` + your own `BUYER_NAME` & file path)
- [`DECISION_MODEL_NOTES.md`](DECISION_MODEL_NOTES.md) — Concise reference notes on `gemini-decision-1` vs `gemini-decision-2`, limits, and lessons learned

## Quick Start

```bash
export GEMINI_API_KEY="your-api-key"
export BUYER_COMPANY_NAME="Your Company Pvt. Ltd."
python3 invoice_pipeline.py --image sample_invoice.jpg --invoice-no INV-001 --invoice-date 01/10/2026 --brand "Vendor A" --grn-no GRN-100
```
