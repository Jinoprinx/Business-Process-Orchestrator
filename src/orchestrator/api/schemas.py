"""Pydantic schemas for API request and response data models."""

from __future__ import annotations

from datetime import datetime
from typing import Any, Optional
from pydantic import BaseModel


class VendorCreateRequest(BaseModel):
    """Payload to register a new verified vendor."""
    id: str
    name: str
    vat_number: Optional[str] = None
    address: Optional[str] = None


class VendorResponse(BaseModel):
    """Details of a registered verified vendor."""
    id: str
    name: str
    vat_number: Optional[str] = None
    address: Optional[str] = None
    created_at: datetime


class InvoiceDetailResponse(BaseModel):
    """Detailed audit information for a processed invoice."""
    id: str
    filename: str
    vendor_name: str
    invoice_date: Optional[datetime] = None
    total_amount: Optional[float] = None
    tax_amount: Optional[float] = None
    route: str
    confidence_score: float
    validation_status: str
    ocr_duration_ms: float
    llm_duration_ms: float
    tokens_used: int
    estimated_cost_usd: float
    created_at: datetime


class InvoiceListResponse(BaseModel):
    """Paginated list of processed invoices."""
    invoices: list[InvoiceDetailResponse]
    total: int
    limit: int
    offset: int


class InvoiceStatusUpdateRequest(BaseModel):
    """Payload to manually update an invoice status (e.g. approve or reject flagged bills)."""
    status: str  # 'approved', 'rejected'


class FinancialsResponse(BaseModel):
    """Aggregated financial ROI metrics."""
    total_cost_incurred_usd: float
    baseline_cost_usd: float
    dollars_saved_usd: float
    saving_percentage: float


class TelemetryResponse(BaseModel):
    """System speeds and AI confidence levels."""
    average_processing_time_ms: float
    average_confidence_score: float


class AnalyticsResponse(BaseModel):
    """Summarized ROI dashboard telemetry."""
    total_invoices_processed: int
    route_distribution: dict[str, int]
    status_distribution: dict[str, int]
    financials: FinancialsResponse
    telemetry: TelemetryResponse
