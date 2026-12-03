import networkx as nx
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.database import get_db
from app.graph.engine import build_nx_graph, detect_communities
from app.models.entities import Attribute, Edge, Entity, Negotiation, UserAccount
from app.services.matchmaking import compute_pair_score, rank_matches
from app.services.reach import compute_reach_score, explain_match_plain_english
from app.utils.auth import get_current_user
from app.utils.geo import haversine_km

router = APIRouter(tags=["My Network"])


@router.get("/network/me")
def get_my_network(
    depth: int = 2,
    current_user: UserAccount = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    eid = current_user.entity_id
    me = db.query(Entity).filter(Entity.id == eid).first()
    if not me:
        raise HTTPException(status_code=404, detail="Entity not found")

    all_entities = {e.id: e for e in db.query(Entity).all()}
    all_edges = db.query(Edge).all()
    comm_map = detect_communities(db)
    attr_map: dict[int, set[str]] = {}
    for a in db.query(Attribute).all():
        attr_map.setdefault(a.entity_id, set()).add(a.value.lower().strip())

    # Active negotiations involving me
    active_negs = (
        db.query(Negotiation)
        .filter(
            ((Negotiation.initiator_id == eid) | (Negotiation.partner_id == eid)),
            Negotiation.state.in_(["PROPOSED", "COUNTERED", "AGREED", "PENDING_APPROVAL"]),
        )
        .all()
    )
    negotiating_partners = {
        (n.partner_id if n.initiator_id == eid else n.initiator_id): n
        for n in active_negs
    }

    # Build ego-network edges around eid
    adj: dict[int, list[Edge]] = {}
    for edge in all_edges:
        adj.setdefault(edge.source_id, []).append(edge)
        adj.setdefault(edge.target_id, []).append(edge)

    included_ids: set[int] = {eid}
    hop_map: dict[int, int] = {eid: 0}
    edge_lookup: dict[tuple[int, int], Edge] = {}

    # 1st-degree
    for edge in adj.get(eid, []):
        other_id = edge.target_id if edge.source_id == eid else edge.source_id
        if other_id not in all_entities:
            continue
        included_ids.add(other_id)
        hop_map[other_id] = 1
        key = (min(eid, other_id), max(eid, other_id))
        edge_lookup[key] = edge

    # 2nd-degree if depth >= 2
    first_deg_ids = [nid for nid, h in hop_map.items() if h == 1]
    if depth >= 2:
        for fid in first_deg_ids:
            for edge in adj.get(fid, []):
                if edge.is_virtual:
                    continue
                other_id = edge.target_id if edge.source_id == fid else edge.source_id
                if other_id not in all_entities or other_id == eid:
                    continue
                if other_id not in included_ids:
                    included_ids.add(other_id)
                    hop_map[other_id] = 2
                key = (min(fid, other_id), max(fid, other_id))
                if key not in edge_lookup:
                    edge_lookup[key] = edge

    # Ensure at least 4 virtual suggested opportunities are visible if user has few connections
    if len(first_deg_ids) < 3:
        top_sug = rank_matches(db, eid, limit=4)
        for m in top_sug:
            if m.entity_id not in included_ids:
                included_ids.add(m.entity_id)
                hop_map[m.entity_id] = 1
                key = (min(eid, m.entity_id), max(eid, m.entity_id))
                edge_lookup[key] = Edge(
                    id=90000 + m.entity_id,
                    source_id=eid,
                    target_id=m.entity_id,
                    relation_type=m.relation_suggestion,
                    weight=m.breakdown.total_score,
                    is_virtual=True,
                    deal_value=0.0,
                )

    reach_info = compute_reach_score(db, eid)
    me_attrs = attr_map.get(eid, set())

    nodes = []
    for nid in sorted(included_ids):
        ent = all_entities[nid]
        dist = round(haversine_km(me.lat, me.lng, ent.lat, ent.lng), 2) if nid != eid else 0.0
        breakdown, rel_sug = compute_pair_score(me, ent, me_attrs, attr_map.get(nid, set()))
        shared_tags = sorted(list(me_attrs & attr_map.get(nid, set())))
        edge_to_me = edge_lookup.get((min(eid, nid), max(eid, nid)))
        neg = negotiating_partners.get(nid)

        if nid == eid:
            status_str = "self"
            rel_label = "SELF"
            strength = 1.0
            deal_val = 0.0
        elif neg:
            status_str = "negotiating"
            rel_label = neg.relation_type
            strength = edge_to_me.weight if edge_to_me else breakdown.total_score
            deal_val = neg.proposed_price_inr
        elif edge_to_me and not edge_to_me.is_virtual:
            status_str = "confirmed"
            rel_label = edge_to_me.relation_type
            strength = edge_to_me.weight
            deal_val = edge_to_me.deal_value or 15000.0
        else:
            status_str = "virtual"
            rel_label = edge_to_me.relation_type if edge_to_me else rel_sug
            strength = edge_to_me.weight if edge_to_me else breakdown.total_score
            deal_val = 0.0

        nodes.append(
            {
                "id": ent.id,
                "name": ent.name,
                "type": ent.type,
                "category": ent.category,
                "description": ent.description,
                "rating": ent.rating,
                "price_tier": ent.price_tier,
                "hop": hop_map.get(nid, 2),
                "distance_km": dist,
                "relationship_type": rel_label,
                "strength": round(strength, 3),
                "deal_value": deal_val,
                "last_interaction": (
                    edge_to_me.last_interaction.isoformat()
                    if edge_to_me and edge_to_me.last_interaction
                    else None
                ),
                "status": status_str,
                "community_id": comm_map.get(ent.id, 0),
                "shared_audience": shared_tags,
                "why": (
                    "Your business hub"
                    if nid == eid
                    else explain_match_plain_english(me, ent, breakdown, dist, rel_label)
                ),
                "breakdown": breakdown.model_dump(),
                "follower_count": ent.follower_count,
            }
        )

    links = []
    for (s, t), edge in edge_lookup.items():
        neg = None
        if s == eid:
            neg = negotiating_partners.get(t)
        elif t == eid:
            neg = negotiating_partners.get(s)

        link_status = "negotiating" if neg else ("virtual" if edge.is_virtual else "confirmed")
        links.append(
            {
                "id": edge.id or (s * 1000 + t),
                "source": edge.source_id,
                "target": edge.target_id,
                "relation_type": edge.relation_type,
                "weight": round(edge.weight, 3),
                "is_virtual": link_status != "confirmed",
                "status": link_status,
                "deal_value": edge.deal_value,
            }
        )

    communities_present = len({n["community_id"] for n in nodes})
    return {
        "center_id": eid,
        "nodes": nodes,
        "links": links,
        "stats": {
            "connections": reach_info["first_degree_count"],
            "second_degree_reach": reach_info["second_degree_count"],
            "communities": communities_present,
            "reach_score": reach_info["reach_score"],
        },
        "network_effect": {
            "summary": f"Your {reach_info['first_degree_count']} direct deal(s) unlocked {reach_info['second_degree_count']} 2nd-degree opportunities across {communities_present} local Pune communities.",
            "reach_score": reach_info["reach_score"],
        },
    }


@router.get("/network/path/{target_id}")
def get_shortest_path(
    target_id: int,
    current_user: UserAccount = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    g = build_nx_graph(db)
    eid = current_user.entity_id
    if not g.has_node(eid) or not g.has_node(target_id):
        raise HTTPException(status_code=404, detail="Node not in graph")
    try:
        path_ids = nx.shortest_path(g, source=eid, target=target_id)
    except nx.NetworkXNoPath:
        return {"connected": False, "path": [], "path_names": []}

    ents = {e.id: e.name for e in db.query(Entity).filter(Entity.id.in_(path_ids)).all()}
    return {
        "connected": True,
        "path": path_ids,
        "path_names": [ents.get(pid, str(pid)) for pid in path_ids],
    }
