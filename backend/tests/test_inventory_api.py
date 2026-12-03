def test_asset_lifecycle(api, manager_headers):
    api.headers.update(manager_headers)
    categories = "/api/v1/categories"
    assets = "/api/v1/assets"

    category = api.post(categories, json={"name": "Laptops"})
    assert category.status_code == 201
    payload = {
        "asset_tag": "qa-001",
        "name": "QA laptop",
        "category_id": category.json()["id"],
    }
    created = api.post(assets, json=payload)
    assert created.status_code == 201
    asset_id = created.json()["id"]
    assert created.json()["asset_tag"] == "QA-001"
    assert api.post(assets, json=payload).status_code == 409

    matches = api.get(assets, params={"search": "qa-001"})
    assert matches.status_code == 200
    assert [asset["id"] for asset in matches.json()] == [asset_id]

    resource = f"{assets}/{asset_id}"
    updated = api.patch(resource, json={"location": "QA lab"})
    assert updated.status_code == 200
    assert updated.json()["location"] == "QA lab"
    assert api.delete(resource).status_code == 204
    assert api.get(resource).status_code == 404


def test_assignment_maintenance_and_reconciliation(api, db, account, manager_headers):
    from uuid import UUID

    from app.models.user import User

    profile, _ = account
    api.headers.update(manager_headers)
    category = api.post("/api/v1/categories", json={"name": "Network"}).json()
    for tag in ("sw-01", "sw-02"):
        created = api.post("/api/v1/assets", json={
            "asset_tag": tag, "name": "Switch", "category_id": category["id"], "location": "Lab",
        })
        assert created.status_code == 201
    asset = created.json()
    route = f"/api/v1/assets/{asset['id']}"

    assignment = {"assignee_id": profile["id"]}
    assert api.post(f"{route}/assignments", json=assignment).status_code == 201
    assert api.post(f"{route}/assignments", json=assignment).status_code == 409
    assert api.get("/api/v1/assignments/me").json()[0]["asset_id"] == asset["id"]
    assert api.delete(route).status_code == 409
    assert api.post(f"{route}/maintenance", json={"description": "Replace fan"}).status_code == 409
    assert api.post(f"{route}/return").json()["returned_at"] is not None

    assert api.post(f"{route}/maintenance", json={"description": "Replace fan"}).status_code == 201
    assert api.delete(route).status_code == 409
    assert api.post(f"{route}/maintenance/complete").json()["completed_at"] is not None
    assert api.get(route).json()["status"] == "available"

    scan = api.post("/api/v1/inventory/reconciliations", json={
        "location": "lab", "observed_tags": [" sw-01 ", "SW-01", "sw-99"],
    })
    assert scan.status_code == 201
    assert scan.json()["matched"] == ["SW-01"]
    assert scan.json()["missing"] == ["SW-02"]
    assert scan.json()["unexpected"] == ["SW-99"]

    audit = "/api/v1/audit-events"
    assert api.get(audit).status_code == 403
    db.get(User, UUID(profile["id"])).role = "admin"
    db.commit()
    events = api.get(audit, params={"resource_id": asset["id"]}).json()
    assert {event["action"] for event in events} == {
        "asset.created", "asset.assigned", "asset.returned", "maintenance.started", "maintenance.completed",
    }
