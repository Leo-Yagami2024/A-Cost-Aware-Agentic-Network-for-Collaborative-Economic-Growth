import asyncio
import json
from datetime import datetime, timezone
from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.responses import StreamingResponse
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.database import get_db
from app.models.entities import (
    AgentMandate,
    Edge,
    Entity,
    Negotiation,
    Notification,
    ReachMetric,
    UserAccount,
)
from app.services.cost_controller import compute_prompt_hash, log_llm_call
from app.services.gemini_service import evaluate_counteroffer, generate_proposal
from app.services.reach import compute_reach_score
from app.utils.auth import decode_access_token, get_current_user
from app.utils.events import event_bus

router = APIRouter(tags=["Negotiations & Live Inbox"])


class StartNegotiationRequest(BaseModel):
    partner_id: int
    item_or_service: str = "Guild Partnership"
    goal: str = "supply"
    relation_type: str = "COMPLEMENTS"
    quantity: float = 50.0
    max_spend_inr: float | None = None
    terms: str = ""
    use_mock: bool = False


class CounterRequest(BaseModel):
    price_inr: float
    terms: str = "Human override counteroffer"


def _serialize_neg(n: Negotiation, ent_map: dict[int, Entity], my_eid: int) -> dict:
    init_ent = ent_map.get(n.initiator_id)
    part_ent = ent_map.get(n.partner_id)
    other_ent = part_ent if n.initiator_id == my_eid else init_ent
    is_unread = n.unread_by_initiator if n.initiator_id == my_eid else n.unread_by_partner
    return {
        "id": n.id,
        "initiator_id": n.initiator_id,
        "initiator_name": init_ent.name if init_ent else f"Entity #{n.initiator_id}",
        "partner_id": n.partner_id,
        "partner_name": part_ent.name if part_ent else f"Entity #{n.partner_id}",
        "other_id": other_ent.id if other_ent else 0,
        "other_name": other_ent.name if other_ent else "Partner",
        "other_type": other_ent.type if other_ent else "business",
        "other_category": other_ent.category if other_ent else "",
        "direction": "outbound" if n.initiator_id == my_eid else "inbound",
        "item_or_service": n.item_or_service,
        "relation_type": n.relation_type,
        "goal": n.goal,
        "quantity": n.quantity,
        "max_spend_inr": n.max_spend_inr,
        "min_margin_pct": n.min_margin_pct,
        "max_delivery_days": n.max_delivery_days,
        "proposed_price_inr": n.proposed_price_inr,
        "final_price_inr": n.final_price_inr,
        "margin_pct": n.margin_pct,
        "delivery_days": n.delivery_days,
        "state": n.state,
        "round_count": n.round_count,
        "messages": json.loads(n.messages_json),
        "constraint_violations": n.constraint_violations,
        "est_savings_inr": n.est_savings_inr,
        "reach_gain": n.reach_gain,
        "unread": is_unread,
        "created_at": n.created_at.isoformat() if n.created_at else None,
        "updated_at": n.updated_at.isoformat() if n.updated_at else None,
    }


def _confirm_deal_side_effects(db: Session, neg: Negotiation) -> dict:
    """Turn virtual edge into solid confirmed edge, update reach metrics, notify both parties."""
    neg.state = "CONFIRMED"
    neg.final_price_inr = neg.proposed_price_inr
    neg.updated_at = datetime.now(timezone.utc)

    edge = (
        db.query(Edge)
        .filter(
            ((Edge.source_id == neg.initiator_id) & (Edge.target_id == neg.partner_id))
            | ((Edge.source_id == neg.partner_id) & (Edge.target_id == neg.initiator_id))
        )
        .first()
    )
    if edge:
        edge.is_virtual = False
        edge.relation_type = neg.relation_type
        edge.weight = max(edge.weight, 0.85)
        edge.deal_value = neg.final_price_inr or neg.proposed_price_inr
        edge.last_interaction = datetime.now(timezone.utc)
    else:
        db.add(
            Edge(
                source_id=neg.initiator_id,
                target_id=neg.partner_id,
                relation_type=neg.relation_type,
                weight=0.86,
                is_virtual=False,
                deal_value=neg.final_price_inr or neg.proposed_price_inr,
            )
        )
    db.commit()

    reach_init = compute_reach_score(db, neg.initiator_id)
    reach_part = compute_reach_score(db, neg.partner_id)

    for target_eid, reach_val in [
        (neg.initiator_id, reach_init["reach_score"]),
        (neg.partner_id, reach_part["reach_score"]),
    ]:
        db.add(
            ReachMetric(
                entity_id=target_eid,
                day_label="Now",
                reach_score=reach_val,
                impressions=1450,
                clicks=112,
                redemptions=9,
                new_customers=6,
            )
        )
        db.add(
            Notification(
                entity_id=target_eid,
                title=f"Deal Confirmed: {neg.item_or_service}",
                body=f"Agreement reached at ₹{(neg.final_price_inr or 0):,.0f}. Reach Score is now {reach_val}/100!",
                kind="deal",
                link_tab="network",
            )
        )
    db.commit()

    event_bus.publish(
        neg.initiator_id,
        "deal_confirmed",
        {"negotiation_id": neg.id, "reach_score": reach_init["reach_score"]},
    )
    event_bus.publish(
        neg.partner_id,
        "deal_confirmed",
        {"negotiation_id": neg.id, "reach_score": reach_part["reach_score"]},
    )
    return reach_init


@router.get("/negotiations")
def list_negotiations(
    current_user: UserAccount = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    eid = current_user.entity_id
    negs = (
        db.query(Negotiation)
        .filter((Negotiation.initiator_id == eid) | (Negotiation.partner_id == eid))
        .order_by(Negotiation.updated_at.desc())
        .all()
    )
    ent_map = {e.id: e for e in db.query(Entity).all()}
    return [_serialize_neg(n, ent_map, eid) for n in negs]


@router.get("/negotiations/{neg_id}")
def get_negotiation(
    neg_id: int,
    current_user: UserAccount = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    eid = current_user.entity_id
    n = db.query(Negotiation).filter(Negotiation.id == neg_id).first()
    if not n or (n.initiator_id != eid and n.partner_id != eid):
        raise HTTPException(status_code=404, detail="Negotiation not found")

    if n.initiator_id == eid:
        n.unread_by_initiator = False
    else:
        n.unread_by_partner = False
    db.commit()

    ent_map = {e.id: e for e in db.query(Entity).all()}
    return _serialize_neg(n, ent_map, eid)


@router.post("/negotiations")
def start_negotiation(
    payload: StartNegotiationRequest,
    current_user: UserAccount = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    eid = current_user.entity_id
    initiator = db.query(Entity).filter(Entity.id == eid).first()
    partner = db.query(Entity).filter(Entity.id == payload.partner_id).first()
    if not initiator or not partner:
        raise HTTPException(status_code=404, detail="Partner entity not found")

    mandate = db.query(AgentMandate).filter(AgentMandate.entity_id == eid).first()
    max_spend = payload.max_spend_inr or (mandate.max_spend_inr if mandate else 25000.0)
    min_margin = mandate.min_margin_pct if mandate else 15.0
    max_days = 3
    auto_thresh = mandate.auto_approve_threshold_inr if mandate else 12000.0

    # Round 1: Initiator agent generates proposal
    prop, _ = generate_proposal(
        db=db,
        context={
            "initiator": initiator.name,
            "partner": partner.name,
            "item_or_service": payload.item_or_service,
            "goal": payload.goal,
            "quantity": payload.quantity,
            "max_spend_inr": max_spend,
            "min_margin_pct": min_margin,
            "max_delivery_days": max_days,
            "user_terms": payload.terms,
        },
        agent_id=f"agent-{eid}",
        use_mock=payload.use_mock,
    )

    now_iso = datetime.now(timezone.utc).isoformat()
    violations = 0
    valid1 = (
        prop.proposed_price_inr <= max_spend
        and prop.margin_pct >= min_margin
        and prop.delivery_days <= max_days
    )
    if not valid1:
        violations += 1
        log_llm_call(
            db=db,
            task_type="constraint_validation",
            agent_id=f"agent-{eid}",
            model="validator",
            prompt_hash=compute_prompt_hash("neg-start", f"{eid}:{partner.id}:{now_iso}"),
            tokens_in=0,
            tokens_out=0,
            latency_ms=0.5,
            cache_hit=False,
            fallback_used=False,
            constraint_violation=True,
        )

    messages = [
        {
            "round": 1,
            "actor": f"{initiator.name} Agent",
            "action": "propose",
            "price_inr": prop.proposed_price_inr,
            "margin_pct": prop.margin_pct,
            "delivery_days": prop.delivery_days,
            "terms": payload.terms or prop.terms,
            "valid": valid1,
            "timestamp": now_iso,
        }
    ]

    # Round 2: Counterparty agent evaluates
    counter_ask = round(prop.proposed_price_inr * 1.04, 2)
    eval_res, _ = evaluate_counteroffer(
        db=db,
        context={
            "round": 2,
            "offered_price_inr": counter_ask,
            "max_spend_inr": max_spend,
            "min_margin_pct": min_margin,
            "max_delivery_days": max_days,
        },
        agent_id=f"agent-{partner.id}",
        use_mock=payload.use_mock,
    )
    final_offered = eval_res.counter_price_inr or prop.proposed_price_inr
    messages.append(
        {
            "round": 2,
            "actor": f"{partner.name} Agent",
            "action": eval_res.decision,
            "price_inr": final_offered,
            "margin_pct": prop.margin_pct,
            "delivery_days": prop.delivery_days,
            "terms": eval_res.reasoning,
            "valid": final_offered <= max_spend,
            "timestamp": now_iso,
        }
    )

    if not valid1:
        state = "REJECTED"
    elif final_offered <= auto_thresh and eval_res.decision == "accept":
        state = "CONFIRMED"
    else:
        state = "PENDING_APPROVAL"

    neg = Negotiation(
        initiator_id=eid,
        partner_id=partner.id,
        item_or_service=payload.item_or_service,
        relation_type=payload.relation_type,
        goal=payload.goal,
        quantity=payload.quantity,
        max_spend_inr=max_spend,
        min_margin_pct=min_margin,
        max_delivery_days=max_days,
        proposed_price_inr=final_offered,
        final_price_inr=final_offered if state == "CONFIRMED" else None,
        margin_pct=prop.margin_pct,
        delivery_days=prop.delivery_days,
        state=state,
        round_count=len(messages),
        messages_json=json.dumps(messages),
        constraint_violations=violations,
        est_savings_inr=round(max(0.0, max_spend - final_offered), 0),
        reach_gain=5.5,
        unread_by_initiator=True,
        unread_by_partner=True,
    )
    db.add(neg)
    db.commit()
    db.refresh(neg)

    if state == "CONFIRMED":
        _confirm_deal_side_effects(db, neg)
    else:
        db.add(
            Notification(
                entity_id=eid,
                title=f"Agent awaiting approval: {partner.name}",
                body=f"Proposed ₹{final_offered:,.0f} for {payload.item_or_service}.",
                kind="negotiation",
                link_tab="inbox",
            )
        )
        db.add(
            Notification(
                entity_id=partner.id,
                title=f"New inbound proposal from {initiator.name}",
                body=f"{payload.item_or_service} · ₹{final_offered:,.0f}",
                kind="negotiation",
                link_tab="inbox",
            )
        )
        db.commit()
        event_bus.publish(eid, "negotiation_updated", {"negotiation_id": neg.id, "state": state})
        event_bus.publish(partner.id, "negotiation_updated", {"negotiation_id": neg.id, "state": state})

    ent_map = {e.id: e for e in db.query(Entity).all()}
    return _serialize_neg(neg, ent_map, eid)


@router.post("/negotiations/{neg_id}/approve")
def approve_negotiation(
    neg_id: int,
    current_user: UserAccount = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    eid = current_user.entity_id
    neg = db.query(Negotiation).filter(Negotiation.id == neg_id).first()
    if not neg or (neg.initiator_id != eid and neg.partner_id != eid):
        raise HTTPException(status_code=404, detail="Negotiation not found")

    msgs = json.loads(neg.messages_json)
    msgs.append(
        {
            "round": len(msgs) + 1,
            "actor": current_user.display_name,
            "action": "approved",
            "price_inr": neg.proposed_price_inr,
            "margin_pct": neg.margin_pct,
            "delivery_days": neg.delivery_days,
            "terms": "Human approved & confirmed deal.",
            "valid": True,
            "timestamp": datetime.now(timezone.utc).isoformat(),
        }
    )
    neg.messages_json = json.dumps(msgs)
    neg.round_count = len(msgs)
    reach_info = _confirm_deal_side_effects(db, neg)

    ent_map = {e.id: e for e in db.query(Entity).all()}
    return {"negotiation": _serialize_neg(neg, ent_map, eid), "reach": reach_info}


@router.post("/negotiations/{neg_id}/reject")
def reject_negotiation(
    neg_id: int,
    current_user: UserAccount = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    eid = current_user.entity_id
    neg = db.query(Negotiation).filter(Negotiation.id == neg_id).first()
    if not neg or (neg.initiator_id != eid and neg.partner_id != eid):
        raise HTTPException(status_code=404, detail="Negotiation not found")

    neg.state = "REJECTED"
    neg.updated_at = datetime.now(timezone.utc)
    db.commit()
    event_bus.publish(neg.initiator_id, "negotiation_updated", {"negotiation_id": neg.id, "state": "REJECTED"})
    event_bus.publish(neg.partner_id, "negotiation_updated", {"negotiation_id": neg.id, "state": "REJECTED"})
    ent_map = {e.id: e for e in db.query(Entity).all()}
    return _serialize_neg(neg, ent_map, eid)


@router.post("/negotiations/{neg_id}/counter")
def counter_negotiation(
    neg_id: int,
    payload: CounterRequest,
    current_user: UserAccount = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    eid = current_user.entity_id
    neg = db.query(Negotiation).filter(Negotiation.id == neg_id).first()
    if not neg or (neg.initiator_id != eid and neg.partner_id != eid):
        raise HTTPException(status_code=404, detail="Negotiation not found")

    msgs = json.loads(neg.messages_json)
    valid = payload.price_inr <= neg.max_spend_inr
    if not valid:
        neg.constraint_violations += 1
    msgs.append(
        {
            "round": len(msgs) + 1,
            "actor": current_user.display_name,
            "action": "counter",
            "price_inr": payload.price_inr,
            "margin_pct": neg.margin_pct,
            "delivery_days": neg.delivery_days,
            "terms": payload.terms,
            "valid": valid,
            "timestamp": datetime.now(timezone.utc).isoformat(),
        }
    )
    neg.proposed_price_inr = payload.price_inr
    neg.messages_json = json.dumps(msgs)
    neg.round_count = len(msgs)
    neg.state = "PENDING_APPROVAL" if valid else "COUNTERED"
    neg.updated_at = datetime.now(timezone.utc)
    db.commit()

    event_bus.publish(neg.initiator_id, "negotiation_updated", {"negotiation_id": neg.id, "state": neg.state})
    event_bus.publish(neg.partner_id, "negotiation_updated", {"negotiation_id": neg.id, "state": neg.state})
    ent_map = {e.id: e for e in db.query(Entity).all()}
    return _serialize_neg(neg, ent_map, eid)


@router.get("/notifications")
def list_notifications(
    current_user: UserAccount = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    rows = (
        db.query(Notification)
        .filter(Notification.entity_id == current_user.entity_id)
        .order_by(Notification.created_at.desc())
        .limit(20)
        .all()
    )
    return [
        {
            "id": r.id,
            "title": r.title,
            "body": r.body,
            "kind": r.kind,
            "is_read": r.is_read,
            "link_tab": r.link_tab,
            "created_at": r.created_at.isoformat() if r.created_at else None,
        }
        for r in rows
    ]


@router.post("/notifications/read-all")
def mark_notifications_read(
    current_user: UserAccount = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    db.query(Notification).filter(
        Notification.entity_id == current_user.entity_id,
        Notification.is_read == False,  # noqa: E712
    ).update({"is_read": True})
    db.commit()
    return {"ok": True}


@router.get("/stream")
async def sse_stream(token: str = Query(...)):
    payload = decode_access_token(token)
    eid = int(payload["entity_id"])
    queue = event_bus.subscribe(eid)

    async def event_generator():
        try:
            yield f"data: {json.dumps({'type': 'connected', 'entity_id': eid})}\n\n"
            while True:
                try:
                    msg = await asyncio.wait_for(queue.get(), timeout=15.0)
                    yield f"data: {msg}\n\n"
                except asyncio.TimeoutError:
                    yield ": keepalive\n\n"
        finally:
            event_bus.unsubscribe(eid, queue)

    return StreamingResponse(event_generator(), media_type="text/event-stream")
