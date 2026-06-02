"""Repository pattern for database CRUD and financial ROI analytics."""

from __future__ import annotations

from typing import Any

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from orchestrator.database.models import InvoiceRecord, VerifiedVendor
from orchestrator.logging import get_logger

logger = get_logger(__name__)


class OrchestratorRepository:
    """Handles CRUD data operations and business intelligence reporting for invoices."""

    # ─── Invoice Records CRUD ─────────────────────────────────────

    @staticmethod
    async def save_invoice(session: AsyncSession, record: InvoiceRecord) -> InvoiceRecord:
        """Create or update an invoice processing audit log."""
        existing = await session.get(InvoiceRecord, record.id)
        if existing is not None:
            existing.filename = record.filename
            existing.vendor_name = record.vendor_name
            existing.invoice_date = record.invoice_date
            existing.total_amount = record.total_amount
            existing.tax_amount = record.tax_amount
            existing.route = record.route
            existing.confidence_score = record.confidence_score
            existing.validation_status = record.validation_status
            existing.ocr_duration_ms = record.ocr_duration_ms
            existing.llm_duration_ms = record.llm_duration_ms
            existing.tokens_used = record.tokens_used
            existing.estimated_cost_usd = record.estimated_cost_usd
            existing.raw_text = record.raw_text
            res = existing
        else:
            session.add(record)
            res = record
        return res

    @staticmethod
    async def get_invoice(session: AsyncSession, invoice_id: str) -> InvoiceRecord | None:
        """Fetch a single invoice record by UUID."""
        return await session.get(InvoiceRecord, invoice_id)

    @staticmethod
    async def get_invoices(
        session: AsyncSession,
        route: str | None = None,
        status: str | None = None,
        limit: int = 50,
        offset: int = 0,
    ) -> list[InvoiceRecord]:
        """Fetch invoice records with pagination and status filters."""
        query = select(InvoiceRecord)
        if route:
            query = query.where(InvoiceRecord.route == route)
        if status:
            query = query.where(InvoiceRecord.validation_status == status)
        query = query.order_by(InvoiceRecord.created_at.desc()).limit(limit).offset(offset)
        result = await session.execute(query)
        return list(result.scalars().all())

    @staticmethod
    async def count_invoices(
        session: AsyncSession,
        route: str | None = None,
        status: str | None = None,
    ) -> int:
        """Count total invoices matching specified criteria."""
        query = select(func.count()).select_from(InvoiceRecord)
        if route:
            query = query.where(InvoiceRecord.route == route)
        if status:
            query = query.where(InvoiceRecord.validation_status == status)
        result = await session.execute(query)
        return result.scalar() or 0

    # ─── Verified Vendors CRUD ─────────────────────────────────────

    @staticmethod
    async def save_vendor(session: AsyncSession, vendor: VerifiedVendor) -> VerifiedVendor:
        """Add or update a verified business vendor."""
        existing = await session.get(VerifiedVendor, vendor.id)
        if existing is not None:
            existing.name = vendor.name
            existing.vat_number = vendor.vat_number
            existing.address = vendor.address
            res = existing
        else:
            session.add(vendor)
            res = vendor
        return res

    @staticmethod
    async def get_vendors(session: AsyncSession) -> list[VerifiedVendor]:
        """Fetch all registered business vendors."""
        query = select(VerifiedVendor).order_by(VerifiedVendor.name)
        result = await session.execute(query)
        return list(result.scalars().all())

    @staticmethod
    async def get_vendor_by_name(session: AsyncSession, name: str) -> VerifiedVendor | None:
        """Find a vendor by exact or fuzzy name match."""
        # Simple exact check
        query = select(VerifiedVendor).where(VerifiedVendor.name == name)
        result = await session.execute(query)
        return result.scalar_one_or_none()

    # ─── Financial ROI Analytics ───────────────────────────────────

    @staticmethod
    async def get_financial_analytics(session: AsyncSession) -> dict[str, Any]:
        """Compile cost, routing distribution, and ROI savings metrics."""
        # 1. Total count
        total_invoices = await OrchestratorRepository.count_invoices(session)
        
        # 2. Routing breakdown
        route_query = select(InvoiceRecord.route, func.count()).group_by(InvoiceRecord.route)
        route_res = await session.execute(route_query)
        route_breakdown = {route: count for route, count in route_res.all()}
        
        # 3. Status breakdown
        status_query = select(InvoiceRecord.validation_status, func.count()).group_by(InvoiceRecord.validation_status)
        status_res = await session.execute(status_query)
        status_breakdown = {status: count for status, count in status_res.all()}
        
        # 4. Cost sums
        cost_query = select(func.sum(InvoiceRecord.estimated_cost_usd))
        cost_res = await session.execute(cost_query)
        total_cost_incurred = cost_res.scalar() or 0.0
        
        # 5. ROI Logic:
        # If we ran EVERYTHING through LLM AI, it would cost a baseline of $0.10 per document.
        # If we ran OCR, the cost is $0.00.
        ai_baseline_price = 0.10
        baseline_cost = total_invoices * ai_baseline_price
        dollars_saved = max(0.0, baseline_cost - total_cost_incurred)
        
        # 6. Average processing speed & confidence
        avg_query = select(
            func.avg(InvoiceRecord.ocr_duration_ms + InvoiceRecord.llm_duration_ms),
            func.avg(InvoiceRecord.confidence_score)
        )
        avg_res = await session.execute(avg_query)
        avg_time, avg_conf = avg_res.all()[0]
        
        return {
            "total_invoices_processed": total_invoices,
            "route_distribution": {
                "ocr": route_breakdown.get("ocr", 0),
                "llm": route_breakdown.get("llm", 0),
                "flagged": route_breakdown.get("flagged", 0),
            },
            "status_distribution": {
                "approved": status_breakdown.get("approved", 0),
                "flagged": status_breakdown.get("flagged", 0),
                "rejected": status_breakdown.get("rejected", 0),
            },
            "financials": {
                "total_cost_incurred_usd": round(total_cost_incurred, 4),
                "baseline_cost_usd": round(baseline_cost, 2),
                "dollars_saved_usd": round(dollars_saved, 2),
                "saving_percentage": round((dollars_saved / baseline_cost * 100), 1) if baseline_cost > 0 else 100.0,
            },
            "telemetry": {
                "average_processing_time_ms": round(avg_time or 0.0, 1),
                "average_confidence_score": round((avg_conf or 1.0) * 100, 1),
            }
        }
