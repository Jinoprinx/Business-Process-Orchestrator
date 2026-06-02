"""SQLAlchemy database models for invoice records and vendor registries."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

from sqlalchemy import Column, DateTime, Float, Integer, String, Text
from sqlalchemy.orm import DeclarativeBase


class Base(DeclarativeBase):
    """Abstract base class for all database tables."""
    pass


class InvoiceRecord(Base):
    """Represents an audit log entry for a processed invoice."""
    
    __tablename__ = "invoice_records"

    id = Column(String(50), primary_key=True, index=True)
    filename = Column(String(255), nullable=False)
    vendor_name = Column(String(255), nullable=True)
    invoice_date = Column(DateTime, nullable=True)
    total_amount = Column(Float, nullable=True)
    tax_amount = Column(Float, nullable=True)
    
    # Process Metrics
    route = Column(String(50), default="ocr")  # 'ocr', 'llm', 'flagged'
    confidence_score = Column(Float, default=1.0)  # 0.0 to 1.0
    validation_status = Column(String(50), default="approved")  # 'approved', 'flagged', 'rejected'
    
    # Telemetry and Financial Audit
    ocr_duration_ms = Column(Float, default=0.0)
    llm_duration_ms = Column(Float, default=0.0)
    tokens_used = Column(Integer, default=0)
    estimated_cost_usd = Column(Float, default=0.0)
    
    raw_text = Column(Text, nullable=True)
    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc))


class VerifiedVendor(Base):
    """Registry of known trusted vendors for verification and fraud checks."""
    
    __tablename__ = "verified_vendors"

    id = Column(String(50), primary_key=True, index=True)  # slug (e.g. acme_corp)
    name = Column(String(255), nullable=False, unique=True)
    vat_number = Column(String(100), nullable=True)
    address = Column(String(255), nullable=True)
    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc))
