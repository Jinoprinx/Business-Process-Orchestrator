"""FastAPI Application setup, routing, CORS configuration, and db lifespan seeding."""

from __future__ import annotations

from contextlib import asynccontextmanager
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from orchestrator.config import get_settings
from orchestrator.database import init_db, get_session
from orchestrator.database.models import VerifiedVendor
from orchestrator.database.repository import OrchestratorRepository
from orchestrator.logging import get_logger
from orchestrator.api.routes.invoices import router as invoices_router
from orchestrator.api.routes.vendors import router as vendors_router
from orchestrator.api.routes.analytics import router as analytics_router

logger = get_logger(__name__)


async def seed_default_vendors() -> None:
    """Pre-populate the database with authorized business vendors."""
    default_vendors = [
        VerifiedVendor(id="acme_corp", name="Acme Corp", vat_number="VAT10001", address="123 Industrial Rd, Suite A"),
        VerifiedVendor(id="apex_global", name="Apex Global", vat_number="VAT10002", address="456 Commerce Blvd, Floor 12"),
        VerifiedVendor(id="cyber_systems", name="Cyber Systems", vat_number="VAT10003", address="789 Technology Way, Room 404"),
    ]
    async with get_session() as session:
        for vendor in default_vendors:
            existing = await OrchestratorRepository.get_vendor_by_name(session, vendor.name)
            if not existing:
                await OrchestratorRepository.save_vendor(session, vendor)
                logger.info("seeded_default_vendor", name=vendor.name)
        await session.commit()


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Lifecycle events manager for FastAPI startup and shutdown operations."""
    logger.info("application_startup_initiated")
    # Initialize DB schemas
    await init_db()
    # Seed default vendors for seamless demonstration/testing
    await seed_default_vendors()
    yield
    logger.info("application_shutdown_initiated")


def create_app() -> FastAPI:
    """App factory initializing routing policies, CORS protocols, and documentation headers."""
    settings = get_settings()
    app = FastAPI(
        title="Business Process Orchestrator API",
        description="Smart document routing and ROI metrics extraction service.",
        version="1.0.0",
        lifespan=lifespan,
    )

    # Enable CORS for next.js dashboard integration
    app.add_middleware(
        CORSMiddleware,
        allow_origins=["*"],  # In production, specify the actual dashboard URI
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    # Register API endpoints
    app.include_router(invoices_router, prefix="/api")
    app.include_router(vendors_router, prefix="/api")
    app.include_router(analytics_router, prefix="/api")

    return app


app = create_app()
