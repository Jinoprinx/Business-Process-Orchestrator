"""Simulation script to seed the database with realistic historical invoice logs and ROI analytics."""

from __future__ import annotations

import asyncio
import os
import random
from datetime import datetime, timedelta

from orchestrator.config import get_settings
from orchestrator.database import init_db, get_session, close_db
from orchestrator.database.models import InvoiceRecord, VerifiedVendor
from orchestrator.database.repository import OrchestratorRepository
from orchestrator.logging import get_logger

logger = get_logger(__name__)


async def seed_historical_data() -> None:
    """Seed the database with 50+ invoices spanning the last 15 days to pre-populate charts."""
    logger.info("starting_historical_data_simulation")
    
    # Target database file (make sure it matches local development settings)
    settings = get_settings()
    logger.info("using_database_url", url=settings.database_url)

    # 1. Initialize schema
    await init_db()

    async with get_session() as session:
        # 2. Seed verified vendors first
        vendors = [
            VerifiedVendor(id="acme_corp", name="Acme Corp", vat_number="VAT10001", address="123 Industrial Rd, Suite A"),
            VerifiedVendor(id="apex_global", name="Apex Global", vat_number="VAT10002", address="456 Commerce Blvd, Floor 12"),
            VerifiedVendor(id="cyber_systems", name="Cyber Systems", vat_number="VAT10003", address="789 Technology Way, Room 404"),
        ]
        for v in vendors:
            existing = await OrchestratorRepository.get_vendor_by_name(session, v.name)
            if not existing:
                await OrchestratorRepository.save_vendor(session, v)
        
        await session.commit()

        # 3. Check if we already have invoice records. If so, skip seeding to avoid duplicate clutter
        existing_count = await OrchestratorRepository.count_invoices(session)
        if existing_count > 0:
            logger.info("database_already_contains_records_skipping_seeding", count=existing_count)
            return

        # 4. Generate 55 historical invoices spread across the last 15 days
        now = datetime.utcnow()
        filenames_ocr = [
            "acme_utility_bill_{}.pdf",
            "acme_raw_materials_{}.pdf",
            "cyber_systems_monthly_license_{}.pdf",
            "cyber_systems_hardware_delivery_{}.pdf"
        ]
        filenames_llm_pdf = [
            "apex_consulting_invoice_{}.pdf",
            "apex_subcontractor_timesheet_{}.pdf"
        ]
        filenames_llm_img = [
            "messy_receipt_apex_{}.png",
            "blurry_hardware_bill_{}.jpg"
        ]

        # Total invoice count to create
        total_seeded = 0

        for i in range(55):
            days_ago = random.randint(0, 15)
            created_at = now - timedelta(days=days_ago, hours=random.randint(0, 23), minutes=random.randint(0, 59))
            
            # 70% OCR (cheap, clean text), 30% LLM (messy format or images)
            rand_val = random.random()
            
            if rand_val < 0.70:
                # OCR Route
                vendor = random.choice(["Acme Corp", "Cyber Systems"])
                filename_tmpl = random.choice(filenames_ocr)
                filename = filename_tmpl.format(i)
                total_amount = round(random.uniform(50.0, 850.0), 2)
                tax_amount = round(total_amount * 0.1, 2)
                route = "ocr"
                confidence = 1.0
                status = "approved"
                ocr_dur = random.uniform(250.0, 550.0)
                llm_dur = 0.0
                tokens = 0
                cost = 0.0
            else:
                # LLM Route (Low-confidence PDF layout or Image files)
                is_img = random.choice([True, False])
                vendor = random.choice(["Apex Global", "Acme Corp", "Cyber Systems", "Unknown Scammer LLC"])
                
                if is_img:
                    filename_tmpl = random.choice(filenames_llm_img)
                else:
                    filename_tmpl = random.choice(filenames_llm_pdf)
                
                filename = filename_tmpl.format(i)
                total_amount = round(random.uniform(200.0, 2500.0), 2)
                tax_amount = round(total_amount * 0.1, 2)
                route = "llm"
                confidence = round(random.uniform(0.4, 0.89), 2)
                
                # Check status based on vendor validity
                if vendor == "Unknown Scammer LLC":
                    status = "flagged"
                else:
                    status = "approved"
                    
                ocr_dur = random.uniform(300.0, 600.0)
                llm_dur = random.uniform(900.0, 2100.0)
                
                # Model pricing parameters for GPT-4o-mini
                tokens = random.randint(1100, 1600)
                input_tokens = int(tokens * 0.8)
                output_tokens = int(tokens * 0.2)
                cost = round(((input_tokens / 1_000_000) * 0.15) + ((output_tokens / 1_000_000) * 0.60), 5)

            inv_record = InvoiceRecord(
                id=f"inv-seed-{i:03d}",
                filename=filename,
                vendor_name=vendor,
                invoice_date=created_at - timedelta(days=2),
                total_amount=total_amount,
                tax_amount=tax_amount,
                route=route,
                confidence_score=confidence,
                validation_status=status,
                ocr_duration_ms=ocr_dur,
                llm_duration_ms=llm_dur,
                tokens_used=tokens,
                estimated_cost_usd=cost,
                raw_text="[Simulated Extracted Invoice Text Streams]" if route == "ocr" else None,
                created_at=created_at
            )
            
            await OrchestratorRepository.save_invoice(session, inv_record)
            total_seeded += 1

        await session.commit()
        logger.info("historical_data_simulation_completed", seeded_count=total_seeded)


async def main() -> None:
    """Run seed simulation."""
    try:
        await seed_historical_data()
    finally:
        await close_db()


if __name__ == "__main__":
    asyncio.run(main())
