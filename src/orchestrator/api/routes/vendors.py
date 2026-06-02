"""API routes for managing verified business vendors."""

from __future__ import annotations

from fastapi import APIRouter, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession

from orchestrator.api.schemas import VendorCreateRequest, VendorResponse
from orchestrator.database import get_session
from orchestrator.database.models import VerifiedVendor
from orchestrator.database.repository import OrchestratorRepository

router = APIRouter()


@router.get("/vendors", response_model=list[VendorResponse], tags=["Vendors"])
async def list_vendors():
    """Retrieve all registered vendors in the system."""
    async with get_session() as session:
        vendors = await OrchestratorRepository.get_vendors(session)
        return [
            VendorResponse(
                id=v.id,
                name=v.name,
                vat_number=v.vat_number,
                address=v.address,
                created_at=v.created_at,
            )
            for v in vendors
        ]


@router.post("/vendors", response_model=VendorResponse, tags=["Vendors"])
async def create_vendor(body: VendorCreateRequest):
    """Register a new trusted vendor in the database to prevent billing fraud."""
    async with get_session() as session:
        # Check if vendor already exists by name
        existing = await OrchestratorRepository.get_vendor_by_name(session, body.name)
        if existing:
            raise HTTPException(status_code=400, detail="A vendor with this name is already registered")

        new_vendor = VerifiedVendor(
            id=body.id,
            name=body.name,
            vat_number=body.vat_number,
            address=body.address,
        )
        await OrchestratorRepository.save_vendor(session, new_vendor)
        await session.commit()
        
        # Re-fetch or refresh to get the created_at timestamp
        saved_vendor = await session.get(VerifiedVendor, new_vendor.id)
        return VendorResponse(
            id=saved_vendor.id,
            name=saved_vendor.name,
            vat_number=saved_vendor.vat_number,
            address=saved_vendor.address,
            created_at=saved_vendor.created_at,
        )
