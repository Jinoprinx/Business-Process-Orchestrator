"""Orchestrator pipeline coordinating deterministic parsing, LLM escalation, and vendor validation."""

from __future__ import annotations

import time
import uuid
from datetime import datetime
from typing import Any

from orchestrator.ocr.parser import extract_raw_text, parse_invoice_deterministic, get_routing_confidence
from orchestrator.agents.extractor import extract_invoice_details_via_llm
from orchestrator.database import get_session
from orchestrator.database.models import InvoiceRecord
from orchestrator.database.repository import OrchestratorRepository
from orchestrator.logging import get_logger

logger = get_logger(__name__)


async def process_invoice(file_path: str, filename: str) -> dict[str, Any]:
    """Orchestrate invoice document routing, extraction, validation, and analytics tracking."""
    logger.info("processing_invoice_started", file=filename)
    start_time = time.time()
    
    # 1. Deterministic OCR text extraction
    ocr_start = time.time()
    raw_text = extract_raw_text(file_path)
    ocr_duration = (time.time() - ocr_start) * 1000.0
    
    # 2. Attempt deterministic parsing
    parsed_data = parse_invoice_deterministic(raw_text)
    confidence = get_routing_confidence(parsed_data)
    
    # Placeholders for telemetry
    route = "ocr"
    llm_duration = 0.0
    tokens_used = 0
    cost_usd = 0.0
    final_data = parsed_data
    
    # 3. Escalation Gate: If confidence < 1.0 (some keys missed or empty text), route to LLM
    if confidence < 1.0:
        logger.info("escalating_to_llm_agent_low_confidence", filename=filename, confidence=confidence)
        route = "llm"
        
        llm_start = time.time()
        # Fallback to LLM structured parser
        llm_data = await extract_invoice_details_via_llm(
            raw_text=raw_text or f"[Scanned/Image file: {filename}]",
            filename=filename
        )
        llm_duration = (time.time() - llm_start) * 1000.0
        
        # Populate final variables from agent output
        final_data = {
            "vendor_name": llm_data.get("vendor_name"),
            "invoice_date": llm_data.get("invoice_date"),
            "total_amount": llm_data.get("total_amount"),
            "tax_amount": llm_data.get("tax_amount"),
        }
        tokens_used = llm_data.get("tokens_used", 0)
        cost_usd = llm_data.get("estimated_cost_usd", 0.0)
    else:
        logger.info("routing_successful_via_deterministic_ocr", filename=filename)

    # 4. Convert parsed date string to datetime object if possible
    invoice_date_obj = None
    date_str = final_data.get("invoice_date")
    if date_str:
        for fmt in ("%Y-%m-%d", "%m/%d/%Y", "%d/%m/%Y"):
            try:
                invoice_date_obj = datetime.strptime(date_str, fmt)
                break
            except ValueError:
                pass
                
    # 5. Database Save and Vendor Authentication Gate
    invoice_id = f"inv-{uuid.uuid4().hex[:8]}"
    validation_status = "approved"
    vendor_name = final_data.get("vendor_name")
    
    async with get_session() as session:
        if vendor_name:
            # Check if vendor matches our list of verified entities
            vendor_record = await OrchestratorRepository.get_vendor_by_name(session, vendor_name)
            if not vendor_record:
                logger.warning("unregistered_vendor_flagged_for_review", vendor=vendor_name)
                validation_status = "flagged"
        else:
            validation_status = "flagged"
            
        # Create InvoiceRecord DB entity
        record = InvoiceRecord(
            id=invoice_id,
            filename=filename,
            vendor_name=vendor_name or "Unknown Vendor",
            invoice_date=invoice_date_obj,
            total_amount=final_data.get("total_amount"),
            tax_amount=final_data.get("tax_amount"),
            route=route,
            confidence_score=confidence,
            validation_status=validation_status,
            ocr_duration_ms=ocr_duration,
            llm_duration_ms=llm_duration,
            tokens_used=tokens_used,
            estimated_cost_usd=cost_usd,
            raw_text=raw_text
        )
        
        await OrchestratorRepository.save_invoice(session, record)
        
    duration = (time.time() - start_time) * 1000.0
    logger.info(
        "processing_invoice_completed",
        id=invoice_id,
        route=route,
        status=validation_status,
        duration_ms=round(duration, 1)
    )
    
    return {
        "invoice_id": invoice_id,
        "filename": filename,
        "vendor_name": vendor_name or "Unknown Vendor",
        "route": route,
        "confidence_score": confidence,
        "validation_status": validation_status,
        "cost_usd": cost_usd,
        "duration_ms": duration
    }
