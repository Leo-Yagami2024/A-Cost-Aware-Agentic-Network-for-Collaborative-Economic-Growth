import json
from sqlalchemy.orm import Session

from app.models.entities import DemandEvent, Entity, InventoryItem, ProcurementPool
from app.schemas.schemas import (
    DemandEventRequest,
    DemandEventResponse,
    ProcurementPoolOut,
    ProcureRequest,
    SupplierRankOut,
)
from app.services.gemini_service import generate_proposal
from app.utils.geo import haversine_km


def _volume_discount_pct(total_qty: float, member_count: int) -> float:
    if member_count >= 5 or total_qty >= 400:
        return 18.0
    if member_count >= 3 or total_qty >= 200:
        return 12.0
    if member_count >= 2 or total_qty >= 100:
        return 7.5
    return 0.0


def create_collective_procurement_pool(
    db: Session, req: ProcureRequest
) -> ProcurementPoolOut:
    """Group businesses with overlapping inventory needs into a ProcurementPool with volume discount."""
    query = db.query(InventoryItem).filter(
        InventoryItem.item_name.ilike(f"%{req.item_name}%")
    )
    if req.entity_ids:
        query = query.filter(InventoryItem.entity_id.in_(req.entity_ids))

    items = query.all()
    members: list[Entity] = []
    member_ids: list[int] = []
    total_qty = 0.0
    base_prices: list[float] = []

    for item in items:
        ent = db.query(Entity).filter(Entity.id == item.entity_id).first()
        if ent and ent.type != "supplier" and ent.id not in member_ids:
            members.append(ent)
            member_ids.append(ent.id)
            needed = max(25.0, item.reorder_level * 2.0 - item.stock)
            total_qty += needed
            base_prices.append(item.unit_price)

    if not member_ids:
        # Fallback: pick top 3 bakeries/cafes if item filter matched none
        fallback_ents = (
            db.query(Entity)
            .filter(Entity.type == "business")
            .limit(3)
            .all()
        )
        member_ids = [e.id for e in fallback_ents]
        members = fallback_ents
        total_qty = 180.0
        base_prices = [48.0]

    base_price = round(sum(base_prices) / len(base_prices), 2)
    discount_pct = _volume_discount_pct(total_qty, len(member_ids))
    discounted_price = round(base_price * (1.0 - discount_pct / 100.0), 2)
    savings = round((base_price - discounted_price) * total_qty, 2)

    supplier = (
        db.query(Entity)
        .filter(Entity.type == "supplier")
        .first()
    )

    pool = ProcurementPool(
        name=f"Pune Collective Pool — {req.item_name}",
        item_name=req.item_name,
        member_ids_json=json.dumps(member_ids),
        total_quantity=round(total_qty, 2),
        base_unit_price=base_price,
        discounted_unit_price=discounted_price,
        discount_pct=discount_pct,
        estimated_savings=savings,
        supplier_id=supplier.id if supplier else None,
        status="proposed",
    )
    db.add(pool)
    db.commit()
    db.refresh(pool)

    return ProcurementPoolOut(
        id=pool.id,
        name=pool.name,
        item_name=pool.item_name,
        member_ids=member_ids,
        member_names=[m.name for m in members],
        total_quantity=pool.total_quantity,
        base_unit_price=pool.base_unit_price,
        discounted_unit_price=pool.discounted_unit_price,
        discount_pct=pool.discount_pct,
        estimated_savings=pool.estimated_savings,
        supplier_id=pool.supplier_id,
        supplier_name=supplier.name if supplier else None,
        status=pool.status,
    )


def handle_demand_event(
    db: Session, req: DemandEventRequest
) -> DemandEventResponse:
    """Deterministic shortage detection -> supplier ranking -> Gemini only if top-2 within 10%."""
    if req.entity_id:
        entity = db.query(Entity).filter(Entity.id == req.entity_id).first()
    else:
        # Default to a bakery with the requested item
        inv = (
            db.query(InventoryItem)
            .join(Entity, Entity.id == InventoryItem.entity_id)
            .filter(
                Entity.type == "business",
                InventoryItem.item_name.ilike(f"%{req.item_name}%"),
            )
            .first()
        )
        entity = (
            db.query(Entity).filter(Entity.id == inv.entity_id).first()
            if inv
            else db.query(Entity).filter(Entity.type == "business").first()
        )

    if not entity:
        raise ValueError("Target business entity not found")

    inv_item = (
        db.query(InventoryItem)
        .filter(
            InventoryItem.entity_id == entity.id,
            InventoryItem.item_name.ilike(f"%{req.item_name}%"),
        )
        .first()
    )
    previous_stock = inv_item.stock if inv_item else 30.0
    reorder_level = inv_item.reorder_level if inv_item else 25.0
    projected_stock = round(previous_stock - req.demand_delta, 2)
    shortage_detected = projected_stock < reorder_level
    shortage_qty = max(0.0, round((reorder_level * 1.5) - projected_stock, 2)) if shortage_detected else 0.0

    # Record DemandEvent
    event = DemandEvent(
        entity_id=entity.id,
        item_name=req.item_name,
        demand_delta=req.demand_delta,
        description=req.description,
        status="shortage_detected" if shortage_detected else "resolved_no_shortage",
    )
    db.add(event)
    db.commit()

    # Deterministic supplier ranking by price, availability, distance
    suppliers = db.query(Entity).filter(Entity.type == "supplier").all()
    ranked: list[SupplierRankOut] = []
    for sup in suppliers:
        sup_inv = (
            db.query(InventoryItem)
            .filter(
                InventoryItem.entity_id == sup.id,
                InventoryItem.item_name.ilike(f"%{req.item_name}%"),
            )
            .first()
        )
        if not sup_inv:
            continue
        dist = round(haversine_km(entity.lat, entity.lng, sup.lat, sup.lng), 2)
        price_score = max(0.1, 1.0 - (sup_inv.unit_price / 200.0))
        avail_score = 1.0 if sup_inv.stock >= max(10.0, shortage_qty) else 0.4
        dist_score = max(0.1, 1.0 - (dist / 8.0))
        score = round(0.45 * price_score + 0.30 * avail_score + 0.25 * dist_score, 4)
        ranked.append(
            SupplierRankOut(
                supplier_id=sup.id,
                supplier_name=sup.name,
                unit_price=sup_inv.unit_price,
                available_stock=sup_inv.stock,
                distance_km=dist,
                score=score,
            )
        )

    ranked.sort(key=lambda s: s.score, reverse=True)

    gemini_invoked = False
    gemini_reason = "Rule-based selection sufficient (no close tie or no shortage)"
    llm_meta: dict = {}
    proposal_dict: dict = {}

    if shortage_detected and len(ranked) >= 2:
        top1, top2 = ranked[0], ranked[1]
        gap = (top1.score - top2.score) / max(0.0001, top1.score)
        if gap <= 0.10:
            gemini_invoked = True
            gemini_reason = (
                f"Top-2 suppliers ({top1.supplier_name} vs {top2.supplier_name}) "
                f"are within {round(gap * 100, 1)}% score — invoking Gemini for tie-break proposal."
            )
            prop, llm_meta = generate_proposal(
                db=db,
                context={
                    "buyer": entity.name,
                    "top_suppliers": [top1.model_dump(), top2.model_dump()],
                    "item": req.item_name,
                    "quantity": shortage_qty,
                    "max_spend_inr": round(shortage_qty * top1.unit_price * 1.15, 2),
                    "min_margin_pct": 12.0,
                    "max_delivery_days": 2,
                },
                agent_id=f"procurement-{entity.id}",
                use_mock=req.use_mock,
            )
            proposal_dict = prop.model_dump()
        else:
            proposal_dict = {
                "selected_supplier": top1.supplier_name,
                "quantity": shortage_qty,
                "estimated_cost_inr": round(shortage_qty * top1.unit_price, 2),
                "delivery_days": 1,
                "rationale": "Deterministic winner clearly ahead by >10% score; LLM skipped to save tokens.",
            }
    elif shortage_detected and len(ranked) == 1:
        top1 = ranked[0]
        proposal_dict = {
            "selected_supplier": top1.supplier_name,
            "quantity": shortage_qty,
            "estimated_cost_inr": round(shortage_qty * top1.unit_price, 2),
            "delivery_days": 1,
            "rationale": "Single matching supplier selected deterministically.",
        }
    else:
        proposal_dict = {
            "message": "Current inventory covers demand spike without falling below reorder level."
        }

    return DemandEventResponse(
        entity_id=entity.id,
        entity_name=entity.name,
        item_name=req.item_name,
        previous_stock=previous_stock,
        projected_stock=projected_stock,
        reorder_level=reorder_level,
        shortage_detected=shortage_detected,
        shortage_quantity=shortage_qty,
        ranked_suppliers=ranked,
        gemini_invoked=gemini_invoked,
        gemini_reason=gemini_reason,
        proposal=proposal_dict,
        llm_meta=llm_meta,
    )
