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


def test_private_reconciliation_archive(api, manager_headers, monkeypatch):
    from urllib.parse import parse_qs, urlparse

    import boto3
    from botocore.config import Config
    from botocore.stub import ANY, Stubber

    from app.services import storage

    api.headers.update(manager_headers)
    result = api.post("/api/v1/inventory/reconciliations", json={
        "location": "Archive lab", "observed_tags": ["QA-001"],
    })
    assert result.status_code == 201
    record_id = result.json()["id"]
    archive = f"/api/v1/inventory/reconciliations/{record_id}/archive"
    monkeypatch.delenv("ITAM_ARCHIVE_BUCKET", raising=False)
    assert api.post(archive).status_code == 503

    monkeypatch.setenv("ITAM_ARCHIVE_BUCKET", "itam-test-archive")
    client = boto3.client(
        "s3", region_name="us-west-2", config=Config(signature_version="s3v4"),
        aws_access_key_id="test-only", aws_secret_access_key="test-only",
    )
    monkeypatch.setattr(storage, "s3_client", lambda: client)
    with Stubber(client) as stub:
        stub.add_response("put_object", {}, {
            "Bucket": "itam-test-archive", "Key": f"reconciliations/{record_id}.json",
            "Body": ANY, "ContentType": "application/json", "ServerSideEncryption": "AES256",
        })
        archived = api.post(archive)
        assert archived.status_code == 200
        stub.assert_no_pending_responses()

    assert archived.headers["cache-control"] == "no-store"
    url = urlparse(archived.json()["url"])
    assert url.scheme == "https"
    assert parse_qs(url.query)["X-Amz-Expires"] == ["300"]
