"""
FinSage AI — Smart Receipt Scanner Router
Upload receipt image -> OpenCV + OCR + ML categorization -> User confirmation -> Transaction creation.
"""

from __future__ import annotations

from datetime import datetime, timezone
from decimal import Decimal

from fastapi import APIRouter, Depends, File, HTTPException, UploadFile, status
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.dependencies import get_current_user
from app.database.connection import get_db
from app.models.engagement import Receipt
from app.models.transaction import Transaction
from app.models.user import User
from app.ocr.receipt_scanner import compute_file_hash, scan_receipt_bytes
from app.schemas.features import ReceiptConfirmRequest

router = APIRouter(prefix="/api/v1/receipts", tags=["Receipts"])

ALLOWED_EXTENSIONS = {".png", ".jpg", ".jpeg", ".webp", ".bmp"}


@router.get("")
def list_receipts(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    rows = (
        db.query(Receipt)
        .filter(Receipt.user_id == current_user.id)
        .order_by(Receipt.created_at.desc())
        .limit(30)
        .all()
    )
    return {
        "receipts": [
            {
                "id": r.id,
                "filename": r.filename,
                "merchant": r.merchant,
                "receipt_date": r.receipt_date.isoformat() if r.receipt_date else None,
                "total_amount": float(r.total_amount) if r.total_amount is not None else None,
                "tax_amount": float(r.tax_amount) if r.tax_amount is not None else None,
                "predicted_category": r.predicted_category,
                "category_confidence": r.category_confidence,
                "ocr_confidence": r.ocr_confidence,
                "ocr_engine": r.ocr_engine,
                "line_items": r.line_items_json,
                "status": r.status,
                "created_at": r.created_at.isoformat(),
            }
            for r in rows
        ]
    }


@router.post("/scan", status_code=status.HTTP_201_CREATED)
async def scan_receipt(
    file: UploadFile = File(...),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    filename = file.filename or "receipt.png"
    ext = "." + filename.rsplit(".", 1)[-1].lower() if "." in filename else ""
    if ext not in ALLOWED_EXTENSIONS:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Unsupported file type. Allowed: {', '.join(sorted(ALLOWED_EXTENSIONS))}",
        )

    raw_bytes = await file.read()
    if not raw_bytes:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Uploaded file is empty")
    if len(raw_bytes) > settings.max_upload_bytes:
        raise HTTPException(
            status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
            detail=f"File exceeds {settings.MAX_UPLOAD_SIZE_MB} MB limit",
        )

    file_hash = compute_file_hash(raw_bytes)
    duplicate = (
        db.query(Receipt)
        .filter(Receipt.user_id == current_user.id, Receipt.file_hash == file_hash)
        .first()
    )
    if duplicate:
        return {
            "duplicate_detected": True,
            "message": "This receipt image was already scanned previously.",
            "receipt": {
                "id": duplicate.id,
                "filename": duplicate.filename,
                "merchant": duplicate.merchant,
                "receipt_date": duplicate.receipt_date.isoformat() if duplicate.receipt_date else None,
                "total_amount": float(duplicate.total_amount) if duplicate.total_amount is not None else None,
                "tax_amount": float(duplicate.tax_amount) if duplicate.tax_amount is not None else None,
                "predicted_category": duplicate.predicted_category,
                "category_confidence": duplicate.category_confidence,
                "ocr_confidence": duplicate.ocr_confidence,
                "ocr_engine": duplicate.ocr_engine,
                "line_items": duplicate.line_items_json,
                "status": duplicate.status,
            },
        }

    try:
        scanned = scan_receipt_bytes(raw_bytes)
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc))

    receipt = Receipt(
        user_id=current_user.id,
        filename=filename[:255],
        file_hash=scanned["file_hash"],
        merchant=scanned["merchant"],
        receipt_date=scanned["receipt_date"],
        total_amount=Decimal(str(round(scanned["total_amount"], 2))) if scanned["total_amount"] is not None else None,
        tax_amount=Decimal(str(round(scanned["tax_amount"], 2))) if scanned["tax_amount"] is not None else None,
        predicted_category=scanned["predicted_category"],
        category_confidence=scanned["category_confidence"],
        ocr_confidence=scanned["ocr_confidence"],
        ocr_engine=scanned["ocr_engine"],
        raw_text=scanned["raw_text"],
        line_items_json=scanned["line_items"],
        status=scanned["status"],
    )
    db.add(receipt)
    db.commit()
    db.refresh(receipt)

    return {
        "duplicate_detected": False,
        "message": (
            "Receipt scanned. Please review and confirm details before creating a transaction."
            if receipt.status == "pending_confirmation"
            else "OCR confidence is low or Tesseract OCR binary is unavailable; please verify/enter fields manually before confirming."
        ),
        "receipt": {
            "id": receipt.id,
            "filename": receipt.filename,
            "merchant": receipt.merchant,
            "receipt_date": receipt.receipt_date.isoformat() if receipt.receipt_date else None,
            "total_amount": float(receipt.total_amount) if receipt.total_amount is not None else None,
            "tax_amount": float(receipt.tax_amount) if receipt.tax_amount is not None else None,
            "predicted_category": receipt.predicted_category,
            "category_confidence": receipt.category_confidence,
            "ocr_confidence": receipt.ocr_confidence,
            "ocr_engine": receipt.ocr_engine,
            "line_items": receipt.line_items_json,
            "status": receipt.status,
        },
    }


@router.post("/{receipt_id}/confirm")
def confirm_receipt(
    receipt_id: int,
    payload: ReceiptConfirmRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    receipt = (
        db.query(Receipt)
        .filter(Receipt.id == receipt_id, Receipt.user_id == current_user.id)
        .first()
    )
    if not receipt:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Receipt not found")
    if receipt.status == "confirmed":
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Receipt has already been confirmed into a transaction")

    tx = Transaction(
        user_id=current_user.id,
        type="expense",
        category=payload.category.strip(),
        description=(payload.description or f"Receipt: {payload.merchant}").strip(),
        merchant=payload.merchant.strip(),
        amount=Decimal(str(round(payload.total_amount, 2))),
        date=payload.date,
        receipt_id=receipt.id,
        category_confidence=receipt.category_confidence,
    )
    receipt.merchant = payload.merchant.strip()
    receipt.receipt_date = payload.date
    receipt.total_amount = Decimal(str(round(payload.total_amount, 2)))
    receipt.tax_amount = Decimal(str(round(payload.tax_amount or 0.0, 2)))
    receipt.status = "confirmed"

    db.add(tx)
    db.commit()
    db.refresh(tx)

    return {
        "message": "Receipt confirmed and transaction created",
        "transaction": tx.to_dict(),
    }
