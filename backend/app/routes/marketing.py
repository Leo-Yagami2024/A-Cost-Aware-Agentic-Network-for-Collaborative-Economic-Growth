import json
import random
from datetime import datetime, timezone
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.database import get_db
from app.models.entities import (
    Campaign,
    DemandEvent,
    Entity,
    InventoryItem,
    Negotiation,
    Notification,
    Post,
    ProcurementPool,
    ReachMetric,
    ReferralCode,
    UserAccount,
)
from app.services.gemini_service import generate_campaign_brief
from app.services.matchmaking import rank_matches
from app.services.reach import compute_reach_score, explain_match_plain_english
from app.utils.auth import get_current_user
from app.utils.events import event_bus

router = APIRouter(tags=["Marketing, Workspace & Demo"])


class CreateCampaignRequest(BaseModel):
    goal: str = "cross-promo"
    partner_id: int | None = None
    budget_inr: float = 8000.0
    offer_text: str = "15% off weekend guild bundle"
    use_mock: bool = False


class UpdatePostRequest(BaseModel):
    scheduled_day: int | None = None
    status: str | None = None
    content: str | None = None


@router.get("/marketing/overview")
def marketing_overview(
    current_user: UserAccount = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    eid = current_user.entity_id
    campaigns = (
        db.query(Campaign)
        .filter(Campaign.entity_id == eid)
        .order_by(Campaign.created_at.desc())
        .all()
    )
    posts = (
        db.query(Post)
        .filter(Post.entity_id == eid)
        .order_by(Post.scheduled_day.asc())
        .all()
    )
    codes = db.query(ReferralCode).filter(ReferralCode.entity_id == eid).all()
    metrics = (
        db.query(ReachMetric)
        .filter(ReachMetric.entity_id == eid)
        .order_by(ReachMetric.id.asc())
        .all()
    )

    # Influencer matches ranked for this entity
    influencers = db.query(Entity).filter(Entity.type == "influencer").all()
    inf_cards = []
    for inf in influencers:
        est_cost = round(3500 + (inf.follower_count / 1000.0) * 110, 0)
        est_reach = int(inf.follower_count * (inf.audience_city_pct / 100.0) * 0.38)
        roi = round((est_reach * 0.04 * 350) / max(1.0, est_cost), 1)
        inf_cards.append(
            {
                "id": inf.id,
                "name": inf.name,
                "niche": inf.niche or inf.category,
                "follower_count": inf.follower_count,
                "local_audience_pct": inf.audience_city_pct,
                "engagement_rate": round(3.8 + (inf.rating - 4.0) * 2.1, 1),
                "estimated_cost_inr": est_cost,
                "estimated_reach": est_reach,
                "estimated_roi_x": roi,
                "description": inf.description,
            }
        )

    return {
        "campaigns": [
            {
                "id": c.id,
                "title": c.title,
                "goal": c.goal,
                "partner_id": c.partner_id,
                "platform_content": json.loads(c.platform_content_json),
                "tokens_used": c.tokens_used,
                "status": c.status,
                "estimated_reach": c.estimated_reach,
                "created_at": c.created_at.isoformat() if c.created_at else None,
            }
            for c in campaigns
        ],
        "posts": [
            {
                "id": p.id,
                "campaign_id": p.campaign_id,
                "platform": p.platform,
                "content": p.content,
                "scheduled_day": p.scheduled_day,
                "status": p.status,
                "impressions": p.impressions,
                "clicks": p.clicks,
            }
            for p in posts
        ],
        "referral_codes": [
            {
                "id": r.id,
                "code": r.code,
                "offer_text": r.offer_text,
                "redemptions": r.redemptions,
                "partner_id": r.partner_id,
            }
            for r in codes
        ],
        "reach_trend": [
            {
                "day": m.day_label,
                "reach_score": m.reach_score,
                "impressions": m.impressions,
                "clicks": m.clicks,
                "redemptions": m.redemptions,
                "new_customers": m.new_customers,
            }
            for m in metrics
        ],
        "influencers": inf_cards,
    }


@router.post("/marketing/campaign")
def create_marketing_campaign(
    payload: CreateCampaignRequest,
    current_user: UserAccount = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    eid = current_user.entity_id
    me = db.query(Entity).filter(Entity.id == eid).first()
    if not me:
        raise HTTPException(status_code=404, detail="Entity not found")

    partner = (
        db.query(Entity).filter(Entity.id == payload.partner_id).first()
        if payload.partner_id
        else None
    )
    participants = [
        {"id": me.id, "name": me.name, "type": me.type, "category": me.category}
    ]
    if partner:
        participants.append(
            {"id": partner.id, "name": partner.name, "type": partner.type, "category": partner.category}
        )

    brief, meta = generate_campaign_brief(
        db=db,
        participants_summary=participants,
        goal=payload.goal,
        budget_inr=payload.budget_inr,
        agent_id=f"marketing-{eid}",
        use_mock=payload.use_mock,
    )

    partner_label = partner.name if partner else "Pune Neighborhood Guild"
    ref_code_str = f"GF{eid}{(partner.id if partner else 99)}{random.randint(10, 99)}"

    platform_content = {
        "instagram_caption": f"{brief.key_message} Featuring {me.name} x {partner_label}. Use code {ref_code_str}!",
        "hashtags": ["#PuneLocal", "#GuildForge", f"#{me.category.title().replace('_', '')}", "#KothrudBaner"],
        "reel_idea": f"20-sec split-screen reel: {me.name} prepping + {partner_label} customer reaction.",
        "whatsapp_broadcast": f"Hey Pune! {brief.title} — {payload.offer_text} with code *{ref_code_str}* this week only.",
        "google_business_post": f"{brief.title}: {brief.key_message} Redeem {ref_code_str} in-store.",
    }

    tokens_used = int(meta.get("tokens_in", 0)) + int(meta.get("tokens_out", 0))
    camp = Campaign(
        entity_id=eid,
        partner_id=partner.id if partner else None,
        goal=payload.goal,
        title=brief.title,
        platform_content_json=json.dumps(platform_content),
        tokens_used=tokens_used,
        status="active",
        estimated_reach=brief.estimated_reach,
    )
    db.add(camp)
    db.flush()

    db.add_all(
        [
            Post(
                campaign_id=camp.id,
                entity_id=eid,
                platform="Instagram",
                content=platform_content["instagram_caption"],
                scheduled_day=3,
                status="published",
                impressions=2850,
                clicks=215,
            ),
            Post(
                campaign_id=camp.id,
                entity_id=eid,
                platform="WhatsApp",
                content=platform_content["whatsapp_broadcast"],
                scheduled_day=6,
                status="scheduled",
                impressions=1100,
                clicks=142,
            ),
            Post(
                campaign_id=camp.id,
                entity_id=eid,
                platform="Google Business",
                content=platform_content["google_business_post"],
                scheduled_day=10,
                status="scheduled",
                impressions=950,
                clicks=88,
            ),
        ]
    )

    db.add(
        ReferralCode(
            campaign_id=camp.id,
            entity_id=eid,
            partner_id=partner.id if partner else None,
            code=ref_code_str,
            offer_text=payload.offer_text,
            redemptions=7,
        )
    )

    reach_info = compute_reach_score(db, eid)
    db.add(
        ReachMetric(
            entity_id=eid,
            day_label="Campaign+",
            reach_score=min(100.0, round(reach_info["reach_score"] + 4.5, 1)),
            impressions=4900,
            clicks=445,
            redemptions=14,
            new_customers=11,
        )
    )
    db.commit()
    db.refresh(camp)

    return {
        "campaign": {
            "id": camp.id,
            "title": camp.title,
            "goal": camp.goal,
            "platform_content": platform_content,
            "tokens_used": camp.tokens_used,
            "estimated_reach": camp.estimated_reach,
            "referral_code": ref_code_str,
        },
        "llm_meta": meta,
    }


@router.patch("/marketing/posts/{post_id}")
def update_post(
    post_id: int,
    payload: UpdatePostRequest,
    current_user: UserAccount = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    post = db.query(Post).filter(Post.id == post_id, Post.entity_id == current_user.entity_id).first()
    if not post:
        raise HTTPException(status_code=404, detail="Post not found")
    if payload.scheduled_day is not None:
        post.scheduled_day = max(1, min(30, payload.scheduled_day))
    if payload.content is not None:
        post.content = payload.content
    if payload.status is not None:
        post.status = payload.status
        if payload.status == "published" and post.impressions == 0:
            post.impressions = random.randint(1800, 4200)
            post.clicks = int(post.impressions * 0.08)
            reach_info = compute_reach_score(db, current_user.entity_id)
            db.add(
                ReachMetric(
                    entity_id=current_user.entity_id,
                    day_label=f"Day {post.scheduled_day}",
                    reach_score=reach_info["reach_score"],
                    impressions=post.impressions,
                    clicks=post.clicks,
                    redemptions=random.randint(4, 12),
                    new_customers=random.randint(3, 9),
                )
            )
    db.commit()
    return {
        "id": post.id,
        "scheduled_day": post.scheduled_day,
        "status": post.status,
        "impressions": post.impressions,
        "clicks": post.clicks,
    }


@router.get("/workspace/data")
def get_role_workspace_data(
    current_user: UserAccount = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Returns role-specific inventory/catalogue/pools/opportunities scoped to logged-in user."""
    eid = current_user.entity_id
    me = db.query(Entity).filter(Entity.id == eid).first()
    if not me:
        raise HTTPException(status_code=404, detail="Entity not found")

    inv = db.query(InventoryItem).filter(InventoryItem.entity_id == eid).all()
    pools = db.query(ProcurementPool).order_by(ProcurementPool.id.desc()).all()
    events = (
        db.query(DemandEvent)
        .filter(DemandEvent.entity_id == eid)
        .order_by(DemandEvent.created_at.desc())
        .all()
    )
    matches = rank_matches(db, eid, limit=10)
    all_ents = {e.id: e for e in db.query(Entity).all()}

    enriched_matches = []
    for m in matches:
        tgt = all_ents.get(m.entity_id)
        if not tgt:
            continue
        enriched_matches.append(
            {
                **m.model_dump(),
                "description": tgt.description,
                "rating": tgt.rating,
                "price_tier": tgt.price_tier,
                "why": explain_match_plain_english(me, tgt, m.breakdown, m.distance_km, m.relation_suggestion),
            }
        )

    return {
        "role": current_user.role,
        "inventory": [
            {
                "id": i.id,
                "item_name": i.item_name,
                "unit": i.unit,
                "stock": i.stock,
                "reorder_level": i.reorder_level,
                "unit_price": i.unit_price,
            }
            for i in inv
        ],
        "procurement_pools": [
            {
                "id": p.id,
                "name": p.name,
                "item_name": p.item_name,
                "total_quantity": p.total_quantity,
                "discount_pct": p.discount_pct,
                "estimated_savings": p.estimated_savings,
                "status": p.status,
            }
            for p in pools
        ],
        "demand_events": [
            {
                "id": d.id,
                "item_name": d.item_name,
                "demand_delta": d.demand_delta,
                "description": d.description,
                "status": d.status,
            }
            for d in events
        ],
        "opportunities": enriched_matches,
    }


@router.post("/demo/fast-forward")
def demo_fast_forward(
    current_user: UserAccount = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Demo Mode: fast-forwards active negotiations & simulated marketing metrics."""
    eid = current_user.entity_id
    negs = (
        db.query(Negotiation)
        .filter(
            ((Negotiation.initiator_id == eid) | (Negotiation.partner_id == eid)),
            Negotiation.state.in_(["PROPOSED", "COUNTERED"]),
        )
        .all()
    )
    progressed = 0
    for n in negs[:2]:
        msgs = json.loads(n.messages_json)
        new_price = round(n.proposed_price_inr * 0.96, 0)
        msgs.append(
            {
                "round": len(msgs) + 1,
                "actor": "Counterparty Agent (Fast-Forward)",
                "action": "accept",
                "price_inr": new_price,
                "margin_pct": n.margin_pct,
                "delivery_days": n.delivery_days,
                "terms": "Agreed after fast-forward round; ready for your approval.",
                "valid": True,
                "timestamp": datetime.now(timezone.utc).isoformat(),
            }
        )
        n.proposed_price_inr = new_price
        n.messages_json = json.dumps(msgs)
        n.round_count = len(msgs)
        n.state = "PENDING_APPROVAL"
        n.unread_by_initiator = True
        n.updated_at = datetime.now(timezone.utc)
        progressed += 1

    # Boost post metrics slightly
    posts = db.query(Post).filter(Post.entity_id == eid).all()
    for p in posts:
        p.status = "published"
        p.impressions += 650
        p.clicks += 48

    db.add(
        Notification(
            entity_id=eid,
            title="Demo Fast-Forward Complete",
            body=f"Progressed {progressed} negotiation(s) to approval and updated campaign impressions.",
            kind="system",
            link_tab="inbox",
        )
    )
    db.commit()

    event_bus.publish(eid, "demo_fast_forward", {"progressed": progressed})
    return {"progressed_negotiations": progressed, "updated_posts": len(posts)}
