"""Integration tests for the FastAPI API endpoints (invoices, vendors, analytics)."""

from __future__ import annotations

import os
import pytest
from httpx import AsyncClient, ASGITransport

from orchestrator.config import get_settings
from orchestrator.database import init_db, close_db
from orchestrator.api import app, seed_default_vendors


@pytest.mark.asyncio
async def test_api_endpoints():
    """Verify that vendors, analytics, and invoice list endpoints operate correctly."""
    # Reset engine from any previous tests
    await close_db()
    
    settings = get_settings()
    test_db = "./orchestrator_api_test.db"
    
    if os.path.exists(test_db):
        try:
            os.remove(test_db)
        except Exception:
            pass
        
    settings.database_url = f"sqlite+aiosqlite:///{test_db}"
    settings.app_mode = "demo"

    try:
        # Initialize test DB schema
        await init_db()
        # Seed default vendors for testing
        await seed_default_vendors()

        # Create AsyncClient with ASGITransport
        transport = ASGITransport(app=app)
        async with AsyncClient(transport=transport, base_url="http://testserver") as ac:
            # 1. Test getting vendors (should include seeded default vendors)
            response = await ac.get("/api/vendors")
            assert response.status_code == 200
            vendors = response.json()
            # Startup lifespan seeds default vendors: Acme Corp, Apex Global, Cyber Systems
            assert len(vendors) == 3
            names = {v["name"] for v in vendors}
            assert "Acme Corp" in names
            assert "Apex Global" in names
            assert "Cyber Systems" in names

            # 2. Test registering a new vendor
            new_vendor_payload = {
                "id": "new_corp",
                "name": "New Ventures Inc",
                "vat_number": "VAT999",
                "address": "404 Main St"
            }
            response = await ac.post("/api/vendors", json=new_vendor_payload)
            assert response.status_code == 200
            saved = response.json()
            assert saved["name"] == "New Ventures Inc"

            # Check that listing now returns 4 vendors
            response = await ac.get("/api/vendors")
            assert len(response.json()) == 4

            # 3. Test analytics endpoint
            response = await ac.get("/api/analytics")
            assert response.status_code == 200
            analytics = response.json()
            assert analytics["total_invoices_processed"] == 0
            assert analytics["financials"]["dollars_saved_usd"] == 0.0

            # 4. Test invoice list endpoint
            response = await ac.get("/api/invoices")
            assert response.status_code == 200
            invoices_data = response.json()
            assert invoices_data["total"] == 0
            assert len(invoices_data["invoices"]) == 0

    finally:
        await close_db()
        # Cleanup database
        if os.path.exists(test_db):
            try:
                os.remove(test_db)
            except Exception:
                pass
