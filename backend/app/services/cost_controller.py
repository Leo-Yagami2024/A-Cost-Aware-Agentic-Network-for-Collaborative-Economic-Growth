import hashlib
from sqlalchemy import func
from sqlalchemy.orm import Session

from app.config import get_settings
from app.models.entities import CacheEntry, LLMCallLog
from app.schemas.schemas import CostMetricsResponse


def compute_prompt_hash(task_type: str, prompt: str) -> str:
    payload = f"{task_type}::{prompt}".encode("utf-8")
    return hashlib.sha256(payload).hexdigest()


def check_cache(db: Session, prompt_hash: str) -> CacheEntry | None:
    return db.query(CacheEntry).filter(CacheEntry.prompt_hash == prompt_hash).first()


def save_cache(
    db: Session,
    prompt_hash: str,
    task_type: str,
    response_json: str,
    tokens_saved: int,
) -> None:
    existing = check_cache(db, prompt_hash)
    if existing:
        return
    entry = CacheEntry(
        prompt_hash=prompt_hash,
        task_type=task_type,
        response_json=response_json,
        tokens_saved=tokens_saved,
    )
    db.add(entry)
    db.commit()


def get_agent_tokens_used(db: Session, agent_id: str) -> int:
    res = (
        db.query(func.coalesce(func.sum(LLMCallLog.tokens_in + LLMCallLog.tokens_out), 0))
        .filter(LLMCallLog.agent_id == agent_id)
        .scalar()
    )
    return int(res or 0)


def can_call_gemini(
    db: Session, agent_id: str, event_calls_so_far: int = 0
) -> tuple[bool, str]:
    settings = get_settings()
    if event_calls_so_far >= settings.max_agent_calls_per_event:
        return False, "MAX_AGENT_CALLS_PER_EVENT reached"
    used = get_agent_tokens_used(db, agent_id)
    if used >= settings.per_agent_token_budget:
        return False, "Per-agent token budget exhausted"
    return True, "ok"


def log_llm_call(
    db: Session,
    task_type: str,
    agent_id: str,
    model: str,
    prompt_hash: str,
    tokens_in: int,
    tokens_out: int,
    latency_ms: float,
    cache_hit: bool,
    fallback_used: bool,
    constraint_violation: bool = False,
) -> LLMCallLog:
    row = LLMCallLog(
        task_type=task_type,
        agent_id=agent_id,
        model=model,
        prompt_hash=prompt_hash,
        tokens_in=tokens_in,
        tokens_out=tokens_out,
        latency_ms=round(latency_ms, 2),
        cache_hit=cache_hit,
        fallback_used=fallback_used,
        constraint_violation=constraint_violation,
    )
    db.add(row)
    db.commit()
    db.refresh(row)
    return row


def get_cost_metrics(db: Session) -> CostMetricsResponse:
    logs = db.query(LLMCallLog).order_by(LLMCallLog.id.desc()).all()
    total_calls = len(logs)
    cache_hits = sum(1 for l in logs if l.cache_hit)
    fallback_calls = sum(1 for l in logs if l.fallback_used)
    constraint_violations = sum(1 for l in logs if l.constraint_violation)
    total_tokens_in = sum(l.tokens_in for l in logs)
    total_tokens_out = sum(l.tokens_out for l in logs)
    avg_latency = (
        round(sum(l.latency_ms for l in logs) / total_calls, 2) if total_calls else 0.0
    )
    # Approximate Gemini Flash pricing: $0.10 / 1M input, $0.40 / 1M output
    estimated_cost = round(
        (total_tokens_in / 1_000_000) * 0.10 + (total_tokens_out / 1_000_000) * 0.40,
        6,
    )
    recent = [
        {
            "id": l.id,
            "task_type": l.task_type,
            "agent_id": l.agent_id,
            "model": l.model,
            "tokens_in": l.tokens_in,
            "tokens_out": l.tokens_out,
            "latency_ms": l.latency_ms,
            "cache_hit": l.cache_hit,
            "fallback_used": l.fallback_used,
            "constraint_violation": l.constraint_violation,
            "created_at": l.created_at.isoformat() if l.created_at else None,
        }
        for l in logs[:25]
    ]
    return CostMetricsResponse(
        total_calls=total_calls,
        cache_hits=cache_hits,
        fallback_calls=fallback_calls,
        constraint_violations=constraint_violations,
        total_tokens_in=total_tokens_in,
        total_tokens_out=total_tokens_out,
        avg_latency_ms=avg_latency,
        estimated_cost_usd=estimated_cost,
        recent_logs=recent,
    )
