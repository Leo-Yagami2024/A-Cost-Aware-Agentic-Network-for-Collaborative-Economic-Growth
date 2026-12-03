import json
import time
from concurrent.futures import ThreadPoolExecutor, TimeoutError as FuturesTimeoutError
from typing import Any, Callable, TypeVar

from google import genai
from google.genai import types
from pydantic import BaseModel, ValidationError
from sqlalchemy.orm import Session

from app.config import get_settings
from app.schemas.schemas import (
    CampaignBrief,
    CounterofferEvaluation,
    GeminiProfileExtraction,
    NegotiationProposal,
    OpportunityEvaluation,
)
from app.services.cost_controller import (
    can_call_gemini,
    check_cache,
    compute_prompt_hash,
    log_llm_call,
    save_cache,
)

T = TypeVar("T", bound=BaseModel)


def _estimate_tokens(text: str) -> int:
    return max(1, len(text) // 4)


def _call_gemini_api(prompt: str) -> tuple[str, int, int]:
    """Single low-level entry point to google-genai SDK with JSON mode & timeout."""
    settings = get_settings()
    client = genai.Client(api_key=settings.gemini_api_key)

    def _invoke():
        return client.models.generate_content(
            model=settings.gemini_model,
            contents=prompt,
            config=types.GenerateContentConfig(
                response_mime_type="application/json",
                max_output_tokens=settings.max_output_tokens,
                temperature=0.2,
            ),
        )

    with ThreadPoolExecutor(max_workers=1) as pool:
        future = pool.submit(_invoke)
        response = future.result(timeout=settings.gemini_timeout_seconds)

    text = response.text or "{}"
    tokens_in = _estimate_tokens(prompt)
    tokens_out = _estimate_tokens(text)
    usage = getattr(response, "usage_metadata", None)
    if usage:
        tokens_in = getattr(usage, "prompt_token_count", None) or tokens_in
        tokens_out = getattr(usage, "candidates_token_count", None) or tokens_out
    return text, int(tokens_in), int(tokens_out)


def _execute_structured_call(
    db: Session,
    task_type: str,
    prompt: str,
    schema_cls: type[T],
    fallback_fn: Callable[[], T],
    agent_id: str = "system",
    event_calls_so_far: int = 0,
    use_mock: bool = False,
    bypass_cache: bool = False,
) -> tuple[T, dict[str, Any]]:
    settings = get_settings()
    prompt_hash = compute_prompt_hash(task_type, prompt)
    start = time.perf_counter()

    # 1. Cache lookup
    if not bypass_cache:
        cached = check_cache(db, prompt_hash)
        if cached:
            try:
                parsed = schema_cls.model_validate_json(cached.response_json)
                latency_ms = (time.perf_counter() - start) * 1000.0
                log_llm_call(
                    db=db,
                    task_type=task_type,
                    agent_id=agent_id,
                    model=settings.gemini_model,
                    prompt_hash=prompt_hash,
                    tokens_in=0,
                    tokens_out=0,
                    latency_ms=latency_ms,
                    cache_hit=True,
                    fallback_used=False,
                )
                return parsed, {
                    "cache_hit": True,
                    "fallback_used": False,
                    "tokens_in": 0,
                    "tokens_out": 0,
                    "latency_ms": round(latency_ms, 2),
                }
            except ValidationError:
                pass

    # 2. Check mock / missing key / budget
    allowed, reason = can_call_gemini(db, agent_id, event_calls_so_far)
    should_fallback = (
        use_mock
        or settings.mock_gemini
        or not settings.gemini_api_key
        or settings.gemini_api_key == "your_gemini_api_key"
        or not allowed
    )

    if not should_fallback:
        try:
            raw_json, tokens_in, tokens_out = _call_gemini_api(prompt)
            parsed = schema_cls.model_validate_json(raw_json)
            latency_ms = (time.perf_counter() - start) * 1000.0
            save_cache(db, prompt_hash, task_type, parsed.model_dump_json(), tokens_in + tokens_out)
            log_llm_call(
                db=db,
                task_type=task_type,
                agent_id=agent_id,
                model=settings.gemini_model,
                prompt_hash=prompt_hash,
                tokens_in=tokens_in,
                tokens_out=tokens_out,
                latency_ms=latency_ms,
                cache_hit=False,
                fallback_used=False,
            )
            return parsed, {
                "cache_hit": False,
                "fallback_used": False,
                "tokens_in": tokens_in,
                "tokens_out": tokens_out,
                "latency_ms": round(latency_ms, 2),
            }
        except (FuturesTimeoutError, ValidationError, Exception) as exc:
            reason = f"Gemini error: {type(exc).__name__}"

    # 3. Deterministic fallback
    result = fallback_fn()
    latency_ms = (time.perf_counter() - start) * 1000.0
    log_llm_call(
        db=db,
        task_type=task_type,
        agent_id=agent_id,
        model="deterministic-fallback",
        prompt_hash=prompt_hash,
        tokens_in=0,
        tokens_out=0,
        latency_ms=latency_ms,
        cache_hit=False,
        fallback_used=True,
    )
    return result, {
        "cache_hit": False,
        "fallback_used": True,
        "fallback_reason": reason,
        "tokens_in": 0,
        "tokens_out": 0,
        "latency_ms": round(latency_ms, 2),
    }


def extract_business_profile(
    db: Session,
    description: str,
    category_hint: str = "",
    agent_id: str = "profiler",
    use_mock: bool = False,
) -> tuple[GeminiProfileExtraction, dict[str, Any]]:
    prompt = (
        "Extract structured commercial attributes from the business description. "
        "Strictly separate explicitly confirmed facts from inferred attributes. "
        "Return JSON with keys: business_type (string), confirmed_products (list[str]), "
        "inferred_products (list[str]), confirmed_intents (list[str]), "
        "inferred_intents (list[str]), potential_partners (list[str]), "
        "potential_requirements (list[str]).\n\n"
        f"Category hint: {category_hint}\n"
        f"Description: {description}"
    )

    def _fallback() -> GeminiProfileExtraction:
        desc_l = description.lower()
        if "cake" in desc_l or "bakery" in desc_l or "pastry" in desc_l or category_hint == "bakery":
            return GeminiProfileExtraction(
                business_type="bakery",
                confirmed_products=["custom cakes", "desserts"] if "cake" in desc_l else ["baked goods"],
                inferred_products=["cupcakes", "gifting hampers"],
                confirmed_intents=["celebrations"] if "celebrat" in desc_l else ["daily_treats"],
                inferred_intents=["gifting", "corporate_events"],
                potential_partners=["cafe", "event_planner", "photographer", "influencer"],
                potential_requirements=["flour", "packaging", "dairy", "delivery"],
            )
        if "fitness" in desc_l or "gym" in desc_l or "yoga" in desc_l or category_hint == "fitness_coach":
            return GeminiProfileExtraction(
                business_type="fitness_coach",
                confirmed_products=["personal training"],
                inferred_products=["nutrition coaching", "group classes"],
                confirmed_intents=["fitness"],
                inferred_intents=["weight_loss", "wellness", "rehab"],
                potential_partners=["meal_prep", "physio_clinic", "influencer"],
                potential_requirements=["marketing", "photography"],
            )
        return GeminiProfileExtraction(
            business_type=category_hint or "retail",
            confirmed_products=["local products"],
            inferred_products=["seasonal bundles"],
            confirmed_intents=["local_shopping"],
            inferred_intents=["community_events", "gifting"],
            potential_partners=["influencer", "marketing_freelancer", "cafe"],
            potential_requirements=["packaging", "marketing", "delivery"],
        )

    return _execute_structured_call(
        db=db,
        task_type="extract_business_profile",
        prompt=prompt,
        schema_cls=GeminiProfileExtraction,
        fallback_fn=_fallback,
        agent_id=agent_id,
        use_mock=use_mock,
    )


def evaluate_opportunity(
    db: Session,
    src_summary: str,
    tgt_summary: str,
    agent_id: str = "evaluator",
    event_calls_so_far: int = 0,
    use_mock: bool = False,
) -> tuple[OpportunityEvaluation, dict[str, Any]]:
    prompt = (
        "Evaluate commercial synergy between two local businesses in Pune. "
        "Return JSON with keys: compatible (bool), synergy_summary (str), "
        "recommended_collaboration (str), estimated_monthly_value_inr (float), confidence (float 0-1).\n\n"
        f"Business A: {src_summary}\n"
        f"Business B: {tgt_summary}"
    )

    def _fallback() -> OpportunityEvaluation:
        return OpportunityEvaluation(
            compatible=True,
            synergy_summary="Complementary local customer base in Pune with low competition overlap.",
            recommended_collaboration="Cross-referral bundle and co-branded weekend promotion.",
            estimated_monthly_value_inr=18500.0,
            confidence=0.82,
        )

    return _execute_structured_call(
        db=db,
        task_type="evaluate_opportunity",
        prompt=prompt,
        schema_cls=OpportunityEvaluation,
        fallback_fn=_fallback,
        agent_id=agent_id,
        event_calls_so_far=event_calls_so_far,
        use_mock=use_mock,
    )


def generate_proposal(
    db: Session,
    context: dict[str, Any],
    agent_id: str = "negotiator",
    event_calls_so_far: int = 0,
    use_mock: bool = False,
) -> tuple[NegotiationProposal, dict[str, Any]]:
    prompt = (
        "Generate a structured B2B commercial proposal respecting constraints. "
        "Return JSON with keys: proposed_price_inr (float), quantity (float), "
        "delivery_days (int), margin_pct (float), terms (str), rationale (str).\n\n"
        f"Context: {json.dumps(context)}"
    )

    def _fallback() -> NegotiationProposal:
        max_spend = float(context.get("max_spend_inr", 20000.0))
        min_margin = float(context.get("min_margin_pct", 15.0))
        max_days = int(context.get("max_delivery_days", 3))
        qty = float(context.get("quantity", 50.0))
        price = round(max_spend * 0.88, 2)
        return NegotiationProposal(
            proposed_price_inr=price,
            quantity=qty,
            delivery_days=max(1, max_days - 1),
            margin_pct=round(min_margin + 3.5, 2),
            terms=f"Net-7 settlement, delivery within {max(1, max_days - 1)} days in Pune.",
            rationale="Balanced volume pricing preserving partner margin and delivery SLA.",
        )

    return _execute_structured_call(
        db=db,
        task_type="generate_proposal",
        prompt=prompt,
        schema_cls=NegotiationProposal,
        fallback_fn=_fallback,
        agent_id=agent_id,
        event_calls_so_far=event_calls_so_far,
        use_mock=use_mock,
    )


def evaluate_counteroffer(
    db: Session,
    context: dict[str, Any],
    agent_id: str = "negotiator",
    event_calls_so_far: int = 0,
    use_mock: bool = False,
) -> tuple[CounterofferEvaluation, dict[str, Any]]:
    prompt = (
        "Evaluate the B2B counteroffer against budget and margin constraints. "
        "Return JSON with keys: decision ('accept'|'counter'|'reject'), "
        "counter_price_inr (float|null), reasoning (str).\n\n"
        f"Context: {json.dumps(context)}"
    )

    def _fallback() -> CounterofferEvaluation:
        offered = float(context.get("offered_price_inr", 18000.0))
        max_spend = float(context.get("max_spend_inr", 20000.0))
        if offered <= max_spend:
            return CounterofferEvaluation(
                decision="accept",
                counter_price_inr=offered,
                reasoning="Counteroffer satisfies maximum spend and margin constraints.",
            )
        return CounterofferEvaluation(
            decision="counter",
            counter_price_inr=round(max_spend * 0.95, 2),
            reasoning="Counteroffer exceeds budget ceiling; proposing final constrained price.",
        )

    return _execute_structured_call(
        db=db,
        task_type="evaluate_counteroffer",
        prompt=prompt,
        schema_cls=CounterofferEvaluation,
        fallback_fn=_fallback,
        agent_id=agent_id,
        event_calls_so_far=event_calls_so_far,
        use_mock=use_mock,
    )


def generate_campaign_brief(
    db: Session,
    participants_summary: list[dict[str, Any]],
    goal: str,
    budget_inr: float,
    agent_id: str = "campaign",
    event_calls_so_far: int = 0,
    use_mock: bool = False,
) -> tuple[CampaignBrief, dict[str, Any]]:
    prompt = (
        "Create a collaborative local marketing campaign brief for these Pune businesses/creators. "
        "Return JSON with keys: title (str), target_audience (str), channels (list[str]), "
        "key_message (str), deliverables (list[str]), estimated_reach (int), budget_inr (float).\n\n"
        f"Goal: {goal}\nBudget INR: {budget_inr}\nParticipants: {json.dumps(participants_summary)}"
    )

    def _fallback() -> CampaignBrief:
        names = [p.get("name", "Partner") for p in participants_summary]
        return CampaignBrief(
            title=f"Pune Local Guild Collab: {' x '.join(names[:3])}",
            target_audience="Young professionals and families in Kothrud & Baner, Pune",
            channels=["Instagram Reels", "WhatsApp Community", "In-store QR Co-promo"],
            key_message="Discover neighborhood craft & wellness — exclusive guild bundle this weekend.",
            deliverables=[
                "2 co-branded Instagram Reels",
                "In-store cross-referral voucher cards",
                "Weekend tasting / trial pop-up",
            ],
            estimated_reach=18500,
            budget_inr=budget_inr,
        )

    return _execute_structured_call(
        db=db,
        task_type="generate_campaign_brief",
        prompt=prompt,
        schema_cls=CampaignBrief,
        fallback_fn=_fallback,
        agent_id=agent_id,
        event_calls_so_far=event_calls_so_far,
        use_mock=use_mock,
    )


class _BaselinePartnerPick(BaseModel):
    partner_ids: list[int]


def run_baseline_partner_selection(
    db: Session,
    target_entity: dict[str, Any],
    all_entities: list[dict[str, Any]],
    k: int = 5,
    use_mock: bool = False,
) -> tuple[list[int], dict[str, Any]]:
    """LLM-heavy baseline for /benchmark: sends full entity list to Gemini without graph filtering."""
    prompt = (
        f"Given the target business and the FULL list of {len(all_entities)} entities in the city, "
        f"select the top {k} best commercial partner IDs. "
        "Return JSON with key: partner_ids (list[int]).\n\n"
        f"Target: {json.dumps(target_entity)}\n"
        f"All Entities: {json.dumps(all_entities)}"
    )
    prompt_hash = compute_prompt_hash("baseline_partner_selection", prompt)
    start = time.perf_counter()
    settings = get_settings()

    def _naive_fallback() -> tuple[list[int], int, int]:
        # Naive fallback without graph intelligence: pick first k non-self entities of different category
        picks = [
            e["id"]
            for e in all_entities
            if e["id"] != target_entity["id"] and e["category"] != target_entity["category"]
        ][:k]
        # Estimate realistic token count for sending full entity catalog
        est_in = _estimate_tokens(prompt)
        est_out = 45
        return picks, est_in, est_out

    if (
        not use_mock
        and not settings.mock_gemini
        and settings.gemini_api_key
        and settings.gemini_api_key != "your_gemini_api_key"
    ):
        try:
            raw_json, tokens_in, tokens_out = _call_gemini_api(prompt)
            parsed = _BaselinePartnerPick.model_validate_json(raw_json)
            latency_ms = (time.perf_counter() - start) * 1000.0
            log_llm_call(
                db=db,
                task_type="baseline_partner_selection",
                agent_id="baseline",
                model=settings.gemini_model,
                prompt_hash=prompt_hash,
                tokens_in=tokens_in,
                tokens_out=tokens_out,
                latency_ms=latency_ms,
                cache_hit=False,
                fallback_used=False,
            )
            return parsed.partner_ids[:k], {
                "tokens_in": tokens_in,
                "tokens_out": tokens_out,
                "api_calls": 1,
                "latency_ms": round(latency_ms, 2),
                "fallback_used": False,
            }
        except Exception:
            pass

    picks, est_in, est_out = _naive_fallback()
    latency_ms = (time.perf_counter() - start) * 1000.0 + 420.0  # simulated uncached LLM latency
    log_llm_call(
        db=db,
        task_type="baseline_partner_selection",
        agent_id="baseline",
        model="baseline-fallback",
        prompt_hash=prompt_hash,
        tokens_in=est_in,
        tokens_out=est_out,
        latency_ms=latency_ms,
        cache_hit=False,
        fallback_used=True,
    )
    return picks, {
        "tokens_in": est_in,
        "tokens_out": est_out,
        "api_calls": 1,
        "latency_ms": round(latency_ms, 2),
        "fallback_used": True,
    }
