from collections import Counter
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.database import get_db
from app.graph.engine import build_nx_graph, detect_communities
from app.models.entities import Edge, Entity
from app.schemas.schemas import (
    CommunityOut,
    GraphEdge,
    GraphNode,
    GraphResponse,
    MatchCandidate,
)
from app.services.matchmaking import rank_matches

router = APIRouter(tags=["Graph & Matchmaking"])


@router.get("/graph", response_model=GraphResponse)
def get_graph(db: Session = Depends(get_db)):
    g = build_nx_graph(db)
    comm_map = detect_communities(db)
    entities = db.query(Entity).all()
    edges = db.query(Edge).all()

    nodes = [
        GraphNode(
            id=e.id,
            name=e.name,
            type=e.type,
            category=e.category,
            price_tier=e.price_tier,
            rating=e.rating,
            lat=e.lat,
            lng=e.lng,
            description=e.description,
            degree=int(g.degree(e.id)) if g.has_node(e.id) else 0,
            community_id=comm_map.get(e.id, 0),
        )
        for e in entities
    ]
    graph_edges = [
        GraphEdge(
            id=edge.id,
            source=edge.source_id,
            target=edge.target_id,
            relation_type=edge.relation_type,
            weight=edge.weight,
            is_virtual=edge.is_virtual,
        )
        for edge in edges
    ]
    return GraphResponse(nodes=nodes, edges=graph_edges)


@router.get("/matches/{entity_id}", response_model=list[MatchCandidate])
def get_matches(entity_id: int, limit: int = 8, db: Session = Depends(get_db)):
    entity = db.query(Entity).filter(Entity.id == entity_id).first()
    if not entity:
        raise HTTPException(status_code=404, detail="Entity not found")
    return rank_matches(db, entity_id, limit=limit)


@router.get("/communities/{entity_id}", response_model=CommunityOut)
def get_community(entity_id: int, db: Session = Depends(get_db)):
    entity = db.query(Entity).filter(Entity.id == entity_id).first()
    if not entity:
        raise HTTPException(status_code=404, detail="Entity not found")

    comm_map = detect_communities(db)
    target_comm = comm_map.get(entity_id, 0)
    member_ids = [eid for eid, cid in comm_map.items() if cid == target_comm]
    members = db.query(Entity).filter(Entity.id.in_(member_ids)).all()
    top_cats = [
        cat for cat, _ in Counter(m.category for m in members).most_common(4)
    ]

    return CommunityOut(
        community_id=target_comm,
        member_ids=member_ids,
        members=[
            {
                "id": m.id,
                "name": m.name,
                "type": m.type,
                "category": m.category,
            }
            for m in members
        ],
        top_categories=top_cats,
    )
