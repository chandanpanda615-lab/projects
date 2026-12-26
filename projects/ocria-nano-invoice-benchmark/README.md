# Case Study: Benchmarking OCRia-nano-1.5 on 400 Real-World B2B GST Invoices (CPU-Only)

> **Confidentiality note:** All figures below come from live B2B purchase invoices matched against ERP-booked ground truth. All client names, vendor names, invoice numbers, GSTINs, and source files are excluded.

## 1. Objective

Evaluate whether **OCRia-nano-1.5** (LlamaIndex's ~32M-parameter, ~55 MB CPU-first OCR and table-layout pipeline) can replace heavier OCR stacks or expensive Vision-Language Models (VLMs) for high-volume Indian B2B GST invoice extraction at **$0 GPU cost**.

### Test Environment
- **Hardware:** Apple M2 (8-core CPU, no GPU used)
- **Dataset:** **400 unique B2B invoices (1,603 pages, 455 MB)** — mix of digital PDFs, scanned multi-page PDFs, JPEGs, and PNGs across 15+ FMCG and electronics invoice templates
- **Ground Truth:** ERP-booked purchase register (Invoice Number, Vendor GSTIN, Invoice Total, Invoice Date), joined by exact attached filename

---

## 2. Head-to-Head: OCRia-nano-1.5 vs. RapidOCR (12 Invoices, 42 Pages)

Before scaling, we ran both CPU OCR engines on the same 12 scanned invoices (8 PDFs, 2 JPEGs, 2 PNGs).

| Metric | OCRia-nano-1.5 (`lit parse`) | RapidOCR (`PP-OCRv6_small`) |
|---|---:|---:|
| **Total wall time (42 pages)** | **49.6 s** (1.18 s/page) | **146.3 s** (3.48 s/page) |
| **Speed ratio** | **~3.0x faster** | Baseline |
| **Invoice No (verified exact)** | **11 / 12** (1 slip: `I` → `l`) | **10 / 12** (2 slips: `I` → `1`) |
| **Invoice Date** | **12 / 12** | **12 / 12** |
| **Table structure output** | **HTML `<table>` (11 / 12)** | Flat text lines only |
| **License** | Free under $2M rev & $2M funding | Apache-2.0 (unrestricted) |

*Bonus finding:* On 2 of the 12 files, OCRia-nano-1.5 disagreed with the manual upload CSV by 1 letter (`C` vs `B`). Visual verification confirmed **OCRia-nano-1.5 was right** and the manual CSV had a typo.

---

## 3. Large-Scale Validation: 300 Out-of-Sample Invoices (1,216 Pages)

We ran an out-of-sample batch of **300 new invoices (340.4 MB)** using 3 parallel CPU workers, combining:
- Resolution & DPI inspection (`Pillow` + `PyMuPDF`)
- `OCRia-nano-1.5` (`lit parse --format markdown`)
- Smart rotation fallback (`rapid-orientation`, triggered only when an image returned `< 100` chars)
- GST e-Invoice QR rescue (`zxing-cpp`) on OCR misses

### Speed
- **Wall time:** **21.52 min** (1,291.3 s) for 300 invoices / 1,216 pages
- **Throughput:** **0.94 pages/sec** | **13.9 invoices/min** | **15.8 MB/min**
- **Reliability:** **300 / 300** exit code 0 (zero crashes)

### Accuracy by File Type

| Group | Files | Pages | Invoice No | Vendor GSTIN | Invoice Total (±₹1) | HTML Tables |
|---|---:|---:|---:|---:|---:|---:|
| **All 300 files (OCR + rotation)** | 300 | 1,216 | **281 / 300 (93.7%)** | **278 / 300 (92.7%)** | **256 / 300 (85.3%)** | 287 / 300 |
| **All 300 files (+ QR rescue)** | 300 | 1,216 | **283 / 300 (94.3%)** | **278 / 300 (92.7%)** | **256 / 300 (85.3%)** | 287 / 300 |
| Digital PDFs (native text) | 33 | 188 | **33 / 33 (100%)** | **33 / 33 (100%)** | 27 / 33 (81.8%) | 33 / 33 |
| Scanned PDFs (image-only) | 217 | 978 | **211 / 217 (97.2%)** | **202 / 217 (93.1%)** | 184 / 217 (84.8%) | 209 / 217 |
| JPEG images | 35 | 35 | **32 / 35 (91.4%)** *(34/35 w/ QR)* | **35 / 35 (100%)** | **35 / 35 (100%)** | 35 / 35 |
| PNG images *(mostly low-res)* | 15 | 15 | **5 / 15 (33.3%)** | 8 / 15 (53.3%) | 10 / 15 (66.7%) | 10 / 15 |

---

## 4. The Key Discovery: Short-Side Resolution Cutoff (`≥ 1,200 px`)

Measuring pixel dimensions across all **267 scanned files** revealed that **resolution alone predicts ~74% of all OCR failures**:

| Short Side (`min(w, h)`) | Approx. A4 DPI | Files | Invoice No (OCR) | Vendor GSTIN | Invoice Total | Verdict |
|---|---|---:|---:|---:|---:|---|
| **`< 500 px`** | < 60 DPI | 5 | **0 / 5 (0.0%)** | 0 / 5 (0.0%) | 0 / 5 (0.0%) | Junk / broken thumbnail uploads |
| **`500 – 799 px`** | ~72 DPI | 16 | **11 / 16 (68.8%)** | 10 / 16 (62.5%) | 13 / 16 (81.2%) | High slip rate — route to VLM |
| **`800 – 1,199 px`** | ~100–130 DPI | 23 | **19 / 23 (82.6%)** | 17 / 23 (73.9%) | 17 / 23 (73.9%) | Borderline on dense tables |
| **`1,200 – 1,799 px`** | **150 – 200 DPI** | 135 | **133 / 135 (98.5%)** | **130 / 135 (96.3%)** | 112 / 135 (83.0%) | **Sweet spot** |
| **`≥ 1,800 px`** | **250 – 300 DPI** | 88 | **85 / 88 (96.6%)** | **88 / 88 (100%)** | **87 / 88 (98.9%)** | **Best** *(87/88 w/ QR rescue)* |

**Combined result on `≥ 1,200 px` + Digital PDFs (256 / 300 files = 85% of volume):**
- **Invoice Number:** **253 / 256 (98.8%)** exact (with QR rescue)
- **Vendor GSTIN:** **251 / 256 (98.0%)** exact

---

## 5. End-to-End Combined Pipeline Timing (15 Invoices, 32 Pages)

We timed the complete pipeline from scratch (fresh download → quality gate → QR decode → OCR + smart rotation):

| Stage | Library | Time (15 files) | Per File |
|---|---|---:|---:|
| 1. Download (10 threads) | Python | 1.91 s | 127 ms |
| 2. Resolution, DPI, Blur & EXIF | `Pillow` + `PyMuPDF` + `OpenCV` | 0.72 s | **48 ms** |
| 3. GST e-Invoice QR Decode | `zxing-cpp` | 0.70 s | **47 ms** |
| 4. OCR + Smart Rotation (3 workers) | `OCRia-nano-1.5` + `rapid-orientation` | 32.10 s | 2.14 s |
| **Total End-to-End** | **Full Pipeline** | **35.45 s** | **2.36 s** |

All pre-OCR checks (resolution, blur, EXIF, QR, rotation) combined add **under 15 seconds per 100 invoices** (~4% of total runtime).

---

## 6. Key Engineering Lessons

1. **Do not blindly rotate every page before OCR:** Lightweight orientation models (`rapid-orientation`) run in ~14 ms, but dense vertical invoice tables can trigger false `90°`/`270°` flags on normal portrait PDFs. Running rotation **only as a fallback when OCR returns `< 100` chars** eliminated false positives and recovered sideways scans to 100% exact matches.
2. **GST e-Invoice QR vs. E-Way Bill QR:** Many Indian B2B invoices print two QR codes. The bottom-left EWB QR is low-density and decodes easily, but only contains `EWB No` and `Valid Upto`. The top-right GST JWT QR contains `DocNo`, `DocDt`, `SellerGstin`, and `TotInvVal`, but packs ~800 characters into ~90–115 tiny modules — it requires a **~250–300 DPI scan or digital PDF** to decode reliably. Treat QR as a fast, free bonus layer.
3. **Upload-time resolution gate pays for itself immediately:** Blocking `< 500 px` junk uploads and enforcing **150–200 DPI (`≥ 1,200 px` short side)** eliminates ~75% of downstream OCR errors before a single model runs.
4. **License check before enterprise deployment:** `OCRia-nano-1.5` weights are free only for personal use, research, and entities under **$2M annual revenue and $2M total funding** (~₹18.45 Cr). Above that threshold, either obtain a commercial license from LlamaIndex or swap the OCR step to **RapidOCR / PaddleOCR** (Apache-2.0).

---

## 7. Full 5-Stage Production Pipeline (100-Invoice End-to-End Benchmark)

To go beyond raw OCR text and produce **ERP-ready structured JSON** (`invoice_no`, `alt_doc_no`, `vendor_gstin`, `invoice_date`, `taxable_value`, `grand_total`), we built and benchmarked a **5-stage hybrid pipeline** on **100 real B2B GST invoices (387 pages)** combining local CPU stages with serverless GPU extraction on Modal (NVIDIA L4):

```mermaid
flowchart LR
    A["Invoice Upload<br/>(PDF / JPEG / PNG)"] --> B["Stage 1: Quality Gate (48 ms)<br/>EXIF + ≥1,200 px + Blur"]
    B -->|"< 500 px"| R["Reject / Re-upload<br/>(Junk Thumbnail)"]
    B -->|"≥ 500 px"| C["Stage 2: GST e-Invoice QR (47 ms)<br/>zxing-cpp JWT Decode"]
    C -->|"QR Decoded (~49%)"| V["Deterministic Guards<br/>GSTIN Checksum + Math"]
    C -->|"No QR (~51%)"| D["Stage 3: CPU OCR + Tables<br/>OCRia-nano-1.5 (~1.4 s/page)"]
    D -->|"< 100 chars"| E["Stage 4: Smart Rotation (14 ms)<br/>rapid-orientation + Re-OCR"]
    E --> F["Stage 5: Structured JSON LLM<br/>Qwen4-35B-A3B (Modal L4, ~$0.06/100)"]
    D --> F
    F --> V
    V -->|"Pass (~90-95%)"| G["ERP-Ready JSON (~₹0.05/bill)"]
    V -->|"Fail / <1,200 px (~5-15%)"| H["Frontier VLM / Human Review"]
```

### Stage-by-Stage Breakdown & Measured Cost (100 Real Invoices)

| Stage | Tool / Model | Hardware | Measured Performance (100 Bills) | Cost |
|---|---|---|---|---:|
| **1. Quality Gate** | `Pillow` + `PyMuPDF` + `OpenCV` | Local CPU | Flags `< 1,200 px` scans (`14 / 100` flagged; `86 / 100` pass) in `~4.8 s` | `$0.00` |
| **2. GST JWT QR Decode** | `zxing-cpp` | Local CPU | Decoded **49 / 100** invoices in `10.5 s` with 100% exact portal fields | `$0.00` |
| **3. CPU OCR + Tables** | `OCRia-nano-1.5` | Local CPU | Markdown + HTML tables at `~1.48 s/page` on the 51 non-QR invoices | `$0.00` |
| **4. Smart Rotation** | `rapid-orientation` | Local CPU | Triggered only on `< 100` chars; rescued **2 / 2** sideways scans | `$0.00` |
| **5. Structured JSON LLM** | `Qwen4-35B-A3B` (`GSQ-RCO-IQ3_XXS`) | Modal NVIDIA L4 (`$0.74/hr`, 14.1 GB VRAM) | 51 non-QR invoices in `299.3 s` (~5 min), 100% valid JSON | **`$0.0615`** |
| **Total End-to-End** | **5-Stage Hybrid** | **CPU + Modal L4** | **~$0.62 per 1,000 invoices (~₹0.05 / invoice)** | **`~$0.06`** |

### Before vs. After Accuracy (100-Invoice Benchmark)

| Field | Raw Qwen4 (OCR only, no pipeline) | **Full 5-Stage (All 100)** | **5-Stage Passing Gate (86 bills)** | **True Accuracy (excl. ERP vs. Portal QR diffs)** |
|---|---:|---:|---:|---:|
| **Vendor GSTIN (exact)** | 81 / 100 | **90 / 100 (+9%)** | **82 / 86 (95.3%)** | **83 / 86 (96.5%)** |
| **Invoice No (exact primary)** | 83 / 100 | **86 / 100 (+3%)** | **78 / 86 (90.7%)** | **82 / 86 (95.3%)** |
| **Invoice No (incl. `alt_doc_no`)** | 83 / 100 | **88 / 100 (+5%)** | **80 / 86 (93.0%)** | **84 / 86 (97.7%)** |
| **Taxable / Net Value (±₹1)** | 88 / 100 | **46 / 51 (90.2%)** *(non-QR)* | — | — |

*Note on ERP vs. GST Portal mismatches:* On 5 of the remaining 10 misses inside the quality gate, the **cryptographically signed GST e-Invoice QR** returned the official Tax Invoice Number (or seller state GSTIN), while the ERP register booked an internal delivery/billing doc number. Only **5 / 86 (5.8%)** were genuine extraction/OCR slips.

---

## 8. Open VLM Head-to-Head Proof (Why 5-Stage Beats 7B Vision Models)

To verify whether newer open-weight Vision-Language Models (VLMs) could replace the 5-stage pipeline directly from page images, we benchmarked **PaddleOCR-VL-1.8** and **BharatGen Patram 1.5 (7B BF16)** on Modal GPUs against the exact same ERP ground truth.

### A. Full 100-Invoice Comparison (`ocria-100`)

| System | Hardware & Cost / 100 Bills | Valid JSON | Invoice No (exact) | Vendor GSTIN (exact) | Taxable Net (±₹1) |
|---|---|---:|---:|---:|---:|
| **5-Stage Pipeline (QR + OCRia + Qwen4)** | CPU + Modal L4 (**~$0.06**) | **100%** | **86%** *(93% pass QG)* | **90%** *(95.3% pass QG)* | **90.2%** |
| **OCRia-nano-1.5 + Raw Qwen4** | CPU + Modal L4 (~$0.09) | 100% | 83% | 81% | 88.0% |
| **BharatGen Patram 1.5 (7B BF16)** | Modal L40S (**~$0.24**, 3.72 s/bill) | 99% | 60% *(73% w/ `O/I/L` norm)* | 42% | 56.0% |

### B. First 33-Invoice Comparison (65 Pages — Including PaddleOCR-VL-1.8)

| System | Hardware & Speed | Invoice No (exact) | Vendor GSTIN (exact) | Taxable Net (±₹1) |
|---|---|---:|---:|---:|
| **OCRia-nano-1.5 (Baseline)** | Apple M2 CPU (**1.48 s/page**, `$0`) | **27 / 33 (81.8%)** | **28 / 33 (84.8%)** | **27 / 33 (81.8%)** |
| **PaddleOCR-VL-1.8 (vLLM)** | Modal L4 (`6.92 s/page`, ~$0.13 / 33) | 12 / 33 (36.4%) | 16 / 33 (48.5%) | 15 / 33 (45.5%) |
| **BharatGen Patram 1.5 (7B BF16)** | Modal L40S (`3.72 s/bill`, ~$0.08 / 33) | 9 / 33 (27.3%) | 12 / 33 (36.4%) | 21 / 33 (63.6%) |

### Key Observations from the VLM Benchmarks

1. **Dense 15-character GSTINs break 7B VLMs:** Patram 1.5 (7B BF16) produced 1–2 character slips on **20 of 58 GSTIN misses** (doubling or dropping letters like `AAB` → `AAAB`, `O` → `0`), leaked the buyer PAN on **14 bills** despite explicit prompt exclusion, and slipped `I` → `1` on **100% of boxed electronics image invoices** (`0 / 21` exact, `13 / 21` after `O/I/L` normalization).
2. **Multi-page FMCG totals confuse direct-vision JSON extraction:** Sending Page 1 + Last Page to Patram 1.5 achieved only `6 / 31` taxable-value matches on dense multi-page FMCG templates (frequently picking a single line-item subtotal instead of the summary total).
3. **Layout detectors can silently drop boxed scanned grids:** On **12 of 23 boxed electronics scans**, PaddleOCR-VL-1.8's layout stage took 17–29 s and dropped ~90% of the page as an image block (returning only 107–696 chars vs. 3,000–5,500 chars from OCRia-nano-1.5). However, on clean multi-page FMCG PDFs, PaddleOCR-VL-1.8 hit **10 / 10 (100%)** on Invoice No and GSTIN.
4. **Where Patram 1.5 actually helped (17 Hard Error Bills + 5 Hard Passing Misses):** On 17 difficult bills where CPU OCR previously missed, Patram 1.5 rescued **4 / 17 exact** (including **3 / 3** hard multi-page FMCG PDFs and 1 electronics scan), rescued **2 / 5** hard passing-bill misses completely, and **abstained honestly** (`unreadable: true`) on **2 / 2** unreadable `335 × 212` thumbnails instead of hallucinating.
5. **Local Apple Silicon RAM limit (16 GB M2):** Tested community `Patram1.5-7B-mlx-8bit` (8.38 GB weights) locally on a 16 GB M2 Mac; weights + vision buffers + KV cache triggered heavy macOS swap thrashing (`>75 s` per token), proving 8-bit 7B VLMs require 24 GB+ RAM locally whereas CPU OCR (`55 MB`) runs effortlessly at `1.48 s/page`.

---

## 9. Resource & Tooling Stack (What, Why & What It Achieved)

| Resource / Tool | Hardware / Cost | Used For | Why We Chose / Tested It | What It Achieved |
|---|---|---|---|---|
| **PyMuPDF + Pillow + OpenCV** | Local CPU (`$0`) | Stage 1 Quality Gate (EXIF, pixels, DPI, blur) | Fast deterministic gate (`<50 ms`) to stop low-res junk scans before spending OCR/GPU time. | `48 ms/file`; identified the `≥1,200 px` threshold predicting **~74% of OCR errors** upfront. |
| **zxing-cpp** | Local CPU (`$0`) | Stage 2 GST e-Invoice signed JWT QR decode | Indian B2B e-Invoices embed a signed portal QR (~800 chars); decoding gives 100% exact fields free. | `47 ms/file`; solved **49 / 100** bills locally in `10.5 s` at `$0`, cutting GPU calls in half. |
| **OCRia-nano-1.5** *(or RapidOCR)* | Local CPU (`$0`) | Stage 3 Bulk OCR + HTML table extraction | 55 MB CPU-first model outputs Markdown + HTML tables with no GPU needed (swap to Apache-2.0 RapidOCR if >$2M rev). | **3.0× faster** than RapidOCR (`1.18–1.48 s/page`), **0 crashes** on 400 bills (1,603 pages), **98.8%** exact at `≥1,200 px`. |
| **rapid-orientation** | Local CPU (`$0`) | Stage 4 Smart rotation fallback (90°/180°/270°) | Running blindly falsely flipped 30 portrait PDFs; running only when OCR `<100` chars removes false positives. | `14 ms` per trigger; **0 false flips** and rescued **2 / 2** sideways scans to exact matches. |
| **Qwen4-35B-A3B** (`GSQ-RCO-IQ3_XXS`) | Modal NVIDIA L4 (`$0.74/hr`, 14.1 GB VRAM) | Stage 5 Structured JSON extraction on non-QR OCR text | Quantized MoE fits on cheap L4 with per-second scale-to-zero billing (no idle GPU cost). | 51 non-QR bills in `299 s` (**`$0.0615`**, ~₹0.05/bill), **100% valid JSON**, **96.5% GSTIN / 97.7% Inv No** true accuracy. |
| **PaddleOCR-VL-1.8** (`vLLM`) | Modal NVIDIA L4 (`$0.74/hr`) | Benchmarked open doc VLM rival (33 bills / 65 pages) | Tested whether an Apache-2.0 end-to-end doc VLM could replace CPU OCR on complex tables. | `6.92 s/page` (4.7× slower); **10/10** on clean multi-page FMCG PDFs, but dropped **12/23** boxed scans → rejected for bulk. |
| **BharatGen Patram 1.5 (7B BF16)** | Modal NVIDIA L40S (`$1.99/hr`, 48 GB VRAM) | Benchmarked Indian doc VLM (100 bills + 17 hard errors) | Tested IndiaAI's Apache-2.0 7B VLM (`transformers==4.57.6`, `torch==2.10.0`) for direct image-to-JSON & abstention. | `3.72 s/bill` (`~$0.24/100`), **42% GSTIN / 60% Inv No** (char typos); rescued **4/17** hard errors & **2/2** tiny-scan abstentions → rejected for bulk. |
| **Patram 1.5 MLX 8-bit** | Apple M2 (16 GB RAM) | Local laptop feasibility test (8.38 GB weights) | Checked if 8-bit 7B VLM weights run free on a 16 GB Mac without cloud GPUs. | Hit heavy macOS swap thrashing (`>75 s/token`) with vision buffers; proved 8-bit 7B VLMs need 24 GB+ RAM locally. |

### Deterministic Post-Validation Guardrails (Recommended before ERP Posting)
1. **GSTIN Mod-36 checksum + buyer-PAN exclusion** (catches 1-char OCR slips and prevents buyer/seller swaps).
2. **Arithmetic reconciliation (`Taxable + CGST + SGST + IGST ≈ Grand Total`)** to auto-route only the failing **~5–15%** to a frontier VLM API or human review queue.

---

## 10. Reusable Pipeline Code

See [`pipeline.py`](./pipeline.py) and [`requirements.txt`](./requirements.txt) for a clean, standalone implementation of the local quality gate + QR decoder + OCRia-nano-1.5 + smart rotation fallback.
