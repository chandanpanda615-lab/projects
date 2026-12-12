"""
Reusable CPU-First Invoice OCR Pipeline:
  1. EXIF + Resolution + Effective DPI + Blur quality gate (Pillow, PyMuPDF, OpenCV)
  2. GST e-Invoice JWT QR decode (zxing-cpp)
  3. OCRia-nano-1.5 via LiteParse (`lit parse --format markdown`)
  4. Smart rotation fallback via `rapid-orientation` (only when image OCR returns < 100 chars)

Usage:
    python pipeline.py /path/to/invoice.pdf
"""

import base64
import json
import os
import subprocess
import sys
import tempfile
import time

import cv2
import numpy as np
import pymupdf
import zxingcpp
from PIL import Image, ImageOps
from rapid_orientation import RapidOrientation


def check_quality(path: str) -> dict:
    """Inspect resolution, effective PDF DPI, blur, and return page-1 RGB image."""
    ext = os.path.splitext(path)[1].lower()
    is_digital = False
    eff_dpi = None

    if ext == ".pdf":
        doc = pymupdf.open(path)
        p0 = doc[0]
        is_digital = len(p0.get_text().strip()) > 100
        imgs = p0.get_images(full=True)
        w_in = max(p0.rect.width / 72.0, 0.1)
        h_in = max(p0.rect.height / 72.0, 0.1)
        if imgs:
            w, h = max(((im[2], im[3]) for im in imgs), key=lambda x: x[0] * x[1])
            eff_dpi = round(min(w / w_in, h / h_in), 1)
        else:
            w, h = int(p0.rect.width), int(p0.rect.height)
            eff_dpi = 72.0
        pix = p0.get_pixmap(dpi=150)
        pil_p0 = Image.frombytes("RGB", [pix.width, pix.height], pix.samples)
        doc.close()
    else:
        pil_p0 = ImageOps.exif_transpose(Image.open(path)).convert("RGB")
        w, h = pil_p0.size

    gray = np.array(pil_p0.convert("L"))
    blur = float(cv2.Laplacian(gray, cv2.CV_64F).var())
    min_dim = min(w, h)

    flags = []
    if not is_digital:
        if min_dim < 500:
            flags.append("REJECT_THUMBNAIL")
        elif min_dim < 1200:
            flags.append("LOW_RES_NEEDS_VERIFY")
        if blur < 80:
            flags.append("BLURRY")

    return {
        "width": w,
        "height": h,
        "min_dim": min_dim,
        "eff_dpi": eff_dpi,
        "is_digital_pdf": is_digital,
        "blur": round(blur, 1),
        "flags": flags,
        "pil_p0": pil_p0,
    }


def decode_gst_einvoice_qr(pil_img: Image.Image) -> dict | None:
    """Decode signed Indian GST e-Invoice JWT QR code if present."""
    try:
        for barcode in zxingcpp.read_barcodes(np.array(pil_img)):
            txt = barcode.text or ""
            if txt.count(".") == 2:
                payload = txt.split(".")[1]
                payload += "=" * (-len(payload) % 4)
                outer = json.loads(
                    base64.urlsafe_b64decode(payload).decode("utf-8", errors="ignore")
                )
                data = (
                    json.loads(outer["data"])
                    if isinstance(outer.get("data"), str)
                    else outer.get("data", {})
                )
                if data.get("DocNo"):
                    return {
                        "DocNo": data.get("DocNo"),
                        "DocDt": data.get("DocDt"),
                        "SellerGstin": data.get("SellerGstin"),
                        "BuyerGstin": data.get("BuyerGstin"),
                        "TotInvVal": data.get("TotInvVal"),
                        "Irn": data.get("Irn"),
                    }
    except Exception:
        pass
    return None


def run_liteparse(path: str) -> str:
    """Run OCRia-nano-1.5 via LiteParse CLI and return Markdown text."""
    with tempfile.NamedTemporaryFile(suffix=".md", delete=False) as tf:
        md_path = tf.name
    try:
        subprocess.run(
            ["lit", "parse", path, "--format", "markdown", "-o", md_path],
            capture_output=True,
            text=True,
            check=False,
        )
        if os.path.exists(md_path):
            return open(md_path, encoding="utf-8", errors="replace").read()
        return ""
    finally:
        if os.path.exists(md_path):
            os.remove(md_path)


def process_invoice(path: str) -> dict:
    """Run the full CPU pipeline on a single invoice file."""
    t0 = time.time()
    q = check_quality(path)
    pil_p0 = q.pop("pil_p0")

    if "REJECT_THUMBNAIL" in q["flags"]:
        return {"quality": q, "qr": None, "rotated": False, "chars": 0, "sec": round(time.time() - t0, 2)}

    qr_data = decode_gst_einvoice_qr(pil_p0)
    markdown = run_liteparse(path)

    rotated = False
    ext = os.path.splitext(path)[1].lower()
    if len(markdown.strip()) < 100 and ext in (".jpg", ".jpeg", ".png"):
        ori = RapidOrientation()
        angle_str, _ = ori(path)
        deg = int(angle_str) if str(angle_str).isdigit() else 0
        if deg != 0:
            with tempfile.NamedTemporaryFile(suffix=ext, delete=False) as tf:
                rot_path = tf.name
            try:
                pil_p0.rotate(deg, expand=True).save(rot_path)
                markdown = run_liteparse(rot_path)
                rotated = True
            finally:
                if os.path.exists(rot_path):
                    os.remove(rot_path)

    return {
        "quality": q,
        "qr": qr_data,
        "rotated": rotated,
        "chars": len(markdown),
        "sec": round(time.time() - t0, 2),
        "markdown_preview": markdown[:500],
    }


if __name__ == "__main__":
    if len(sys.argv) < 2:
        print("Usage: python pipeline.py <invoice.pdf|jpg|png>")
        sys.exit(1)
    result = process_invoice(sys.argv[1])
    print(json.dumps(result, indent=2))
