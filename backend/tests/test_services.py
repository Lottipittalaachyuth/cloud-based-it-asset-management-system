from decimal import Decimal
from uuid import uuid4

import pytest
from sqlalchemy.orm import Session

from app.core.exceptions import ConflictError, NotFoundError
from app.db.session import engine
from app.services.asset import AssetService
from app.services.category import CategoryService


@pytest.fixture
def db():
    with engine.connect() as connection:
        transaction = connection.begin()

        session = Session(
            bind=connection,
            autoflush=False,
            expire_on_commit=False,
            join_transaction_mode="create_savepoint",
        )

        try:
            yield session
        finally:
            session.close()
            transaction.rollback()


@pytest.fixture
def category(db):
    return CategoryService(db).create(
        f"Test Category {uuid4().hex}"
    )


@pytest.fixture
def asset_data(category):
    return {
        "asset_tag": f"test-{uuid4().hex}",
        "name": "Test Laptop",
        "category_id": category.id,
        "manufacturer": "Dell",
        "purchase_cost": Decimal("1200.00"),
    }


def test_create_category(db):
    service = CategoryService(db)
    name = f"Category {uuid4().hex}"

    category = service.create(f"  {name}  ")

    assert category.id is not None
    assert category.name == name
    assert any(
        item.id == category.id
        for item in service.list_all()
    )


def test_duplicate_category(db, category):
    service = CategoryService(db)

    with pytest.raises(ConflictError):
        service.create(category.name)

    assert any(
        item.id == category.id
        for item in service.list_all()
    )


def test_create_asset(db, asset_data):
    service = AssetService(db)
    asset = service.create(asset_data)

    assert asset.id is not None
    assert asset.asset_tag == asset_data["asset_tag"].upper()
    assert asset.status == "available"
    assert asset.purchase_cost == Decimal("1200.00")


def test_get_asset(db, asset_data):
    service = AssetService(db)
    asset = service.create(asset_data)

    result = service.get(asset.id)

    assert result.id == asset.id
    assert result.name == "Test Laptop"


def test_duplicate_asset(db, asset_data):
    service = AssetService(db)
    service.create(asset_data)

    with pytest.raises(ConflictError):
        service.create(asset_data)


def test_update_asset(db, asset_data):
    service = AssetService(db)
    asset = service.create(asset_data)

    updated = service.update(
        asset.id,
        {
            "name": "Updated Laptop",
            "location": "Phoenix Office",
        },
    )

    assert updated.name == "Updated Laptop"
    assert updated.location == "Phoenix Office"
    assert service.get(asset.id).name == "Updated Laptop"


def test_search_assets(db, asset_data):
    service = AssetService(db)
    asset = service.create(asset_data)

    results = service.list_all(
        search=asset.asset_tag.lower()
    )

    assert len(results) == 1
    assert results[0].id == asset.id


def test_pagination(db, asset_data):
    service = AssetService(db)
    token = uuid4().hex

    for number in range(3):
        service.create({
            **asset_data,
            "asset_tag": f"TEST-{token}-{number}",
        })

    first_page = service.list_all(
        offset=0, limit=2, search=token
    )

    second_page = service.list_all(
        offset=2, limit=2, search=token
    )

    assert len(first_page) == 2
    assert len(second_page) == 1

    first_ids = {item.id for item in first_page}
    second_ids = {item.id for item in second_page}

    assert first_ids.isdisjoint(second_ids)


def test_archive_asset(db, asset_data):
    service = AssetService(db)
    asset = service.create(asset_data)

    archived = service.archive(asset.id)

    assert archived.archived_at is not None
    assert archived.status == "retired"

    with pytest.raises(NotFoundError):
        service.get(asset.id)

    assert not service.list_all(
        search=asset.asset_tag
    )

    stored = service.repository.get_by_tag(
        asset.asset_tag
    )

    assert stored is not None
    assert stored.archived_at is not None


def test_archived_tag_cannot_be_reused(db, asset_data):
    service = AssetService(db)
    asset = service.create(asset_data)
    service.archive(asset.id)

    with pytest.raises(ConflictError):
        service.create(asset_data)


def test_database_constraint_rollback(db, asset_data):
    service = AssetService(db)

    invalid_data = {
        **asset_data,
        "purchase_cost": Decimal("-100.00"),
    }

    with pytest.raises(ConflictError):
        service.create(invalid_data)

    assert service.repository.get_by_tag(
        asset_data["asset_tag"].upper()
    ) is None

    valid_asset = service.create(asset_data)

    assert valid_asset.id is not None
    assert valid_asset.purchase_cost == Decimal("1200.00")


def test_assigned_asset_archive_rejection(db, asset_data):
    service = AssetService(db)
    asset = service.create(asset_data)

    asset.status = "assigned"
    db.commit()

    with pytest.raises(ConflictError):
        service.archive(asset.id)

    assert service.get(asset.id).status == "assigned"
    assert service.get(asset.id).archived_at is None
