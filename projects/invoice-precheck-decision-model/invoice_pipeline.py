#!/usr/bin/env python3
"""
Generic 4-stage invoice pre-check pipeline using gemini-decision-2.
No client, vendor, or invoice data is hardcoded.

Stage 1: Free Python pre-checks (valid MIME, >= 10 KB, optional MD5 dedupe)
Stage 2: Low-res orientation check -> lossless auto-rotate (images via Pillow, PDFs via PyMuPDF)
Stage 3: Single high-res bundled call (22 checks: compliance + quality + GST slab + CSV match)
Stage 4: 3-tier rule-based routing (AUTO_PASS / PASS_WITH_WARNING / NEEDS_REVIEW)
"""
import argparse
import base64
import hashlib
import json
import os
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

from PIL import Image

API_URL = "https://generativelanguage.googleapis.com/v1beta/decisions"
MODEL = "gemini-decision-2"
PRICE_IN_PER_1M = 0.10
MIN_BYTES = 10 * 1024

ROTATION_QUESTIONS = {
    "rotation": {
        "type": "choice",
        "instructions": (
            "How is the text/header of this document image oriented relative to normal upright reading? "
            "Look at where the top header ('TAX INVOICE' / company logo) points."
        ),
        "criteria": {
            "upright_0": "Upright and reads normally left-to-right (0 degrees; top header is at the top edge)",
            "rotated_90_cw": "Rotated 90 degrees clockwise (top header is along the right edge, text reads top-to-bottom)",
            "upside_down_180": "Upside down (180 degrees; top header is at the bottom edge)",
            "rotated_90_ccw": "Rotated 90 degrees counter-clockwise (top header is along the left edge, text reads bottom-to-top)",
        },
    }
}


def build_stage3_questions(buyer_name: str, invoice_no: str, invoice_date: str, brand: str, grn_no: str) -> dict:
    return {
        # Document & compliance
        "is_tax_invoice": {
            "type": "noul",
            "instructions": "Is this document a GST Tax Invoice (regardless of whether it is Original, Duplicate, or Triplicate)?",
        },
        "is_duplicate_copy": {
            "type": "noul",
            "instructions": "Is this document labeled 'Duplicate For Transporter', 'Duplicate', or 'Triplicate' (instead of 'Original for Recipient')?",
        },
        "is_inbound_purchase": {
            "type": "noul",
            "instructions": f"Is '{buyer_name}' the BUYER/CONSIGNEE receiving goods on this document (and NOT the seller/supplier issuing an outbound sales bill)?",
        },
        "doc_type": {
            "type": "choice",
            "instructions": "Classify the document type.",
            "criteria": {
                "tax_invoice": "GST Tax Invoice",
                "credit_note": "Credit Note",
                "debit_note": "Debit Note",
                "delivery_challan": "Delivery Challan or freight/GC consignment note",
                "other": "Non-billing document, blank/black image, or UI screenshot",
            },
        },
        # Scan quality & completeness
        "is_cropped": {
            "type": "noul",
            "instructions": (
                "Is any critical billing field (GSTIN, invoice number, invoice date, line items, totals table, "
                "QR code, or stamp/signature) cut off or unreadable at the edge? "
                "Ignore outer borders, blank margins, website headers, or brand logos."
            ),
        },
        "obstruction_present": {
            "type": "noul",
            "instructions": "Does any pen mark, stamp, fold, sticky note, glare, or shadow obstruct text or numbers?",
        },
        "gstins_readable": {
            "type": "noul",
            "instructions": "Are BOTH Supplier GSTIN and Buyer GSTIN present (non-blank) and clearly readable?",
        },
        "invoice_no_readable": {
            "type": "noul",
            "instructions": "Is the Invoice Number present and clearly readable?",
        },
        "invoice_date_readable": {
            "type": "noul",
            "instructions": "Is the Invoice Date present and clearly readable?",
        },
        "po_number_readable": {
            "type": "noul",
            "instructions": "Is a PO Number or Order Reference present and clearly readable?",
        },
        "totals_table_readable": {
            "type": "noul",
            "instructions": "Are the Taxable Value, GST breakdown, and Grand Total clearly readable?",
        },
        "irn_qr_clear": {
            "type": "noul",
            "instructions": "Is an IRN / E-Invoice QR code fully visible and unobstructed?",
        },
        "ewb_qr_clear": {
            "type": "noul",
            "instructions": "Is an E-Way Bill (EWB) QR code fully visible and not cut off?",
        },
        "customer_stamp_present": {
            "type": "noul",
            "instructions": "Is a customer receipt stamp or signature (POD) present on the document?",
        },
        "supplier_sig_present": {
            "type": "noul",
            "instructions": "Is a supplier digital signature or authorized signatory block present?",
        },
        "scan_quality": {
            "type": "score",
            "instructions": "Rate the overall scan/photo legibility for accounting and ERP booking.",
            "criteria": [
                "1 - Unreadable / blank / heavily blurry",
                "2 - Poor / many fields hard to read",
                "3 - Fair / main totals readable, small digits soft or slightly blocked",
                "4 - Good / almost all fields clear and sharp",
                "5 - Excellent / crisp digital-quality scan",
            ],
        },
        # GST slab
        "gst_rate_slab": {
            "type": "choice",
            "instructions": "What GST tax rate slab (sum of CGST+SGST, or IGST) applies to the items on this invoice?",
            "criteria": {
                "rate_0": "0% / exempt / nil GST",
                "rate_5": "5% GST (2.5% CGST + 2.5% SGST or 5% IGST)",
                "rate_12": "12% GST (6% CGST + 6% SGST or 12% IGST)",
                "rate_18": "18% GST (9% CGST + 9% SGST or 18% IGST)",
                "rate_28": "28% GST (14% CGST + 14% SGST or 28% IGST)",
                "mixed_rates": "Multiple different GST rate slabs on the same invoice",
                "not_visible": "No GST rate visible or not a tax invoice",
            },
        },
        "has_cgst_sgst_split": {
            "type": "noul",
            "instructions": "Does the invoice show a CGST + SGST (intra-state) tax split?",
        },
        # CSV cross-verification
        "invoice_no_match": {
            "type": "noul",
            "instructions": f"Does the invoice/bill number printed or written on the document match '{invoice_no}'?",
        },
        "invoice_date_match": {
            "type": "noul",
            "instructions": f"Does the invoice/document date match '{invoice_date}' (in any date format like DD/MM/YYYY, DD.MM.YYYY, or YYYY-MM-DD)?",
        },
        "brand_match": {
            "type": "noul",
            "instructions": f"Does the supplier/brand name on the document match '{brand}'?",
        },
        "grn_no_match": {
            "type": "noul",
            "instructions": f"Is the GRN number (or its numeric suffix from '{grn_no}') printed or handwritten on the document?",
        },
    }


def detect_mime(path: Path) -> str | None:
    head = path.read_bytes()[:12]
    if head.startswith(b"\x89PNG\r\n\x1a\n"):
        return "image/png"
    if head.startswith(b"\xff\xd8\xff"):
        return "image/jpeg"
    if head.startswith(b"%PDF"):
        return "application/pdf"
    return None


def fmt_date_unambig(date_str: str) -> str:
    """Format DD/MM/YYYY-style strings as 'DD Mon YYYY' to avoid day/month ambiguity."""
    from datetime import datetime
    raw = (date_str or "").strip()
    for fmt in ("%d/%m/%Y", "%d-%m-%Y", "%d.%m.%Y", "%Y-%m-%d"):
        try:
            return datetime.strptime(raw, fmt).strftime("%d %b %Y")
        except ValueError:
            continue
    return raw


def call_decisions(api_key: str, input_blocks: list, questions: dict) -> dict:
    payload = {"model": MODEL, "input": input_blocks, "questions": questions}
    req = urllib.request.Request(
        API_URL,
        data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json", "x-goog-api-key": api_key},
        method="POST",
    )
    t0 = time.monotonic()
    try:
        with urllib.request.urlopen(req, timeout=60) as resp:
            body = json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as e:
        raise RuntimeError(f"HTTP {e.code}: {e.read().decode('utf-8', errors='replace')}") from e
    return {"latency_ms": round((time.monotonic() - t0) * 1000), "response": body}


def rotate_image(src: Path, dst: Path, orientation: str, mime: str) -> str:
    if orientation == "upright_0":
        dst.write_bytes(src.read_bytes())
        return "none"
    pil_angle = {"rotated_90_cw": 90, "rotated_90_ccw": 270, "upside_down_180": 180}.get(orientation)
    if not pil_angle:
        dst.write_bytes(src.read_bytes())
        return f"unknown:{orientation}"
    with Image.open(src) as im:
        fmt = "PNG" if mime == "image/png" else "JPEG"
        im.rotate(pil_angle, expand=True).save(dst, format=fmt)
    return f"ccw_{pil_angle}"


def rotate_pdf(api_key: str, src: Path, dst: Path, max_pages: int = 4) -> tuple[str, str, int]:
    """Detect and losslessly rotate sideways PDF pages (requires pymupdf)."""
    import pymupdf
    deltas = {"rotated_90_cw": 270, "rotated_90_ccw": 90, "upside_down_180": 180}
    doc = pymupdf.open(src)
    page_rots, actions, in_tok = [], [], 0
    for pi in range(min(len(doc), max_pages)):
        page = doc[pi]
        jpg = page.get_pixmap(matrix=pymupdf.Matrix(0.7, 0.7), colorspace=pymupdf.csRGB).tobytes("jpeg", jpg_quality=75)
        s2 = call_decisions(api_key, [{"type": "image", "data": base64.b64encode(jpg).decode("ascii"), "mime_type": "image/jpeg", "resolution": "low"}], ROTATION_QUESTIONS)
        in_tok += s2["response"].get("usage", {}).get("total_input_tokens", 0)
        ori = s2["response"]["answers"]["rotation"]["choice"]
        page_rots.append(f"p{pi+1}:{ori}")
        if ori in deltas:
            page.set_rotation((page.rotation + deltas[ori]) % 360)
            actions.append(f"p{pi+1}:+{deltas[ori]}")
    if actions:
        doc.save(dst, garbage=0, deflate=True)
    else:
        dst.write_bytes(src.read_bytes())
    doc.close()
    return ",".join(page_rots), ",".join(actions) if actions else "none", in_tok


def route_decision(ans: dict, include_date: bool = True) -> tuple[str, list[str]]:
    reasons = []
    keys = [
        "is_tax_invoice", "is_inbound_purchase", "gstins_readable",
        "invoice_no_readable", "invoice_date_readable", "totals_table_readable",
        "invoice_no_match", "brand_match",
    ]
    if include_date:
        keys.append("invoice_date_match")
    for k in keys:
        val = ans[k]["noul"]
        if val < 0.85:
            reasons.append(f"{k}={val:.2f}")
    if ans["is_duplicate_copy"]["noul"] >= 0.50:
        reasons.append(f"is_duplicate_copy={ans['is_duplicate_copy']['noul']:.2f}")
    q = ans["scan_quality"]["score"] + 1.0
    if q < 3.0:
        reasons.append(f"scan_quality={q:.2f}")
    crop_val = ans["is_cropped"]["noul"]
    if not reasons:
        # Minor crop-only flags become a soft warning when all critical fields pass.
        if crop_val >= 0.50:
            return "PASS_WITH_WARNING", [f"is_cropped={crop_val:.2f}"]
        return "AUTO_PASS", []
    if crop_val >= 0.50:
        reasons.append(f"is_cropped={crop_val:.2f}")
    return "NEEDS_REVIEW", reasons


def main():
    parser = argparse.ArgumentParser(description="Run 4-stage invoice check with gemini-decision-2")
    parser.add_argument("--image", required=True, help="Path to invoice JPEG/PNG")
    parser.add_argument("--invoice-no", default="", help="Expected invoice number")
    parser.add_argument("--invoice-date", default="", help="Expected invoice date")
    parser.add_argument("--brand", default="", help="Expected supplier/brand name")
    parser.add_argument("--grn-no", default="", help="Expected GRN number")
    parser.add_argument("--buyer", default=os.environ.get("BUYER_COMPANY_NAME", "Your Company Pvt. Ltd."), help="Legal buyer entity name printed on invoices")
    parser.add_argument("--skip-date-match", action="store_true", help="Skip invoice_date_match gating (useful when ERP uses posting/GRN date)")
    parser.add_argument("--out-upright", default="upright_output.jpg", help="Where to save upright image/PDF")
    args = parser.parse_args()

    api_key = os.environ.get("GEMINI_API_KEY")
    if not api_key:
        sys.exit("Set GEMINI_API_KEY first.")

    src = Path(args.image)
    if not src.exists():
        sys.exit(f"File not found: {src}")

    # Stage 1: Free Python pre-checks
    mime = detect_mime(src)
    size = src.stat().st_size
    if not mime or size < MIN_BYTES:
        print(json.dumps({"stage1": "REJECT", "mime": mime, "size_bytes": size}, indent=2))
        return
    md5 = hashlib.md5(src.read_bytes()).hexdigest()[:12]
    upright_path = Path(args.out_upright)

    # Stage 2: Low-res orientation check + lossless auto-rotate
    if mime == "application/pdf":
        resolution = "pdf"
        orientation, rot_action, s2_tok = rotate_pdf(api_key, src, upright_path)
        b64_up = base64.b64encode(upright_path.read_bytes()).decode("ascii")
        doc_block = {"type": "document", "data": b64_up, "mime_type": "application/pdf"}
    else:
        with Image.open(src) as im:
            w, h = im.size
        resolution = f"{w}x{h}"
        b64_orig = base64.b64encode(src.read_bytes()).decode("ascii")
        s2 = call_decisions(api_key, [{"type": "image", "data": b64_orig, "mime_type": mime, "resolution": "low"}], ROTATION_QUESTIONS)
        s2_tok = s2["response"].get("usage", {}).get("total_input_tokens", 0)
        orientation = s2["response"]["answers"]["rotation"]["choice"]
        rot_action = rotate_image(src, upright_path, orientation, mime)
        b64_up = base64.b64encode(upright_path.read_bytes()).decode("ascii")
        doc_block = {"type": "image", "data": b64_up, "mime_type": mime, "resolution": "high"}

    # Stage 3: Single high-res bundled check
    inv_date = fmt_date_unambig(args.invoice_date)
    meta_lines = [
        f"- brand_name: {args.brand}",
        f"- invoice_no: {args.invoice_no}",
        f"- invoice_date: {inv_date}",
        f"- brand_grn_no: {args.grn_no}",
        f"- buyer_legal_name: {args.buyer}",
    ]
    s3 = call_decisions(
        api_key,
        [{"type": "text", "text": "Expected CSV record:\n" + "\n".join(meta_lines)}, doc_block],
        build_stage3_questions(args.buyer, args.invoice_no, inv_date, args.brand, args.grn_no),
    )

    ans = s3["response"]["answers"]
    verdict, reasons = route_decision(ans, include_date=not args.skip_date_match)
    in_tok = s2_tok + s3["response"].get("usage", {}).get("total_input_tokens", 0)
    cost = (in_tok / 1_000_000) * PRICE_IN_PER_1M

    print(json.dumps({
        "verdict": verdict,
        "reasons": reasons,
        "md5": md5,
        "resolution": resolution,
        "rotation": orientation,
        "rotation_action": rot_action,
        "gst_slab": ans["gst_rate_slab"]["choice"],
        "scan_quality": round(ans["scan_quality"]["score"] + 1.0, 2),
        "input_tokens": in_tok,
        "output_tokens": 0,
        "cost_usd": round(cost, 6),
    }, indent=2))


if __name__ == "__main__":
    main()
