from sqlalchemy.orm import Session

from app.models.entities import Attribute, Edge, Entity
from app.schemas.schemas import ScoreBreakdown
from app.services.matchmaking import compute_pair_score
from app.utils.geo import haversine_km


def _partner_audience_size(ent: Entity) -> float:
    if ent.type == "influencer" and ent.follower_count > 0:
        return min(50.0, ent.follower_count / 1500.0)
    if ent.type == "business":
        return 12.0 + (ent.rating - 3.5) * 4.0
    if ent.type == "supplier":
        return 10.0
    return 9.0


def compute_reach_score(db: Session, entity_id: int) -> dict:
    """
    Deterministic Reach Score (0..100):
    reach = sum over confirmed edges of (partner_audience_size * audience_overlap * edge_strength)
            + 0.3 * sum over 2nd-degree of same, normalised 0..100.
    """
    entity = db.query(Entity).filter(Entity.id == entity_id).first()
    if not entity:
        return {"reach_score": 0.0, "first_degree_count": 0, "second_degree_count": 0}

    all_entities = {e.id: e for e in db.query(Entity).all()}
    attr_map: dict[int, set[str]] = {}
    for a in db.query(Attribute).all():
        attr_map.setdefault(a.entity_id, set()).add(a.value.lower().strip())

    confirmed_edges = db.query(Edge).filter(Edge.is_virtual == False).all()  # noqa: E712

    adj: dict[int, list[tuple[int, float]]] = {}
    for edge in confirmed_edges:
        adj.setdefault(edge.source_id, []).append((edge.target_id, edge.weight))
        adj.setdefault(edge.target_id, []).append((edge.source_id, edge.weight))

    src_attrs = attr_map.get(entity_id, set())
    first_neighbors = adj.get(entity_id, [])
    first_ids = {nid for nid, _ in first_neighbors}

    first_score = 0.0
    for nid, weight in first_neighbors:
        partner = all_entities.get(nid)
        if not partner:
            continue
        breakdown, _ = compute_pair_score(entity, partner, src_attrs, attr_map.get(nid, set()))
        aud = _partner_audience_size(partner)
        first_score += aud * max(0.25, breakdown.audience_overlap) * weight

    second_ids: set[int] = set()
    second_score = 0.0
    for nid, _ in first_neighbors:
        for nnid, nweight in adj.get(nid, []):
            if nnid == entity_id or nnid in first_ids or nnid in second_ids:
                continue
            second_ids.add(nnid)
            partner2 = all_entities.get(nnid)
            if not partner2:
                continue
            breakdown2, _ = compute_pair_score(entity, partner2, src_attrs, attr_map.get(nnid, set()))
            aud2 = _partner_audience_size(partner2)
            second_score += aud2 * max(0.2, breakdown2.audience_overlap) * nweight

    raw = first_score + 0.3 * second_score
    normalized = round(min(100.0, max(0.0, (raw / 120.0) * 100.0)), 1)
    return {
        "reach_score": normalized,
        "first_degree_count": len(first_ids),
        "second_degree_count": len(second_ids),
    }


def explain_match_plain_english(
    src: Entity,
    tgt: Entity,
    breakdown: ScoreBreakdown,
    distance_km: float,
    relation: str,
) -> str:
    """Deterministic plain-English 'why' explanation derived from score components."""
    aud_pct = int(round(breakdown.audience_overlap * 100))
    parts: list[str] = []
    if aud_pct >= 30:
        parts.append(f"Shares ~{aud_pct}% of your local audience")
    if breakdown.complementarity >= 0.75:
        parts.append(f"strong {relation.lower()} fit ({tgt.category.replace('_', ' ')})")
    elif tgt.type == "influencer" and tgt.follower_count > 0:
        parts.append(f"{tgt.follower_count:,} followers ({int(tgt.audience_city_pct)}% Pune)")
    if distance_km <= 2.5:
        parts.append(f"{distance_km:.1f} km away")
    else:
        parts.append(f"{distance_km:.1f} km in Pune")
    if breakdown.risk >= 0.65:
        parts.append("note: direct category overlap")
    return ", ".join(parts).capitalize() if parts else f"Compatible {tgt.category} partner {distance_km:.1f} km away"
