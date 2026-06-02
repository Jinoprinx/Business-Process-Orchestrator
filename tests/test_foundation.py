"""Foundation verification tests for database models, repos, and ROI calculations."""

from __future__ import annotations

import asyncio
import os
import shutil

import pytest

from orchestrator.config import get_settings
from orchestrator.database import get_session, init_db, close_db
from orchestrator.database.models import InvoiceRecord, VerifiedVendor
from orchestrator.database.repository import OrchestratorRepository


@pytest.mark.asyncio
async def test_db_and_roi_calculations():
    """Verify schema migrations, record storage, and ROI mathematical accuracy."""
    await close_db()
    
    settings = get_settings()
    assert settings.app_mode == "demo"
    assert settings.api_port == 8002

    test_db = "./orchestrator_test.db"
    if os.path.exists(test_db):
        try:
            os.remove(test_db)
        except Exception:
            pass
        
    settings.database_url = f"sqlite+aiosqlite:///{test_db}"


    try:
        # 1. Initialize schema
        await init_db()
        assert os.path.exists(test_db), "SQLite test database file was not created"

        async with get_session() as session:
            # 2. Seed verified vendors
            v1 = VerifiedVendor(id="acme_corp", name="Acme Corp", vat_number="VAT12345")
            v2 = VerifiedVendor(id="apex_global", name="Apex Global", vat_number="VAT67890")
            await OrchestratorRepository.save_vendor(session, v1)
            await OrchestratorRepository.save_vendor(session, v2)
            
            # 3. Create test invoice entries
            # Invoice A: Routed to OCR (Free)
            inv_a = InvoiceRecord(
                id="inv-test-a",
                filename="acme_utility_bill.pdf",
                vendor_name="Acme Corp",
                total_amount=150.00,
                route="ocr",
                confidence_score=0.95,
                validation_status="approved",
                ocr_duration_ms=450.0,
                estimated_cost_usd=0.0000
            )
            # Invoice B: Routed to AI (Expensive)
            inv_b = InvoiceRecord(
                id="inv-test-b",
                filename="messy_handwritten_apex_invoice.png",
                vendor_name="Apex Global",
                total_amount=1250.00,
                route="llm",
                confidence_score=0.72,
                validation_status="approved",
                ocr_duration_ms=520.0,
                llm_duration_ms=1200.0,
                tokens_used=4200,
                estimated_cost_usd=0.0450
            )
            await OrchestratorRepository.save_invoice(session, inv_a)
            await OrchestratorRepository.save_invoice(session, inv_b)

        # 4. Fetch metrics and verify ROI savings
        async with get_session() as session:
            analytics = await OrchestratorRepository.get_financial_analytics(session)
            
            assert analytics["total_invoices_processed"] == 2
            assert analytics["route_distribution"]["ocr"] == 1
            assert analytics["route_distribution"]["llm"] == 1
            
            financials = analytics["financials"]
            assert financials["total_cost_incurred_usd"] == 0.0450
            # Baseline = 2 invoices * $0.10 baseline cost = $0.20
            assert financials["baseline_cost_usd"] == 0.20
            # Saved = $0.20 baseline - $0.0450 actual = $0.1550 -> rounds to 0.16
            assert financials["dollars_saved_usd"] == 0.16
            
            # List query
            invoices = await OrchestratorRepository.get_invoices(session)
            assert len(invoices) == 2
            assert invoices[0].id in {"inv-test-a", "inv-test-b"}
            
            vendors = await OrchestratorRepository.get_vendors(session)
            assert len(vendors) == 2
            assert vendors[0].name == "Acme Corp"

    finally:
        await close_db()
        # Cleanup
        if os.path.exists(test_db):
            try:
                os.remove(test_db)
            except Exception:
                pass

