import json
from datetime import datetime, timezone
from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.database import get_db
from app.models.entities import (
    AgentMandate,
    DemandEvent,
    Edge,
    Entity,
    InventoryItem,
    Negotiation,
    Notification,
    ProcurementPool,
    ReachMetric,
    UserAccount,
)
from app.services.matchmaking import create_virtual_edges_for_entity, rank_matches
from app.services.reach import compute_reach_score, explain_match_plain_english
from app.utils.auth import (
    create_access_token,
    get_current_user,
    hash_password,
    verify_password,
)

router = APIRouter(tags=["Auth & Workspace"])


class RegisterRequest(BaseModel):
    email: str = Field(..., min_length=4)
    password: str = Field(..., min_length=4)
    display_name: str = Field(..., min_length=2)
    business_name: str = Field(..., min_length=2)
    role: str = Field(default="business")
    category: str = Field(default="general")
    description: str = Field(default="Independent local business in Pune.")


class LoginRequest(BaseModel):
    email: str
    password: str


class MandateUpdateRequest(BaseModel):
    enabled: bool = True
    agent_status: str = "Active"
    max_spend_inr: float = 25000.0
    min_margin_pct: float = 15.0
    max_rounds: int = 3
    auto_approve_threshold_inr: float = 12000.0
    allowed_categories: list[str] = ["bakery", "cafe", "supplier", "influencer", "freelancer"]
    tone: str = "collaborative"
    radius_km: float = 5.0
    interests: list[str] = ["suppliers", "cross_promo", "influencers"]


def _serialize_user_bundle(db: Session, user: UserAccount) -> dict:
    entity = db.query(Entity).filter(Entity.id == user.entity_id).first()
    mandate = db.query(AgentMandate).filter(AgentMandate.entity_id == user.entity_id).first()
    unread_notifs = (
        db.query(Notification)
        .filter(Notification.entity_id == user.entity_id, Notification.is_read == False)  # noqa: E712
        .count()
    )
    reach = compute_reach_score(db, user.entity_id)
    return {
        "user": {
            "id": user.id,
            "email": user.email,
            "role": user.role,
            "display_name": user.display_name,
            "entity_id": user.entity_id,
            "is_new_user": user.is_new_user,
        },
        "entity": {
            "id": entity.id,
            "name": entity.name,
            "type": entity.type,
            "category": entity.category,
            "description": entity.description,
            "lat": entity.lat,
            "lng": entity.lng,
            "price_tier": entity.price_tier,
            "rating": entity.rating,
            "follower_count": entity.follower_count,
            "niche": entity.niche,
            "audience_city_pct": entity.audience_city_pct,
        }
        if entity
        else None,
        "mandate": {
            "enabled": mandate.enabled,
            "agent_status": mandate.agent_status,
            "max_spend_inr": mandate.max_spend_inr,
            "min_margin_pct": mandate.min_margin_pct,
            "max_rounds": mandate.max_rounds,
            "auto_approve_threshold_inr": mandate.auto_approve_threshold_inr,
            "allowed_categories": json.loads(mandate.allowed_categories_json),
            "tone": mandate.tone,
            "radius_km": mandate.radius_km,
            "interests": json.loads(mandate.interests_json),
        }
        if mandate
        else None,
        "reach": reach,
        "unread_notifications": unread_notifs,
    }


@router.get("/auth/demo-accounts")
def list_demo_accounts(db: Session = Depends(get_db)):
    accounts = db.query(UserAccount).order_by(UserAccount.id.asc()).all()
    out = []
    for acc in accounts:
        ent = db.query(Entity).filter(Entity.id == acc.entity_id).first()
        out.append(
            {
                "email": acc.email,
                "role": acc.role,
                "display_name": acc.display_name,
                "entity_id": acc.entity_id,
                "entity_name": ent.name if ent else acc.display_name,
                "category": ent.category if ent else acc.role,
                "is_new_user": acc.is_new_user,
            }
        )
    return out


@router.post("/auth/register")
def register(payload: RegisterRequest, db: Session = Depends(get_db)):
    existing = db.query(UserAccount).filter(UserAccount.email == payload.email.lower().strip()).first()
    if existing:
        raise HTTPException(status_code=400, detail="Email already registered")

    role = payload.role if payload.role in ("business", "freelancer", "influencer", "supplier") else "business"
    entity = Entity(
        name=payload.business_name,
        type=role,
        category=payload.category,
        description=payload.description,
        lat=18.528,
        lng=73.798,
        price_tier="mid",
        owner_name=payload.display_name,
    )
    db.add(entity)
    db.flush()

    mandate = AgentMandate(entity_id=entity.id)
    db.add(mandate)

    user = UserAccount(
        email=payload.email.lower().strip(),
        password_hash=hash_password(payload.password),
        role=role,
        entity_id=entity.id,
        display_name=payload.display_name,
        is_new_user=True,
    )
    db.add(user)
    db.commit()
    db.refresh(user)

    create_virtual_edges_for_entity(db, entity.id, top_k=4)

    token = create_access_token(user.id, entity.id, user.role)
    return {"access_token": token, "token_type": "bearer", **_serialize_user_bundle(db, user)}


@router.post("/auth/login")
def login(payload: LoginRequest, db: Session = Depends(get_db)):
    user = db.query(UserAccount).filter(UserAccount.email == payload.email.lower().strip()).first()
    if not user or not verify_password(payload.password, user.password_hash):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email or password",
        )
    token = create_access_token(user.id, user.entity_id, user.role)
    return {"access_token": token, "token_type": "bearer", **_serialize_user_bundle(db, user)}


@router.get("/me")
def get_me(current_user: UserAccount = Depends(get_current_user), db: Session = Depends(get_db)):
    return _serialize_user_bundle(db, current_user)


@router.get("/mandate/me")
def get_my_mandate(current_user: UserAccount = Depends(get_current_user), db: Session = Depends(get_db)):
    mandate = db.query(AgentMandate).filter(AgentMandate.entity_id == current_user.entity_id).first()
    if not mandate:
        mandate = AgentMandate(entity_id=current_user.entity_id)
        db.add(mandate)
        db.commit()
        db.refresh(mandate)
    return {
        "enabled": mandate.enabled,
        "agent_status": mandate.agent_status,
        "max_spend_inr": mandate.max_spend_inr,
        "min_margin_pct": mandate.min_margin_pct,
        "max_rounds": mandate.max_rounds,
        "auto_approve_threshold_inr": mandate.auto_approve_threshold_inr,
        "allowed_categories": json.loads(mandate.allowed_categories_json),
        "tone": mandate.tone,
        "radius_km": mandate.radius_km,
        "interests": json.loads(mandate.interests_json),
    }


@router.put("/mandate/me")
def update_my_mandate(
    payload: MandateUpdateRequest,
    current_user: UserAccount = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    mandate = db.query(AgentMandate).filter(AgentMandate.entity_id == current_user.entity_id).first()
    if not mandate:
        mandate = AgentMandate(entity_id=current_user.entity_id)
        db.add(mandate)
    mandate.enabled = payload.enabled
    mandate.agent_status = payload.agent_status if payload.enabled else "Paused"
    mandate.max_spend_inr = payload.max_spend_inr
    mandate.min_margin_pct = payload.min_margin_pct
    mandate.max_rounds = payload.max_rounds
    mandate.auto_approve_threshold_inr = payload.auto_approve_threshold_inr
    mandate.allowed_categories_json = json.dumps(payload.allowed_categories)
    mandate.tone = payload.tone
    mandate.radius_km = payload.radius_km
    mandate.interests_json = json.dumps(payload.interests)
    mandate.updated_at = datetime.now(timezone.utc)
    db.commit()
    return get_my_mandate(current_user, db)


@router.get("/dashboard/me")
def get_my_dashboard(current_user: UserAccount = Depends(get_current_user), db: Session = Depends(get_db)):
    eid = current_user.entity_id
    entity = db.query(Entity).filter(Entity.id == eid).first()
    if not entity:
        raise HTTPException(status_code=404, detail="Entity not found")

    reach = compute_reach_score(db, eid)
    negs = (
        db.query(Negotiation)
        .filter((Negotiation.initiator_id == eid) | (Negotiation.partner_id == eid))
        .order_by(Negotiation.updated_at.desc())
        .all()
    )
    active_negs = [n for n in negs if n.state in ("PROPOSED", "COUNTERED", "AGREED")]
    pending_approvals = [n for n in negs if n.state == "PENDING_APPROVAL"]
    confirmed_deals = [n for n in negs if n.state == "CONFIRMED"]
    est_savings = round(sum(n.est_savings_inr for n in confirmed_deals) + len(confirmed_deals) * 1400, 0)

    # Top 5 recommended connections with plain-English "why"
    raw_matches = rank_matches(db, eid, limit=5)
    all_ents = {e.id: e for e in db.query(Entity).all()}
    recommendations = []
    for m in raw_matches:
        tgt = all_ents.get(m.entity_id)
        why = (
            explain_match_plain_english(entity, tgt, m.breakdown, m.distance_km, m.relation_suggestion)
            if tgt
            else f"{m.relation_suggestion} fit · {m.distance_km} km away"
        )
        recommendations.append(
            {
                **m.model_dump(),
                "why": why,
            }
        )

    # Alerts
    alerts = []
    low_inv = (
        db.query(InventoryItem)
        .filter(InventoryItem.entity_id == eid, InventoryItem.stock <= InventoryItem.reorder_level * 1.2)
        .all()
    )
    for item in low_inv[:2]:
        alerts.append(
            {
                "kind": "shortage",
                "title": f"Low stock alert: {item.item_name}",
                "detail": f"{item.stock} {item.unit} left (reorder level {item.reorder_level})",
            }
        )
    for n in pending_approvals[:2]:
        other_id = n.partner_id if n.initiator_id == eid else n.initiator_id
        other = all_ents.get(other_id)
        alerts.append(
            {
                "kind": "approval",
                "title": f"Approval needed: {n.item_or_service}",
                "detail": f"With {other.name if other else 'Partner'} · ₹{n.proposed_price_inr:,.0f}",
            }
        )
    if not alerts and current_user.is_new_user:
        alerts.append(
            {
                "kind": "onboarding",
                "title": "Complete your GuildForge setup",
                "detail": "Finish onboarding and connect with your first supplier to unlock Reach Score.",
            }
        )

    # Role-specific KPIs
    if current_user.role == "supplier":
        inbound = [n for n in negs if n.partner_id == eid and n.state in ("PROPOSED", "COUNTERED", "PENDING_APPROVAL")]
        pools = db.query(ProcurementPool).count()
        pipeline_rev = round(sum(n.proposed_price_inr for n in active_negs + pending_approvals + confirmed_deals), 0)
        kpis = [
            {"label": "Inbound Requests", "value": len(inbound), "sub": "Businesses seeking supply"},
            {"label": "Collective Pools", "value": pools, "sub": "Bulk orders open"},
            {"label": "Revenue Pipeline", "value": f"₹{pipeline_rev:,.0f}", "sub": "Active & confirmed"},
            {"label": "Reach Score", "value": f"{reach['reach_score']}/100", "sub": f"{reach['first_degree_count']} direct buyers"},
        ]
    elif current_user.role == "influencer":
        brand_matches = len([m for m in raw_matches if m.type == "business"])
        kpis = [
            {"label": "Brand Matches", "value": brand_matches + 4, "sub": "Matched to your niche"},
            {"label": "Active Collab Terms", "value": len(active_negs) + len(pending_approvals), "sub": "In negotiation"},
            {"label": "Local Audience", "value": f"{int(entity.audience_city_pct or 84)}%", "sub": f"{entity.follower_count:,} followers"},
            {"label": "Est. Creator Earnings", "value": f"₹{18500 + len(confirmed_deals) * 4500:,}", "sub": "This month"},
        ]
    elif current_user.role == "freelancer":
        kpis = [
            {"label": "Client Opportunities", "value": len(raw_matches) + 3, "sub": "Local SMEs needing services"},
            {"label": "Rate Negotiations", "value": len(active_negs) + len(pending_approvals), "sub": "Agent-assisted"},
            {"label": "Confirmed Retainers", "value": len(confirmed_deals), "sub": "Active clients"},
            {"label": "Est. Monthly Earnings", "value": f"₹{24000 + len(confirmed_deals) * 6000:,}", "sub": f"Reach {reach['reach_score']}/100"},
        ]
    else:
        kpis = [
            {"label": "Opportunities", "value": len(raw_matches) + reach["second_degree_count"], "sub": "1st & 2nd-degree matches"},
            {"label": "Active Negotiations", "value": len(active_negs), "sub": f"{len(pending_approvals)} pending approval"},
            {"label": "Est. Monthly Savings", "value": f"₹{est_savings:,.0f}", "sub": "Deals & pooled orders"},
            {"label": "Reach Score", "value": f"{reach['reach_score']}/100", "sub": f"{reach['first_degree_count']} confirmed links"},
        ]

    # Activity feed from recent negotiations + notifications
    notifs = (
        db.query(Notification)
        .filter(Notification.entity_id == eid)
        .order_by(Notification.created_at.desc())
        .limit(8)
        .all()
    )
    activity = [
        {
            "id": n.id,
            "title": n.title,
            "body": n.body,
            "kind": n.kind,
            "is_read": n.is_read,
            "created_at": n.created_at.isoformat() if n.created_at else None,
        }
        for n in notifs
    ]

    summary = (
        f"While you were away, your agent managed {len(active_negs)} active negotiation(s), "
        f"flagged {len(pending_approvals)} deal(s) for your approval, and identified "
        f"{len(recommendations)} high-fit local connections."
    )

    return {
        "greeting": f"Welcome back, {current_user.display_name}",
        "entity_name": entity.name,
        "role": current_user.role,
        "is_new_user": current_user.is_new_user,
        "summary": summary,
        "kpis": kpis,
        "recommendations": recommendations,
        "alerts": alerts,
        "activity": activity,
        "reach": reach,
    }
