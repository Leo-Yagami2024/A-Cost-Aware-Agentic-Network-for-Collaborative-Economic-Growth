from fastapi.testclient import TestClient
from app.main import app

client = TestClient(app)


def _login(email: str):
    res = client.post("/auth/login", json={"email": email, "password": "demo123"})
    assert res.status_code == 200
    token = res.json()["access_token"]
    return {"Authorization": f"Bearer {token}"}


def test_demo_accounts_and_dashboards():
    demos = client.get("/auth/demo-accounts")
    assert demos.status_code == 200
    assert len(demos.json()) == 8

    for email in [
        "bakery@guildforge.in",
        "photographer@guildforge.in",
        "influencer@guildforge.in",
        "supplier@guildforge.in",
    ]:
        headers = _login(email)
        me = client.get("/me", headers=headers)
        assert me.status_code == 200
        dash = client.get("/dashboard/me", headers=headers)
        assert dash.status_code == 200
        assert len(dash.json()["kpis"]) == 4
        assert len(dash.json()["recommendations"]) > 0


def test_new_store_journey_wizard_connect_approve_reach():
    headers = _login("newstore@guildforge.in")

    # Step 1: Complete onboarding wizard
    wiz = client.post(
        "/onboarding/wizard",
        headers=headers,
        json={
            "business_name": "Kothrud Artisan Bakes",
            "role": "business",
            "category": "bakery",
            "description": "Home-based bakery crafting custom celebration cakes and desserts in Kothrud.",
            "confirmed_attributes": ["custom cakes", "celebrations"],
            "interests": ["suppliers", "cross_promo", "influencers"],
            "max_spend_inr": 25000,
            "min_margin_pct": 15,
            "max_rounds": 3,
            "auto_approve_threshold_inr": 5000,
        },
    )
    assert wiz.status_code == 200
    assert wiz.json()["virtual_edges_created"] >= 4

    # Step 2: My Network has virtual dashed suggestions
    net1 = client.get("/network/me?depth=2", headers=headers)
    assert net1.status_code == 200
    initial_reach = net1.json()["stats"]["reach_score"]
    virtual_links = [l for l in net1.json()["links"] if l["is_virtual"]]
    assert len(virtual_links) >= 1

    # Step 3: Store Explorer & Connect to a supplier
    stores = client.get("/explorer/stores?entity_type=supplier", headers=headers)
    assert stores.status_code == 200
    assert len(stores.json()) >= 1
    supplier_id = stores.json()[0]["entity_id"]

    neg = client.post(
        "/negotiations",
        headers=headers,
        json={
            "partner_id": supplier_id,
            "item_or_service": "All-Purpose Flour Bulk",
            "goal": "supply",
            "relation_type": "SUPPLIES",
            "quantity": 100,
            "use_mock": True,
        },
    )
    assert neg.status_code == 200
    neg_id = neg.json()["id"]

    # Step 4: Approve deal -> solid edge & Reach Score rises
    if neg.json()["state"] != "CONFIRMED":
        app_res = client.post(f"/negotiations/{neg_id}/approve", headers=headers)
        assert app_res.status_code == 200

    net2 = client.get("/network/me?depth=2", headers=headers)
    assert net2.status_code == 200
    confirmed_links = [l for l in net2.json()["links"] if not l["is_virtual"]]
    assert len(confirmed_links) >= 1
    assert net2.json()["stats"]["reach_score"] >= initial_reach


def test_marketing_and_demo_fast_forward():
    headers = _login("bakery@guildforge.in")
    camp = client.post(
        "/marketing/campaign",
        headers=headers,
        json={"goal": "cross-promo", "budget_inr": 8000, "use_mock": True},
    )
    assert camp.status_code == 200
    assert "instagram_caption" in camp.json()["campaign"]["platform_content"]

    ov = client.get("/marketing/overview", headers=headers)
    assert ov.status_code == 200
    assert len(ov.json()["campaigns"]) >= 1
    assert len(ov.json()["influencers"]) >= 1

    ff = client.post("/demo/fast-forward", headers=headers)
    assert ff.status_code == 200
