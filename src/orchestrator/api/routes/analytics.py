"""API routes for compiling cost savings and pipeline telemetry."""

from __future__ import annotations

from fastapi import APIRouter
from orchestrator.api.schemas import AnalyticsResponse
from orchestrator.database import get_session
from orchestrator.database.repository import OrchestratorRepository

router = APIRouter()


@router.get("/analytics", response_model=AnalyticsResponse, tags=["Analytics"])
async def get_analytics():
    """Retrieve cost benefit analysis and operational routing metrics."""
    async with get_session() as session:
        data = await OrchestratorRepository.get_financial_analytics(session)
        return AnalyticsResponse(
            total_invoices_processed=data["total_invoices_processed"],
            route_distribution=data["route_distribution"],
            status_distribution=data["status_distribution"],
            financials=data["financials"],
            telemetry=data["telemetry"],
        )
