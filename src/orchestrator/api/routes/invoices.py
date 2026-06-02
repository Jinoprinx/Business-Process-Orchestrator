"""API endpoints for uploading, listing, and auditing invoice records."""

from __future__ import annotations

import os
import shutil
from typing import Any, Optional
from fastapi import APIRouter, File, HTTPException, Query, UploadFile

from orchestrator.api.schemas import (
    InvoiceDetailResponse,
    InvoiceListResponse,
    InvoiceStatusUpdateRequest,
)
from orchestrator.database import get_session
from orchestrator.database.repository import OrchestratorRepository
from orchestrator.pipeline import process_invoice

router = APIRouter()

UPLOAD_DIR = "./uploaded_invoices"


def _model_to_response(inv) -> InvoiceDetailResponse:
    """Map DB model InvoiceRecord to Pydantic schema."""
    return InvoiceDetailResponse(
        id=inv.id,
        filename=inv.filename,
        vendor_name=inv.vendor_name or "Unknown Vendor",
        invoice_date=inv.invoice_date,
        total_amount=inv.total_amount,
        tax_amount=inv.tax_amount,
        route=inv.route,
        confidence_score=inv.confidence_score,
        validation_status=inv.validation_status,
        ocr_duration_ms=inv.ocr_duration_ms,
        llm_duration_ms=inv.llm_duration_ms,
        tokens_used=inv.tokens_used,
        estimated_cost_usd=inv.estimated_cost_usd,
        created_at=inv.created_at
    )


@router.post("/invoices/upload", response_model=dict[str, Any], tags=["Invoices"])
async def upload_invoice(file: UploadFile = File(...)):
    """Upload an invoice PDF/image and process it through the smart routing pipeline."""
    # Ensure upload directory exists
    os.makedirs(UPLOAD_DIR, exist_ok=True)
    
    # Save file locally
    file_path = os.path.join(UPLOAD_DIR, file.filename)
    try:
        with open(file_path, "wb") as buffer:
            shutil.copyfileobj(file.file, buffer)
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to write file locally: {e}")
        
    try:
        # Run invoice processor pipeline
        result = await process_invoice(file_path, file.filename)
        return result
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Pipeline execution failed: {e}")


@router.get("/invoices", response_model=InvoiceListResponse, tags=["Invoices"])
async def list_invoices(
    route: Optional[str] = Query(None, description="Filter by route: 'ocr' or 'llm'"),
    status: Optional[str] = Query(None, description="Filter by status: 'approved', 'flagged', 'rejected'"),
    limit: int = Query(50, ge=1, le=100),
    offset: int = Query(0, ge=0),
):
    """Retrieve processed invoice logs with pagination and filters."""
    async with get_session() as session:
        records = await OrchestratorRepository.get_invoices(
            session, route=route, status=status, limit=limit, offset=offset
        )
        total = await OrchestratorRepository.count_invoices(session, route=route, status=status)
        mapped = [_model_to_response(r) for r in records]
        
    return InvoiceListResponse(
        invoices=mapped,
        total=total,
        limit=limit,
        offset=offset
    )


@router.get("/invoices/{invoice_id}", response_model=InvoiceDetailResponse, tags=["Invoices"])
async def get_invoice_detail(invoice_id: str):
    """Retrieve full detail for a single processed invoice log."""
    async with get_session() as session:
        record = await OrchestratorRepository.get_invoice(session, invoice_id)
        if not record:
            raise HTTPException(status_code=404, detail="Invoice log not found")
        return _model_to_response(record)


@router.post("/invoices/{invoice_id}/status", tags=["Invoices"])
async def update_invoice_status(invoice_id: str, body: InvoiceStatusUpdateRequest):
    """Manually audit and resolve a flagged bill to 'approved' or 'rejected'."""
    if body.status not in {"approved", "rejected"}:
        raise HTTPException(status_code=400, detail="Status must be 'approved' or 'rejected'")
        
    async with get_session() as session:
        record = await OrchestratorRepository.get_invoice(session, invoice_id)
        if not record:
            raise HTTPException(status_code=404, detail="Invoice log not found")
            
        record.validation_status = body.status
        return {"status": "success", "invoice_id": invoice_id, "new_status": body.status}
