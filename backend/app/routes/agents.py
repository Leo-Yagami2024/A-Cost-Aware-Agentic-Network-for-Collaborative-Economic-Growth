from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.agents.business_agent import BusinessAgent
from app.database import get_db
from app.schemas.schemas import (
    CampaignRequest,
    CampaignResponse,
    DemandEventRequest,
    DemandEventResponse,
    NegotiateRequest,
    NegotiateResponse,
    ProcurementPoolOut,
    ProcureRequest,
)
from app.services.negotiation import run_negotiation
from app.services.procurement import (
    create_collective_procurement_pool,
    handle_demand_event,
)

router = APIRouter(tags=["Agents & Coordination"])


@router.post("/agents/negotiate", response_model=NegotiateResponse)
def negotiate(payload: NegotiateRequest, db: Session = Depends(get_db)):
    try:
        return run_negotiation(db, payload)
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc))


@router.post("/agents/procure", response_model=ProcurementPoolOut)
def procure(payload: ProcureRequest, db: Session = Depends(get_db)):
    return create_collective_procurement_pool(db, payload)


@router.post("/events/demand", response_model=DemandEventResponse)
def demand_event(payload: DemandEventRequest, db: Session = Depends(get_db)):
    try:
        return handle_demand_event(db, payload)
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc))


@router.post("/campaigns", response_model=CampaignResponse)
def create_campaign(payload: CampaignRequest, db: Session = Depends(get_db)):
    agent = BusinessAgent(db)
    return agent.build_campaign(payload)
