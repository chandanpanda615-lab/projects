# Gemini Decision Model — Technical Notes (Masked)

Reference notes for using Google's **Gemini Decisions API** (`gemini-decision-2` / `gemini-decision-1`) as a low-cost, zero-output-token pre-check gate for invoice and document workflows.

> **Privacy note:** All client, vendor, invoice, GSTIN, S3, and Drive identifiers have been removed.

---

## 1. API Basics

- **Endpoint:** `POST https://generativelanguage.googleapis.com/v1beta/decisions`
- **Auth header:** `x-goog-api-key: $GEMINI_API_KEY`
- **Inputs:** `text`, `image`, `audio`, `video`, `document` (PDF) — up to **`262,144`** shared input tokens per call, billed **once** across up to **`1,000`** independent questions.
- **Media limits:** `100 MB` inline (`50 MB` for PDFs), `15 MB` for external URLs.
- **Output tokens:** Always **`0`** (returns typed answers + probabilities only).
- **Question types:**
  1. `noul` — Yes/No probability + confidence
  2. `choice` — Single select from 2–255 options (keys sorted alphabetically)
  3. `score` — Ordered rubric (2–255 levels, 0-indexed) + spread-aware confidence
- **Limitations:** Cannot write prose, extract exact text/numbers (OCR), draw bounding boxes, or compute pixel resolution (use Python/`Pillow` for resolution). No context caching or Batch API on this endpoint.
- **Privacy:** Free tier data in Google AI Studio may be used to improve Google products; paid tier data is not.

### `gemini-decision-1` vs. `gemini-decision-2`

| Metric | `gemini-decision-1` | `gemini-decision-2` |
|---|---|---|
| **Price** | `$0.10 / 1M` in, `$0.00` out | **`$0.10 / 1M` in, `$0.00` out** |
| **AA Decision Index** | 66 | **79** |
| **Latency (Google-reported)** | 150–250 ms | **120–170 ms** |
| **`noul` range** | `[0.01, 0.99]` | **`[0, 1]`** |
| **`score` confidence** | Top bucket probability | **Spread-aware** |

---

## 2. Key Lessons Verified

1. **Pre-filter for free first:** MD5 deduplication and rejecting files `< 10 KB` eliminated junk and duplicate uploads at **`$0`**.
2. **Always auto-rotate before auditing:** A 90° clockwise scan caused a false negative on GSTIN readability (`0.25 NO`). Rotating upright with `Pillow` after a `low`-res orientation check (`~$0.00005`) flipped it to **`0.99 YES`**.
3. **Keep questions atomic:** Separate `is_tax_invoice` from `is_duplicate_copy` so `Duplicate For Transporter` copies are flagged cleanly without confusing document type.
4. **Bundle metadata + image in one call:** Passing the expected CSV row (text) alongside the upright image checks `invoice_no_match`, `invoice_date_match`, `brand_match`, `grn_no_match` (including handwritten notes), and `is_inbound_purchase` in one single call (`~$0.00027`).
5. **100% deterministic:** Re-running the same request gave **`|diff| = 0.0000`** across 24 checks — only run 1 call per invoice.
6. **GST slabs vs. amounts:** Decision models can classify GST rate slabs (`5%` vs `18%`), **not** extract exact rupee amounts. Route only `AUTO_PASS` files to an OCR/generative model for line-item extraction.
7. **Always pass the legal buyer entity name:** Passing a short trade/brand name caused false `is_inbound_purchase` failures (`3/41 -> 37/41` once the legal entity name printed on invoices was passed).
8. **Auto-rotate scanned PDFs too:** In a `200`-invoice benchmark (`173` unique after `27` free Stage 1 skips: `20` MD5 duplicates + `7` files `< 10 KB`), **`19/35` flagged PDFs (`54%`) were scanned sideways**. Per-page low-res detection + lossless `pymupdf` rotation raised `totals_readable >= 0.85` from `15/41` to `23/41` and `gstins_readable >= 0.85` from `28/41` to `32/41`.
9. **Flag crop *data loss*, not *border loss*:** Rewriting `is_cropped` to ignore outer borders, blank margins, website headers, and brand logos cut false crop flags from `18/41` down to `5/41` (`-13`). Treat minor crop-only flags as `PASS_WITH_WARNING`.
10. **Watch PDF token outliers & ERP dates:** PDFs ran `2.6x` faster than images (`1.1s` vs `2.8s`) with `98.6%` GST slab accuracy, but dense multi-page PDFs hit up to `62,169` input tokens (`~19x` median `3,325`). Add a page/size guard. Also note ERP `Invoice Date` is often the posting/GRN date (`1–7` days after the printed supplier invoice date).

### Benchmark Summary (Masked, `gemini-decision-2`)

- **200-invoice batch (`$0.0768`, `173` unique after `27` free Stage 1 skips):** **`98.3%`** GST slab exact (`170/173`), **`98.8%`** tax split (`171/173`, `100%` on images), **`97.7%`** tax-invoice detection, **`95.4%`** brand match, **`94.8%`** invoice-number match.
- **41-invoice re-test with PDF rotation + prompt fixes (`$0.0236`, `46s`):** **`11/41`** cleared straight to `AUTO_PASS` (excl. ERP posting-date lag), lifting total pass rate to **`143/173 (82.7%)`**.

---

## 3. Source Video References

- **Video:** `Master 95% of Google Antigravity In 17min` (`Machina | AI Ops`, Dec 16, 2026) — https://youtu.be/kS_BTQhGmbM
- **Tools referenced:**
  - T3 Code: https://github.com/pingdotgg/t3code
  - Ardia Browser: https://github.com/ardia-browser/ardia
  - Matt Pocock Skills: https://github.com/mattpocock/skills
  - Skills for Designers & Engineers: https://github.com/emilkowalski/skills
  - Firecrawl / Apify MCP / Google Maps API / Nano Banana 3 / Veo 3.1
