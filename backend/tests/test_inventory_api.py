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
