from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.database import get_db
from app.models.entities import Attribute, Entity
from app.schemas.schemas import (
    BusinessCreateRequest,
    BusinessOnboardResponse,
    EntityOut,
)
from app.services.gemini_service import extract_business_profile
from app.services.matchmaking import create_virtual_edges_for_entity, rank_matches

router = APIRouter(tags=["Businesses"])


@router.get("/businesses", response_model=list[EntityOut])
def list_businesses(db: Session = Depends(get_db)):
    return db.query(Entity).order_by(Entity.id.asc()).all()


@router.post("/businesses", response_model=BusinessOnboardResponse)
def onboard_business(
    payload: BusinessCreateRequest, db: Session = Depends(get_db)
):
    profile, llm_meta = extract_business_profile(
        db=db,
        description=payload.description,
        category_hint=payload.category,
        agent_id="onboard-profiler",
        use_mock=payload.use_mock,
    )

    resolved_category = (
        payload.category
        if payload.category and payload.category != "general"
        else profile.business_type
    )

    entity = Entity(
        name=payload.name,
        type=payload.type,
        category=resolved_category,
        description=payload.description,
        lat=payload.lat,
        lng=payload.lng,
        price_tier=payload.price_tier,
        monthly_spend=payload.monthly_spend,
        rating=4.3,
        owner_name=payload.owner_name or "Local Owner",
        phone=payload.phone or "+91-9800000000",
    )
    db.add(entity)
    db.commit()
    db.refresh(entity)

    # Save confirmed & inferred attributes
    attr_rows: list[Attribute] = []
    for p in profile.confirmed_products:
        attr_rows.append(
            Attribute(entity_id=entity.id, key="product", value=p, is_confirmed=True)
        )
    for p in profile.inferred_products:
        attr_rows.append(
            Attribute(entity_id=entity.id, key="product", value=p, is_confirmed=False)
        )
    for intent in profile.confirmed_intents:
        attr_rows.append(
            Attribute(
                entity_id=entity.id,
                key="customer_intent",
                value=intent,
                is_confirmed=True,
            )
        )
    for intent in profile.inferred_intents:
        attr_rows.append(
            Attribute(
                entity_id=entity.id,
                key="customer_intent",
                value=intent,
                is_confirmed=False,
            )
        )
    for partner in profile.potential_partners:
        attr_rows.append(
            Attribute(
                entity_id=entity.id,
                key="potential_partner",
                value=partner,
                is_confirmed=False,
            )
        )
    for req_item in profile.potential_requirements:
        attr_rows.append(
            Attribute(
                entity_id=entity.id,
                key="potential_requirement",
                value=req_item,
                is_confirmed=False,
            )
        )

    db.add_all(attr_rows)
    db.commit()
    db.refresh(entity)

    virtual_count = create_virtual_edges_for_entity(db, entity.id, top_k=4)
    matches = rank_matches(db, entity.id, limit=6)

    return BusinessOnboardResponse(
        entity=EntityOut.model_validate(entity),
        profile=profile,
        virtual_edges_created=virtual_count,
        matches=matches,
        llm_meta=llm_meta,
    )


@router.get("/businesses/{entity_id}", response_model=EntityOut)
def get_business(entity_id: int, db: Session = Depends(get_db)):
    entity = db.query(Entity).filter(Entity.id == entity_id).first()
    if not entity:
        raise HTTPException(status_code=404, detail="Business entity not found")
    return entity
