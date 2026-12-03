from sqlalchemy.orm import Session

from app.config import get_settings
from app.models.entities import Entity
from app.schemas.schemas import NegotiateRequest, NegotiateResponse, NegotiationRoundOut
from app.services.cost_controller import compute_prompt_hash, log_llm_call
from app.services.gemini_service import evaluate_counteroffer, generate_proposal


def _validate_constraints(
    price: float,
    margin_pct: float,
    delivery_days: int,
    req: NegotiateRequest,
) -> tuple[bool, str | None]:
    if price > req.max_spend_inr:
        return False, f"Price INR {price} exceeds max spend INR {req.max_spend_inr}"
    if margin_pct < req.min_margin_pct:
        return False, f"Margin {margin_pct}% below minimum {req.min_margin_pct}%"
    if delivery_days > req.max_delivery_days:
        return (
            False,
            f"Delivery {delivery_days}d exceeds SLA {req.max_delivery_days}d",
        )
    return True, None


def run_negotiation(db: Session, req: NegotiateRequest) -> NegotiateResponse:
    settings = get_settings()
    initiator = db.query(Entity).filter(Entity.id == req.initiator_id).first()
    partner = db.query(Entity).filter(Entity.id == req.partner_id).first()
    if not initiator or not partner:
        raise ValueError("Initiator or partner entity not found")

    max_rounds = max(1, settings.max_negotiation_rounds)
    rounds: list[NegotiationRoundOut] = []
    violations = 0
    event_calls = 0
    last_meta: dict = {}

    # Round 1: Initiator generates constrained proposal via Gemini
    prop, meta = generate_proposal(
        db=db,
        context={
            "initiator": initiator.name,
            "partner": partner.name,
            "item_or_service": req.item_or_service,
            "quantity": req.quantity,
            "max_spend_inr": req.max_spend_inr,
            "min_margin_pct": req.min_margin_pct,
            "max_delivery_days": req.max_delivery_days,
        },
        agent_id=f"agent-{initiator.id}",
        event_calls_so_far=event_calls,
        use_mock=req.use_mock,
    )
    event_calls += 1
    last_meta = meta

    valid, v_reason = _validate_constraints(
        prop.proposed_price_inr, prop.margin_pct, prop.delivery_days, req
    )
    if not valid:
        violations += 1
        log_llm_call(
            db=db,
            task_type="constraint_validation",
            agent_id=f"agent-{initiator.id}",
            model="validator",
            prompt_hash=compute_prompt_hash("constraint", f"{initiator.id}:{partner.id}:1"),
            tokens_in=0,
            tokens_out=0,
            latency_ms=0.5,
            cache_hit=False,
            fallback_used=False,
            constraint_violation=True,
        )

    rounds.append(
        NegotiationRoundOut(
            round_number=1,
            actor=initiator.name,
            action="propose",
            proposed_price_inr=prop.proposed_price_inr,
            margin_pct=prop.margin_pct,
            delivery_days=prop.delivery_days,
            terms=prop.terms,
            valid=valid,
            violation_reason=v_reason,
        )
    )

    if not valid:
        return NegotiateResponse(
            status="rejected",
            initiator_name=initiator.name,
            partner_name=partner.name,
            rounds=rounds,
            final_price_inr=None,
            constraint_violations=violations,
            llm_meta=last_meta,
        )

    current_price = prop.proposed_price_inr
    status = "max_rounds_reached"
    final_price: float | None = None

    for r_num in range(2, max_rounds + 1):
        # Partner counteroffer simulation (slightly higher ask on round 2, then converges)
        partner_ask = round(current_price * (1.08 if r_num == 2 else 1.02), 2)
        eval_res, meta = evaluate_counteroffer(
            db=db,
            context={
                "round": r_num,
                "offered_price_inr": partner_ask,
                "max_spend_inr": req.max_spend_inr,
                "min_margin_pct": req.min_margin_pct,
                "max_delivery_days": req.max_delivery_days,
            },
            agent_id=f"agent-{initiator.id}",
            event_calls_so_far=event_calls,
            use_mock=req.use_mock,
        )
        event_calls += 1
        last_meta = meta

        next_price = eval_res.counter_price_inr or partner_ask
        valid_r, v_reason_r = _validate_constraints(
            next_price, prop.margin_pct, prop.delivery_days, req
        )
        if not valid_r:
            violations += 1
            log_llm_call(
                db=db,
                task_type="constraint_validation",
                agent_id=f"agent-{initiator.id}",
                model="validator",
                prompt_hash=compute_prompt_hash(
                    "constraint", f"{initiator.id}:{partner.id}:{r_num}"
                ),
                tokens_in=0,
                tokens_out=0,
                latency_ms=0.5,
                cache_hit=False,
                fallback_used=False,
                constraint_violation=True,
            )

        rounds.append(
            NegotiationRoundOut(
                round_number=r_num,
                actor=partner.name if eval_res.decision != "accept" else initiator.name,
                action=eval_res.decision,
                proposed_price_inr=next_price,
                margin_pct=prop.margin_pct,
                delivery_days=prop.delivery_days,
                terms=eval_res.reasoning,
                valid=valid_r,
                violation_reason=v_reason_r,
            )
        )

        if not valid_r:
            status = "rejected"
            final_price = None
            break

        current_price = next_price
        if eval_res.decision == "accept":
            status = "agreed"
            final_price = current_price
            break
        if eval_res.decision == "reject":
            status = "rejected"
            final_price = None
            break

    if status == "max_rounds_reached" and rounds and rounds[-1].valid:
        status = "agreed"
        final_price = current_price

    return NegotiateResponse(
        status=status,  # type: ignore[arg-type]
        initiator_name=initiator.name,
        partner_name=partner.name,
        rounds=rounds,
        final_price_inr=final_price,
        constraint_violations=violations,
        llm_meta=last_meta,
    )
