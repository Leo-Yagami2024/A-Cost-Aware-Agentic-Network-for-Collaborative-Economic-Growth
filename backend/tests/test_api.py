from fastapi.testclient import TestClient
from app.main import app

client = TestClient(app)


def test_health():
    res = client.get("/health")
    assert res.status_code == 200
    assert res.json()["status"] == "ok"


def test_graph_and_matches():
    res = client.get("/graph")
    assert res.status_code == 200
    data = res.json()
    assert len(data["nodes"]) >= 47
    assert len(data["edges"]) >= 47

    matches = client.get("/matches/1?limit=5")
    assert matches.status_code == 200
    assert len(matches.json()) == 5

    comm = client.get("/communities/1")
    assert comm.status_code == 200
    assert len(comm.json()["member_ids"]) >= 1


def test_onboard_business_cold_start():
    res = client.post(
        "/businesses",
        json={
            "name": "Test Artisan Bakery",
            "type": "business",
            "category": "bakery",
            "description": "Home-based bakery specializing in custom celebration cakes and festive desserts.",
            "use_mock": True,
        },
    )
    assert res.status_code == 200
    body = res.json()
    assert body["virtual_edges_created"] == 4
    assert len(body["matches"]) > 0
    assert len(body["profile"]["confirmed_products"]) > 0
    assert len(body["profile"]["inferred_products"]) > 0


def test_negotiation_and_constraint_violation():
    ok = client.post(
        "/agents/negotiate",
        json={
            "initiator_id": 1,
            "partner_id": 6,
            "item_or_service": "Custom Celebration Cakes",
            "quantity": 40,
            "max_spend_inr": 25000,
            "min_margin_pct": 15,
            "max_delivery_days": 3,
            "use_mock": True,
        },
    )
    assert ok.status_code == 200
    assert ok.json()["status"] == "agreed"
    assert ok.json()["constraint_violations"] == 0


def test_procurement_and_demand_event():
    pool = client.post("/agents/procure", json={"item_name": "All-Purpose Flour"})
    assert pool.status_code == 200
    assert pool.json()["discount_pct"] > 0
    assert pool.json()["estimated_savings"] > 0

    ev = client.post(
        "/events/demand",
        json={
            "entity_id": 1,
            "item_name": "All-Purpose Flour",
            "demand_delta": 65.0,
            "description": "Festival cake surge",
            "use_mock": True,
        },
    )
    assert ev.status_code == 200
    body = ev.json()
    assert body["shortage_detected"] is True
    assert len(body["ranked_suppliers"]) >= 3
    assert body["gemini_invoked"] is True


def test_campaign_cost_and_benchmark():
    camp = client.post(
        "/campaigns",
        json={
            "entity_ids": [1, 6, 37],
            "goal": "Weekend bakery & cafe reel collab",
            "budget_inr": 10000,
            "use_mock": True,
        },
    )
    assert camp.status_code == 200
    assert len(camp.json()["participants"]) == 3

    bench = client.post("/benchmark", json={"business_id": 1, "k": 5, "use_mock": True})
    assert bench.status_code == 200
    b = bench.json()
    assert b["baseline"]["total_tokens"] > b["guildforge"]["total_tokens"]
    assert b["token_savings_pct"] > 0

    cost = client.get("/metrics/cost")
    assert cost.status_code == 200
    assert cost.json()["total_calls"] >= 1
