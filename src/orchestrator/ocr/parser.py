"""Deterministic OCR and text parsing module using pdfplumber and regex."""

from __future__ import annotations

import re
from typing import Any
import pdfplumber

from orchestrator.logging import get_logger

logger = get_logger(__name__)


def extract_raw_text(file_path: str) -> str:
    """Extract raw text from PDF and TXT files. Returns empty string for images to trigger LLM escalation."""
    if file_path.lower().endswith((".png", ".jpg", ".jpeg")):
        logger.info("image_format_detected_skipping_deterministic_ocr", file_path=file_path)
        return ""
        
    if file_path.lower().endswith(".txt"):
        try:
            with open(file_path, "r", encoding="utf-8") as f:
                return f.read().strip()
        except Exception as e:
            logger.warning("text_file_reading_failed_falling_back_to_llm", file_path=file_path, error=str(e))
            return ""
            
    try:
        text = ""
        with pdfplumber.open(file_path) as pdf:
            for page in pdf.pages:
                extracted = page.extract_text()
                if extracted:
                    text += extracted + "\n"
        return text.strip()
    except Exception as e:
        logger.warning("pdf_extraction_failed_falling_back_to_llm", file_path=file_path, error=str(e))
        return ""


def parse_invoice_deterministic(text: str) -> dict[str, Any]:
    """Parse text using regex patterns to find Vendor, Date, Total, and Tax."""
    data: dict[str, Any] = {
        "vendor_name": None,
        "invoice_date": None,
        "total_amount": None,
        "tax_amount": None,
    }
    
    if not text:
        return data

    # 1. Vendor Name detection (looking for pre-seeded names or generic keywords)
    # Common invoice patterns: "Vendor: Name", "From: Name", "Seller: Name"
    vendor_patterns = [
        r"Vendor:\s*([A-Za-z0-9\s&]+)",
        r"From:\s*([A-Za-z0-9\s&]+)",
        r"Company:\s*([A-Za-z0-9\s&]+)",
        r"Invoice\s+from\s+([A-Za-z0-9\s&]+)"
    ]
    for pattern in vendor_patterns:
        match = re.search(pattern, text, re.IGNORECASE)
        if match:
            data["vendor_name"] = match.group(1).strip()
            break
            
    # Fallback to search first line as possible vendor if no keyword matches
    if not data["vendor_name"]:
        first_line = text.split("\n")[0].strip()
        if len(first_line) > 2 and "invoice" not in first_line.lower():
            data["vendor_name"] = first_line

    # 2. Date parsing (e.g. YYYY-MM-DD or MM/DD/YYYY)
    date_pattern = r"\b(\d{4}-\d{2}-\d{2}|\d{2}/\d{2}/\d{4})\b"
    match = re.search(date_pattern, text)
    if match:
        data["invoice_date"] = match.group(1).strip()

    # 3. Total Amount parsing
    total_patterns = [
        r"Total\s+Due:\s*\$?([\d,\.]+)",
        r"Total:\s*\$?([\d,\.]+)",
        r"Amount\s+Due:\s*\$?([\d,\.]+)",
        r"Balance\s+Due:\s*\$?([\d,\.]+)"
    ]
    for pattern in total_patterns:
        match = re.search(pattern, text, re.IGNORECASE)
        if match:
            try:
                # Remove commas and convert to float
                val = float(match.group(1).replace(",", ""))
                data["total_amount"] = val
                break
            except ValueError:
                pass

    # 4. Tax/VAT parsing
    tax_patterns = [
        r"Tax:\s*\$?([\d,\.]+)",
        r"VAT:\s*\$?([\d,\.]+)",
        r"Sales\s+Tax:\s*\$?([\d,\.]+)"
    ]
    for pattern in tax_patterns:
        match = re.search(pattern, text, re.IGNORECASE)
        if match:
            try:
                val = float(match.group(1).replace(",", ""))
                data["tax_amount"] = val
                break
            except ValueError:
                pass

    return data


def get_routing_confidence(data: dict[str, Any]) -> float:
    """Calculate confidence score of deterministic parser.
    
    Confidence values:
    - 1.0 (100%): Both Vendor Name and Total Amount are successfully parsed.
    - 0.5 (50%): Only one key field is parsed (triggers escalation).
    - 0.0 (0%): Neither field is parsed (triggers escalation).
    """
    has_vendor = data.get("vendor_name") is not None
    has_total = data.get("total_amount") is not None
    
    if has_vendor and has_total:
        return 1.0
    elif has_vendor or has_total:
        return 0.5
    else:
        return 0.0
