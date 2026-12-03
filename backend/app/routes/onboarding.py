import json
from datetime import datetime, timezone
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.database import get_db
from app.models.entities import (
    AgentMandate,
    Attribute,
    Campaign,
    Edge,
    Entity,
    UserAccount,
)
from app.services.gemini_service import extract_business_profile
from app.services.matchmaking import create_virtual_edges_for_entity, rank_matches
from app.services.reach import compute_reach_score, explain_match_plain_english
from app.utils.auth import get_current_user

router = APIRouter(tags=["Onboarding & Store Explorer"])


class WizardProfilePreviewRequest(BaseModel):
    description: str
    category_hint: str = "general"
    use_mock: bool = False


class WizardCompleteRequest(BaseModel):
    business_name: str
    role: str = "business"
    category: str = "general"
    description: str
    confirmed_attributes: list[str] = []
    interests: list[str] = ["suppliers", "cross_promo", "influencers"]
    lat: float = 18.5195
    lng: float = 73.8125
    radius_km: float = 5.0
    max_spend_inr: float = 25000.0
    min_margin_pct: float = 15.0
    max_rounds: int = 3
    auto_approve_threshold_inr: float = 12000.0
    allowed_categories: list[str] = ["bakery", "cafe", "supplier", "influencer", "freelancer"]
    tone: str = "collaborative"
    enabled: bool = True


@router.post("/onboarding/profile-preview")
def preview_profile(
    payload: WizardProfilePreviewRequest,
    current_user: UserAccount = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    profile, meta = extract_business_profile(
        db=db,
        description=payload.description,
        category_hint=payload.category_hint,
        agent_id=f"wizard-{current_user.entity_id}",
        use_mock=payload.use_mock,
    )
    return {"profile": profile.model_dump(), "llm_meta": meta}


@router.post("/onboarding/wizard")
def complete_wizard(
    payload: WizardCompleteRequest,
    current_user: UserAccount = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    entity = db.query(Entity).filter(Entity.id == current_user.entity_id).first()
    if not entity:
        raise HTTPException(status_code=404, detail="Entity not found")

    profile, meta = extract_business_profile(
        db=db,
        description=payload.description,
        category_hint=payload.category,
        agent_id=f"wizard-{entity.id}",
    )

    resolved_cat = (
        payload.category
        if payload.category and payload.category != "general"
        else profile.business_type
    )
    entity.name = payload.business_name
    entity.type = payload.role
    entity.category = resolved_cat
    entity.description = payload.description
    entity.lat = payload.lat
    entity.lng = payload.lng

    # Replace attributes with confirmed + inferred
    db.query(Attribute).filter(Attribute.entity_id == entity.id).delete()
    for val in payload.confirmed_attributes or profile.confirmed_products + profile.confirmed_intents:
        db.add(Attribute(entity_id=entity.id, key="customer_intent", value=val, is_confirmed=True))
    for val in profile.inferred_products + profile.inferred_intents:
        if val not in payload.confirmed_attributes:
            db.add(Attribute(entity_id=entity.id, key="customer_intent", value=val, is_confirmed=False))

    mandate = db.query(AgentMandate).filter(AgentMandate.entity_id == entity.id).first()
    if not mandate:
        mandate = AgentMandate(entity_id=entity.id)
        db.add(mandate)
    mandate.enabled = payload.enabled
    mandate.agent_status = "Active" if payload.enabled else "Paused"
    mandate.max_spend_inr = payload.max_spend_inr
    mandate.min_margin_pct = payload.min_margin_pct
    mandate.max_rounds = payload.max_rounds
    mandate.auto_approve_threshold_inr = payload.auto_approve_threshold_inr
    mandate.allowed_categories_json = json.dumps(payload.allowed_categories)
    mandate.tone = payload.tone
    mandate.radius_km = payload.radius_km
    mandate.interests_json = json.dumps(payload.interests)
    mandate.updated_at = datetime.now(timezone.utc)

    current_user.is_new_user = False
    current_user.role = payload.role
    db.commit()

    virtual_created = create_virtual_edges_for_entity(db, entity.id, top_k=5)
    return {
        "ok": True,
        "entity_id": entity.id,
        "category": entity.category,
        "virtual_edges_created": virtual_created,
        "profile": profile.model_dump(),
        "llm_meta": meta,
    }


@router.get("/explorer/stores")
def explore_stores(
    category: str = "",
    max_distance: float = 10.0,
    price_tier: str = "",
    min_rating: float = 0.0,
    entity_type: str = "",
    current_user: UserAccount = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    eid = current_user.entity_id
    me = db.query(Entity).filter(Entity.id == eid).first()
    if not me:
        raise HTTPException(status_code=404, detail="Entity not found")

    all_ents = {e.id: e for e in db.query(Entity).all()}
    matches = rank_matches(db, eid, limit=40)

    results = []
    for m in matches:
        ent = all_ents.get(m.entity_id)
        if not ent:
            continue
        if category and category.lower() not in ent.category.lower():
            continue
        if entity_type and ent.type != entity_type:
            continue
        if price_tier and ent.price_tier != price_tier:
            continue
        if ent.rating < min_rating:
            continue
        if m.distance_km > max_distance:
            continue
        why = explain_match_plain_english(me, ent, m.breakdown, m.distance_km, m.relation_suggestion)
        results.append(
            {
                **m.model_dump(),
                "description": ent.description,
                "rating": ent.rating,
                "price_tier": ent.price_tier,
                "lat": ent.lat,
                "lng": ent.lng,
                "follower_count": ent.follower_count,
                "why": why,
            }
        )
    return results


@router.get("/checklist/me")
def get_reach_checklist(
    current_user: UserAccount = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    eid = current_user.entity_id
    confirmed_edges = (
        db.query(Edge)
        .filter(
            ((Edge.source_id == eid) | (Edge.target_id == eid)),
            Edge.is_virtual == False,  # noqa: E712
        )
        .all()
    )
    partner_ids = [e.target_id if e.source_id == eid else e.source_id for e in confirmed_edges]
    partners = db.query(Entity).filter(Entity.id.in_(partner_ids)).all() if partner_ids else []
    partner_types = {p.type for p in partners}
    rel_types = {e.relation_type for e in confirmed_edges}
    has_campaign = db.query(Campaign).filter(Campaign.entity_id == eid).count() > 0

    steps = [
        {
            "key": "supplier",
            "label": "Connect to 1 local supplier",
            "done": "supplier" in partner_types or "SUPPLIES" in rel_types,
        },
        {
            "key": "cross_promo",
            "label": "Confirm 1 cross-promo / distribution partner",
            "done": "business" in partner_types or "DISTRIBUTES" in rel_types or "COMPLEMENTS" in rel_types,
        },
        {
            "key": "influencer",
            "label": "Partner with 1 local influencer",
            "done": "influencer" in partner_types or "PROMOTES" in rel_types,
        },
        {
            "key": "campaign",
            "label": "Launch your first Marketing Studio campaign",
            "done": has_campaign,
        },
    ]
    reach = compute_reach_score(db, eid)
    return {"steps": steps, "completed": sum(1 for s in steps if s["done"]), "total": len(steps), "reach": reach}
