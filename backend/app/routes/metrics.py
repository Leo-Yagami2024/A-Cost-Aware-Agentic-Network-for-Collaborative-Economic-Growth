import json
import time
from pathlib import Path
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.database import get_db
from app.models.entities import Entity
from app.schemas.schemas import (
    BenchmarkRequest,
    BenchmarkResponse,
    CostMetricsResponse,
    PipelineMetrics,
)
from app.services.cost_controller import get_cost_metrics
from app.services.gemini_service import (
    evaluate_opportunity,
    run_baseline_partner_selection,
)
from app.services.matchmaking import rank_matches

router = APIRouter(tags=["Metrics & Benchmark"])

GROUND_TRUTH_PATH = (
    Path(__file__).resolve().parents[3] / "data" / "ground_truth.json"
)


def _load_ground_truth() -> dict[str, list[int]]:
    if not GROUND_TRUTH_PATH.exists():
        return {}
    with open(GROUND_TRUTH_PATH, "r", encoding="utf-8") as f:
        return json.load(f)


def _precision_at_k(predicted: list[int], truth: list[int], k: int) -> float:
    if k <= 0 or not truth:
        return 0.0
    top_k = predicted[:k]
    hits = sum(1 for pid in top_k if pid in set(truth))
    return round(hits / k, 4)


@router.get("/metrics/cost", response_model=CostMetricsResponse)
def cost_metrics(db: Session = Depends(get_db)):
    return get_cost_metrics(db)


@router.post("/benchmark", response_model=BenchmarkResponse)
def run_benchmark(payload: BenchmarkRequest, db: Session = Depends(get_db)):
    gt = _load_ground_truth()
    target_id = payload.business_id
    if not target_id:
        if gt:
            target_id = int(next(iter(gt.keys())))
        else:
            first_biz = db.query(Entity).filter(Entity.type == "business").first()
            if not first_biz:
                raise HTTPException(status_code=404, detail="No businesses in database")
            target_id = first_biz.id

    target = db.query(Entity).filter(Entity.id == target_id).first()
    if not target:
        raise HTTPException(status_code=404, detail="Target business not found")

    truth_ids = gt.get(str(target.id), [])
    all_entities = db.query(Entity).all()
    entity_map = {e.id: e.name for e in all_entities}

    # (a) LLM-heavy baseline: send full entity list to Gemini
    all_summary = [
        {
            "id": e.id,
            "name": e.name,
            "type": e.type,
            "category": e.category,
            "price_tier": e.price_tier,
            "description": e.description,
        }
        for e in all_entities
    ]
    target_summary = next((x for x in all_summary if x["id"] == target.id), {})
    base_ids, base_meta = run_baseline_partner_selection(
        db=db,
        target_entity=target_summary,
        all_entities=all_summary,
        k=payload.k,
        use_mock=payload.use_mock,
    )
    base_violations = sum(1 for pid in base_ids if pid not in entity_map or pid == target.id)
    baseline_metrics = PipelineMetrics(
        tokens_in=base_meta["tokens_in"],
        tokens_out=base_meta["tokens_out"],
        total_tokens=base_meta["tokens_in"] + base_meta["tokens_out"],
        api_calls=base_meta["api_calls"],
        latency_ms=base_meta["latency_ms"],
        precision_at_k=_precision_at_k(base_ids, truth_ids, payload.k),
        constraint_violations=base_violations,
        recommended_ids=base_ids,
        recommended_names=[entity_map.get(pid, f"Unknown #{pid}") for pid in base_ids],
    )

    # (b) GuildForge hybrid pipeline: deterministic graph scoring + 1 compressed Gemini evaluation on top-1
    t0 = time.perf_counter()
    matches = rank_matches(db, target.id, limit=payload.k)
    gf_ids = [m.entity_id for m in matches]
    top_match = matches[0] if matches else None
    gf_tokens_in = 0
    gf_tokens_out = 0
    gf_calls = 0
    if top_match:
        _, eval_meta = evaluate_opportunity(
            db=db,
            src_summary=f"{target.name} ({target.category}, {target.price_tier})",
            tgt_summary=f"{top_match.name} ({top_match.category}, score={top_match.breakdown.total_score})",
            agent_id="benchmark-guildforge",
            use_mock=payload.use_mock,
        )
        gf_tokens_in = int(eval_meta.get("tokens_in", 0))
        gf_tokens_out = int(eval_meta.get("tokens_out", 0))
        gf_calls = 0 if eval_meta.get("cache_hit") or eval_meta.get("fallback_used") else 1
    gf_latency = round((time.perf_counter() - t0) * 1000.0, 2)

    guildforge_metrics = PipelineMetrics(
        tokens_in=gf_tokens_in,
        tokens_out=gf_tokens_out,
        total_tokens=gf_tokens_in + gf_tokens_out,
        api_calls=gf_calls,
        latency_ms=gf_latency,
        precision_at_k=_precision_at_k(gf_ids, truth_ids, payload.k),
        constraint_violations=0,
        recommended_ids=gf_ids,
        recommended_names=[entity_map.get(pid, f"Unknown #{pid}") for pid in gf_ids],
    )

    base_total = max(1, baseline_metrics.total_tokens)
    savings_pct = round(
        ((base_total - guildforge_metrics.total_tokens) / base_total) * 100.0, 2
    )
    speedup = round(
        baseline_metrics.latency_ms / max(0.1, guildforge_metrics.latency_ms), 2
    )

    return BenchmarkResponse(
        business_id=target.id,
        business_name=target.name,
        k=payload.k,
        ground_truth_ids=truth_ids,
        baseline=baseline_metrics,
        guildforge=guildforge_metrics,
        token_savings_pct=savings_pct,
        latency_speedup=speedup,
    )
