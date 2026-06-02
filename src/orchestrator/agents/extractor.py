"""Agent node for extracting invoice structures from messy text via LLM API."""

from __future__ import annotations

import json
from typing import Any

from orchestrator.integrations.llm_client import LLMClient
from orchestrator.logging import get_logger

logger = get_logger(__name__)


async def extract_invoice_details_via_llm(
    raw_text: str,
    filename: str
) -> dict[str, Any]:
    """Parse noisy text documents using the LLM agent.
    
    Returns a dictionary containing:
        - "vendor_name": str | None
        - "invoice_date": str | None
        - "total_amount": float | None
        - "tax_amount": float | None
        - "tokens_used": int
        - "estimated_cost_usd": float
    """
    logger.info("llm_extraction_agent_started", filename=filename)
    
    system_prompt = (
        "You are an expert financial auditor and database extraction agent. Your job is to read "
        "noisy, messy text outputs (representing scanned invoices or OCR bills) and extract "
        "structured billing entities.\n\n"
        "FIELDS TO EXTRACT:\n"
        "- vendor_name: The company or seller billing the invoice. Format as clean text.\n"
        "- invoice_date: The date of the transaction. Try to format as standard YYYY-MM-DD. Return null if not found.\n"
        "- total_amount: The absolute total amount due / total price charged. Do not include tax inside total if listed separately, just capture the absolute final total bill. Return as float number.\n"
        "- tax_amount: If sales tax, VAT, or service charge is listed, write only the tax subtotal. Return as float.\n\n"
        "RULES:\n"
        "- Extract values exactly as they are. Do not calculate totals or make assumptions.\n"
        "- If a field is missing, set its value to null.\n"
        "- Output MUST match the requested JSON schema structure exactly."
    )
    
    prompt = (
        f"Read this raw invoice text from file '{filename}' and extract the values:\n\n"
        f"--- RAW TEXT START ---\n"
        f"{raw_text}\n"
        f"--- RAW TEXT END ---\n"
    )
    
    schema = {
        "type": "object",
        "properties": {
            "vendor_name": {"type": ["string", "null"]},
            "invoice_date": {"type": ["string", "null"]},
            "total_amount": {"type": ["number", "null"]},
            "tax_amount": {"type": ["number", "null"]}
        },
        "required": ["vendor_name", "invoice_date", "total_amount", "tax_amount"]
    }
    
    llm = LLMClient()
    response = await llm.extract_structured_json(
        prompt=prompt,
        system_instruction=system_prompt,
        response_schema=schema,
        agent_name="invoice_extractor"
    )
    
    try:
        data = json.loads(response.content)
    except json.JSONDecodeError:
        logger.error("llm_returned_invalid_json_payload", content=response.content)
        data = {
            "vendor_name": None,
            "invoice_date": None,
            "total_amount": None,
            "tax_amount": None
        }
        
    # Inject token telemetry directly into data
    data["tokens_used"] = response.usage.total_tokens
    data["estimated_cost_usd"] = response.usage.cost_usd
    
    logger.info(
        "llm_extraction_agent_completed",
        vendor=data.get("vendor_name"),
        total=data.get("total_amount"),
        cost=data.get("estimated_cost_usd")
    )
    
    return data
