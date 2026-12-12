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

## 7. Recommended 3-Tier Production Architecture

```mermaid
flowchart LR
    A["Invoice Upload (PDF / JPEG / PNG)"] --> B["Pre-OCR Gate (~50 ms)<br/>EXIF + Resolution + Blur"]
    B -->|"< 500 px"| R["Reject / Re-upload<br/>(Junk Thumbnail)"]
    B -->|"≥ 500 px"| C["GST e-Invoice QR Decode (~47 ms)<br/>zxing-cpp"]
    C --> D["CPU OCR + Tables (~1-2 s/page)<br/>OCRia-nano-1.5 / RapidOCR"]
    D -->|"< 100 chars"| E["rapid-orientation (~14 ms)<br/>Rotate & Re-run OCR"]
    E --> F["Validation Check<br/>GSTIN + Invoice No + Math"]
    D --> F
    F -->|"Pass (~90-95%)"| G["Structured Output ($0 GPU)"]
    F -->|"Fail (~5-10%)"| H["VLM / Human Fallback"]
```

---

## 8. Reusable Pipeline Code

See [`pipeline.py`](./pipeline.py) and [`requirements.txt`](./requirements.txt) for a clean, standalone implementation of the combined quality gate + QR decoder + OCRia-nano-1.5 + smart rotation fallback.
