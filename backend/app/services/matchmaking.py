from sqlalchemy.orm import Session

from app.models.entities import Attribute, Edge, Entity
from app.schemas.schemas import MatchCandidate, ScoreBreakdown
from app.utils.geo import haversine_km

# Deterministic commercial complementarity pairs (symmetric lookup)
COMPLEMENTARY_PAIRS: dict[tuple[str, str], tuple[float, str]] = {
    ("bakery", "cafe"): (0.92, "DISTRIBUTES"),
    ("bakery", "restaurant"): (0.85, "DISTRIBUTES"),
    ("bakery", "event_planner"): (0.88, "COMPLEMENTS"),
    ("bakery", "florist"): (0.78, "COMPLEMENTS"),
    ("bakery", "photographer"): (0.80, "SERVES"),
    ("bakery", "influencer"): (0.86, "PROMOTES"),
    ("bakery", "flour_supplier"): (0.95, "SUPPLIES"),
    ("bakery", "packaging_supplier"): (0.90, "SUPPLIES"),
    ("bakery", "dairy_supplier"): (0.90, "SUPPLIES"),
    ("cafe", "bakery"): (0.92, "DISTRIBUTES"),
    ("cafe", "coffee_supplier"): (0.95, "SUPPLIES"),
    ("cafe", "dairy_supplier"): (0.88, "SUPPLIES"),
    ("cafe", "influencer"): (0.85, "PROMOTES"),
    ("cafe", "photographer"): (0.75, "SERVES"),
    ("cafe", "designer"): (0.72, "SERVES"),
    ("restaurant", "produce_supplier"): (0.92, "SUPPLIES"),
    ("restaurant", "dairy_supplier"): (0.85, "SUPPLIES"),
    ("restaurant", "packaging_supplier"): (0.84, "SUPPLIES"),
    ("restaurant", "delivery_partner"): (0.88, "SERVES"),
    ("restaurant", "influencer"): (0.86, "PROMOTES"),
    ("fitness_coach", "meal_prep"): (0.95, "REFERS"),
    ("fitness_coach", "physio_clinic"): (0.92, "REFERS"),
    ("fitness_coach", "influencer"): (0.85, "PROMOTES"),
    ("meal_prep", "physio_clinic"): (0.86, "COMPLEMENTS"),
    ("meal_prep", "produce_supplier"): (0.90, "SUPPLIES"),
    ("meal_prep", "packaging_supplier"): (0.88, "SUPPLIES"),
    ("meal_prep", "delivery_partner"): (0.85, "SERVES"),
    ("meal_prep", "influencer"): (0.84, "PROMOTES"),
    ("physio_clinic", "fitness_coach"): (0.92, "REFERS"),
    ("event_planner", "florist"): (0.92, "COMPLEMENTS"),
    ("event_planner", "photographer"): (0.90, "SERVES"),
    ("event_planner", "bakery"): (0.88, "COMPLEMENTS"),
    ("florist", "bakery"): (0.78, "COMPLEMENTS"),
    ("florist", "photographer"): (0.75, "COMPLEMENTS"),
    ("retail", "marketing_freelancer"): (0.82, "SERVES"),
    ("retail", "designer"): (0.80, "SERVES"),
    ("retail", "influencer"): (0.80, "PROMOTES"),
    ("retail", "packaging_supplier"): (0.78, "SUPPLIES"),
}

# Weights for Score(i,j) = alpha*A + beta*C + gamma*G + delta*B - lambda*R
ALPHA = 0.22
BETA = 0.35
GAMMA = 0.18
DELTA = 0.25
LAMBDA = 0.30


def _norm_category(ent: Entity) -> str:
    if ent.type in ("freelancer", "influencer", "supplier"):
        return ent.category.lower().strip()
    return ent.category.lower().strip()


def compute_pair_score(
    src: Entity,
    tgt: Entity,
    src_attrs: set[str],
    tgt_attrs: set[str],
) -> tuple[ScoreBreakdown, str]:
    """Purely deterministic multi-objective compatibility scoring."""
    # A: Audience overlap via shared attributes
    if src_attrs and tgt_attrs:
        overlap = len(src_attrs & tgt_attrs) / max(1, len(src_attrs | tgt_attrs))
        audience_overlap = min(1.0, overlap * 2.2)
    else:
        audience_overlap = 0.15

    if tgt.type == "influencer" and tgt.audience_city_pct > 0:
        audience_overlap = min(1.0, audience_overlap + (tgt.audience_city_pct / 100.0) * 0.35)

    # C: Commercial complementarity
    c1, c2 = _norm_category(src), _norm_category(tgt)
    pair_info = COMPLEMENTARY_PAIRS.get((c1, c2)) or COMPLEMENTARY_PAIRS.get((c2, c1))
    if pair_info:
        complementarity, relation = pair_info
    elif tgt.type == "influencer":
        complementarity, relation = 0.78, "PROMOTES"
    elif tgt.type == "freelancer":
        complementarity, relation = 0.72, "SERVES"
    elif tgt.type == "supplier":
        complementarity, relation = 0.65, "SUPPLIES"
    elif src.type == tgt.type and c1 != c2:
        complementarity, relation = 0.55, "COMPLEMENTS"
    else:
        complementarity, relation = 0.25, "COMPLEMENTS"

    # G: Geographical compatibility (Pune locality ~5km radius)
    dist = haversine_km(src.lat, src.lng, tgt.lat, tgt.lng)
    geo_compat = max(0.0, 1.0 - (dist / 6.0))

    # B: Expected mutual economic benefit
    tier_map = {"budget": 1, "mid": 2, "premium": 3}
    tier_diff = abs(tier_map.get(src.price_tier, 2) - tier_map.get(tgt.price_tier, 2))
    tier_align = 1.0 - (tier_diff * 0.25)
    rating_factor = min(1.0, tgt.rating / 5.0)
    economic_benefit = round(0.5 * tier_align + 0.5 * rating_factor, 4)

    # R: Competition & collaboration risk
    if src.type == tgt.type == "business" and c1 == c2:
        risk = 0.85
    elif src.type == tgt.type == "supplier" and c1 == c2:
        risk = 0.75
    else:
        risk = max(0.05, 0.25 - (rating_factor * 0.15))

    total = (
        ALPHA * audience_overlap
        + BETA * complementarity
        + GAMMA * geo_compat
        + DELTA * economic_benefit
        - LAMBDA * risk
    )
    total = round(max(0.0, min(1.0, total)), 4)

    breakdown = ScoreBreakdown(
        audience_overlap=round(audience_overlap, 4),
        complementarity=round(complementarity, 4),
        geo_compatibility=round(geo_compat, 4),
        economic_benefit=round(economic_benefit, 4),
        risk=round(risk, 4),
        total_score=total,
    )
    return breakdown, relation


def rank_matches(
    db: Session, entity_id: int, limit: int = 8
) -> list[MatchCandidate]:
    """Rank top commercial partners for an entity deterministically."""
    src = db.query(Entity).filter(Entity.id == entity_id).first()
    if not src:
        return []

    all_entities = db.query(Entity).filter(Entity.id != entity_id).all()
    all_attrs = db.query(Attribute).all()
    attr_map: dict[int, set[str]] = {}
    for a in all_attrs:
        attr_map.setdefault(a.entity_id, set()).add(a.value.lower().strip())

    existing_edges = db.query(Edge).filter(
        (Edge.source_id == entity_id) | (Edge.target_id == entity_id)
    ).all()
    virtual_partners = {
        (e.target_id if e.source_id == entity_id else e.source_id): e.is_virtual
        for e in existing_edges
    }

    src_attrs = attr_map.get(src.id, set())
    candidates: list[MatchCandidate] = []
    for tgt in all_entities:
        tgt_attrs = attr_map.get(tgt.id, set())
        breakdown, relation = compute_pair_score(src, tgt, src_attrs, tgt_attrs)
        dist = round(haversine_km(src.lat, src.lng, tgt.lat, tgt.lng), 2)
        candidates.append(
            MatchCandidate(
                entity_id=tgt.id,
                name=tgt.name,
                type=tgt.type,
                category=tgt.category,
                relation_suggestion=relation,
                distance_km=dist,
                is_virtual=virtual_partners.get(tgt.id, True),
                breakdown=breakdown,
            )
        )

    candidates.sort(key=lambda c: c.breakdown.total_score, reverse=True)
    return candidates[:limit]


def create_virtual_edges_for_entity(
    db: Session, entity_id: int, top_k: int = 4
) -> int:
    """Create cold-start virtual edges for a newly onboarded or isolated entity."""
    matches = rank_matches(db, entity_id, limit=top_k)
    created = 0
    for m in matches:
        exists = (
            db.query(Edge)
            .filter(
                ((Edge.source_id == entity_id) & (Edge.target_id == m.entity_id))
                | ((Edge.source_id == m.entity_id) & (Edge.target_id == entity_id))
            )
            .first()
        )
        if not exists:
            db.add(
                Edge(
                    source_id=entity_id,
                    target_id=m.entity_id,
                    relation_type=m.relation_suggestion,
                    weight=m.breakdown.total_score,
                    is_virtual=True,
                )
            )
            created += 1
    db.commit()
    return created
