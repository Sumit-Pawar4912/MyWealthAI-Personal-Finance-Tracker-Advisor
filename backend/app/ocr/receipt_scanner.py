"""
FinSage AI — Smart Receipt Scanner using OpenCV + Tesseract OCR
Extracts merchant, date, total, tax, line items, and predicts category via ML.
"""

from __future__ import annotations

import hashlib
import re
from datetime import date, datetime
from typing import Any, Dict, List, Optional, Tuple

import cv2
import numpy as np

from app.ml.categorization_service import categorize_description


def compute_file_hash(raw_bytes: bytes) -> str:
    return hashlib.sha256(raw_bytes).hexdigest()


def preprocess_receipt_image(raw_bytes: bytes) -> np.ndarray:
    """Decode and enhance receipt image with OpenCV for OCR."""
    arr = np.frombuffer(raw_bytes, dtype=np.uint8)
    img = cv2.imdecode(arr, cv2.IMREAD_COLOR)
    if img is None:
        raise ValueError("Invalid or corrupted image file")

    gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
    # Upscale small receipts for better OCR
    h, w = gray.shape
    if w < 1000:
        scale = 1000.0 / max(w, 1)
        gray = cv2.resize(gray, None, fx=scale, fy=scale, interpolation=cv2.INTER_CUBIC)
    denoised = cv2.fastNlMeansDenoising(gray, h=10)
    thresh = cv2.adaptiveThreshold(
        denoised, 255, cv2.ADAPTIVE_THRESH_GAUSSIAN_C, cv2.THRESH_BINARY, 31, 11
    )
    return thresh


def run_ocr(preprocessed_img: np.ndarray) -> Tuple[str, float, str]:
    """Run Tesseract OCR if available; return (text, confidence_0_to_1, engine_name)."""
    try:
        import pytesseract

        data = pytesseract.image_to_data(preprocessed_img, output_type=pytesseract.Output.DICT)
        words = []
        confs = []
        for txt, conf in zip(data.get("text", []), data.get("conf", [])):
            t = (txt or "").strip()
            if t:
                words.append(t)
                try:
                    c = float(conf)
                    if c >= 0:
                        confs.append(c / 100.0)
                except Exception:
                    pass
        full_text = pytesseract.image_to_string(preprocessed_img).strip()
        avg_conf = round(float(np.mean(confs)), 3) if confs else (0.5 if full_text else 0.0)
        return full_text, avg_conf, "tesseract"
    except Exception:
        return "", 0.0, "opencv_only_no_tesseract_binary"


def parse_receipt_text(raw_text: str) -> Dict[str, Any]:
    """Extract merchant, date, total, tax, and line items from OCR text."""
    lines = [ln.strip() for ln in raw_text.splitlines() if ln.strip()]
    merchant = lines[0][:140] if lines else None

    # Date extraction (YYYY-MM-DD, DD/MM/YYYY, DD-MM-YYYY)
    parsed_date: Optional[date] = None
    date_patterns = [
        r"\b(\d{4}[-/]\d{1,2}[-/]\d{1,2})\b",
        r"\b(\d{1,2}[-/]\d{1,2}[-/]\d{4})\b",
        r"\b(\d{1,2}[-/]\d{1,2}[-/]\d{2})\b",
    ]
    for pat in date_patterns:
        m = re.search(pat, raw_text)
        if m:
            raw_d = m.group(1).replace("/", "-")
            for fmt in ("%Y-%m-%d", "%d-%m-%Y", "%m-%d-%Y", "%d-%m-%y"):
                try:
                    parsed_date = datetime.strptime(raw_d, fmt).date()
                    break
                except ValueError:
                    continue
            if parsed_date:
                break

    # Total amount
    total_amount: Optional[float] = None
    for ln in reversed(lines):
        if re.search(r"\b(total|grand\s*total|amount\s*due|net\s*payable|balance\s*due)\b", ln, re.I):
            nums = re.findall(r"(\d+(?:,\d{3})*(?:\.\d{1,2})?)", ln)
            if nums:
                total_amount = float(nums[-1].replace(",", ""))
                break

    # Tax amount
    tax_amount: Optional[float] = None
    for ln in lines:
        if re.search(r"\b(gst|cgst|sgst|tax|vat)\b", ln, re.I):
            nums = re.findall(r"(\d+(?:,\d{3})*(?:\.\d{1,2})?)", ln)
            if nums:
                tax_amount = float(nums[-1].replace(",", ""))
                break

    # Line items: lines ending with price
    line_items: List[Dict[str, Any]] = []
    for ln in lines[1:]:
        if re.search(r"\b(total|subtotal|gst|cgst|sgst|tax|change|cash|card|upi)\b", ln, re.I):
            continue
        m = re.match(r"^(.+?)\s+(?:₹|rs\.?|inr)?\s*(\d+(?:,\d{3})*(?:\.\d{2}))\s*$", ln, re.I)
        if m:
            name = m.group(1).strip()[:100]
            amt = float(m.group(2).replace(",", ""))
            if 0 < amt < 1000000:
                line_items.append({"name": name, "amount": amt})

    return {
        "merchant": merchant,
        "receipt_date": parsed_date,
        "total_amount": total_amount,
        "tax_amount": tax_amount,
        "line_items": line_items[:25],
    }


def scan_receipt_bytes(raw_bytes: bytes) -> Dict[str, Any]:
    file_hash = compute_file_hash(raw_bytes)
    preprocessed = preprocess_receipt_image(raw_bytes)
    raw_text, ocr_conf, engine = run_ocr(preprocessed)
    parsed = parse_receipt_text(raw_text) if raw_text else {
        "merchant": None,
        "receipt_date": None,
        "total_amount": None,
        "tax_amount": None,
        "line_items": [],
    }

    desc_for_ml = parsed["merchant"] or (raw_text[:120] if raw_text else "")
    cat_pred = categorize_description(desc_for_ml, parsed["total_amount"]) if desc_for_ml else {
        "predicted_category": "Other",
        "confidence": 0.0,
    }

    low_confidence = (not raw_text) or ocr_conf < 0.45 or parsed["total_amount"] is None
    return {
        "file_hash": file_hash,
        "ocr_engine": engine,
        "ocr_confidence": ocr_conf,
        "raw_text": raw_text,
        "merchant": parsed["merchant"],
        "receipt_date": parsed["receipt_date"],
        "total_amount": parsed["total_amount"],
        "tax_amount": parsed["tax_amount"],
        "line_items": parsed["line_items"],
        "predicted_category": cat_pred.get("predicted_category", "Other"),
        "category_confidence": cat_pred.get("confidence", 0.0),
        "status": "low_confidence" if low_confidence else "pending_confirmation",
    }
