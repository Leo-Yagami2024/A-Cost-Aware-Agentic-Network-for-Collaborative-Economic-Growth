import networkx as nx
from sqlalchemy.orm import Session

from app.models.entities import Edge, Entity


def build_nx_graph(db: Session) -> nx.Graph:
    """Build an undirected NetworkX graph from DB entities and edges for traversal/community detection."""
    g = nx.Graph()
    entities = db.query(Entity).all()
    for ent in entities:
        g.add_node(
            ent.id,
            name=ent.name,
            type=ent.type,
            category=ent.category,
            price_tier=ent.price_tier,
            rating=ent.rating,
            lat=ent.lat,
            lng=ent.lng,
            description=ent.description,
        )

    edges = db.query(Edge).all()
    for edge in edges:
        if g.has_node(edge.source_id) and g.has_node(edge.target_id):
            g.add_edge(
                edge.source_id,
                edge.target_id,
                id=edge.id,
                relation_type=edge.relation_type,
                weight=edge.weight,
                is_virtual=edge.is_virtual,
            )
    return g


def detect_communities(db: Session) -> dict[int, int]:
    """Deterministically assign each node to a community ID using greedy modularity."""
    g = build_nx_graph(db)
    if g.number_of_nodes() == 0:
        return {}
    if g.number_of_edges() == 0:
        return {node: idx for idx, node in enumerate(sorted(g.nodes()))}

    communities = list(nx.algorithms.community.greedy_modularity_communities(g))
    node_to_comm: dict[int, int] = {}
    for comm_idx, comm in enumerate(communities):
        for node_id in comm:
            node_to_comm[int(node_id)] = comm_idx

    # Any isolated nodes not assigned
    next_idx = len(communities)
    for node_id in sorted(g.nodes()):
        if int(node_id) not in node_to_comm:
            node_to_comm[int(node_id)] = next_idx
            next_idx += 1
    return node_to_comm
