from sqlalchemy.orm import Session

from app.models.entities import Entity
from app.schemas.schemas import CampaignRequest, CampaignResponse
from app.services.gemini_service import generate_campaign_brief


class BusinessAgent:
    """Coordinates agentic workflows for a business or group of entities."""

    def __init__(self, db: Session):
        self.db = db

    def build_campaign(self, req: CampaignRequest) -> CampaignResponse:
        entities = (
            self.db.query(Entity).filter(Entity.id.in_(req.entity_ids)).all()
        )
        if not entities:
            entities = self.db.query(Entity).limit(3).all()

        summaries = [
            {
                "id": e.id,
                "name": e.name,
                "type": e.type,
                "category": e.category,
                "description": e.description[:140],
            }
            for e in entities
        ]
        brief, meta = generate_campaign_brief(
            db=self.db,
            participants_summary=summaries,
            goal=req.goal,
            budget_inr=req.budget_inr,
            agent_id=f"campaign-{entities[0].id}",
            use_mock=req.use_mock,
        )
        return CampaignResponse(
            participants=[e.name for e in entities],
            brief=brief,
            llm_meta=meta,
        )
