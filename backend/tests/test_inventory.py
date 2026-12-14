import os
import tempfile
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from app.db import Base, get_db
from app.main import app


def make_client():
    fd, path = tempfile.mkstemp(suffix=".db")
    os.close(fd)
    url = f"sqlite:///{path}"
    engine = create_engine(url, connect_args={"check_same_thread": False})
    TestingSessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False)
    Base.metadata.create_all(bind=engine)

    def override_get_db():
        db = TestingSessionLocal()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = override_get_db
    return TestClient(app), path


def test_workflow_lifecycle_and_stock_update():
    client, db_path = make_client()
    try:
        created = client.post(
            "/items",
            json={
                "sku": "SEN-100",
                "name": "Pressure Sensor",
                "category": "sensors",
                "quantity_on_hand": 2,
                "reorder_threshold": 5,
                "restock_quantity": 15,
            },
        )
        assert created.status_code == 201
        item = created.json()
        assert item["state"] == "draft"
        item_id = item["id"]

        assert (
            client.post(f"/items/{item_id}/transition", json={"to_state": "submitted"}).status_code
            == 200
        )
        assert (
            client.post(f"/items/{item_id}/transition", json={"to_state": "approved"}).status_code
            == 200
        )

        fulfilled = client.post(
            f"/items/{item_id}/transition",
            json={"to_state": "fulfilled", "note": "Received warehouse shipment"},
        )
        assert fulfilled.status_code == 200
        assert fulfilled.json()["state"] == "fulfilled"
        assert fulfilled.json()["quantity_on_hand"] == 17

        invalid = client.post(f"/items/{item_id}/transition", json={"to_state": "draft"})
        assert invalid.status_code == 409

        events = client.get(f"/items/{item_id}/events")
        assert events.status_code == 200
        assert len(events.json()) == 4
    finally:
        app.dependency_overrides.clear()
        if os.path.exists(db_path):
            os.remove(db_path)


def test_duplicate_sku_and_not_found():
    client, db_path = make_client()
    try:
        payload = {
            "sku": "vga-01",
            "name": "HDMI Cable",
            "category": "cables",
            "quantity_on_hand": 10,
            "reorder_threshold": 3,
            "restock_quantity": 10,
        }
        first = client.post("/items", json=payload)
        assert first.status_code == 201
        assert first.json()["sku"] == "VGA-01"

        dup = client.post("/items", json=payload)
        assert dup.status_code == 409

        assert client.get("/items/9999").status_code == 404
        assert client.get("/items/9999/events").status_code == 404
    finally:
        app.dependency_overrides.clear()
        if os.path.exists(db_path):
            os.remove(db_path)


def test_patch_and_summary_counts():
    client, db_path = make_client()
    try:
        low_item = client.post(
            "/items",
            json={
                "sku": "LOW-1",
                "name": "Limit Switch",
                "category": "switches",
                "quantity_on_hand": 2,
                "reorder_threshold": 5,
                "restock_quantity": 8,
            },
        ).json()

        ok_item = client.post(
            "/items",
            json={
                "sku": "OK-1",
                "name": "Power Supply",
                "category": "power",
                "quantity_on_hand": 20,
                "reorder_threshold": 5,
                "restock_quantity": 5,
            },
        ).json()

        before_summary = client.get("/summary").json()
        assert before_summary["total_items"] == 2
        assert before_summary["low_stock_items"] == 1
        assert before_summary["by_state"]["draft"] == 2

        patched = client.patch(
            f"/items/{low_item['id']}",
            json={"reorder_threshold": 1, "restock_quantity": 12},
        )
        assert patched.status_code == 200
        assert patched.json()["reorder_threshold"] == 1
        assert patched.json()["restock_quantity"] == 12

        after_summary = client.get("/summary").json()
        assert after_summary["low_stock_items"] == 0

        client.post(f"/items/{ok_item['id']}/transition", json={"to_state": "submitted"})
        client.post(f"/items/{ok_item['id']}/transition", json={"to_state": "approved"})
        client.post(f"/items/{ok_item['id']}/transition", json={"to_state": "fulfilled"})

        blocked = client.patch(f"/items/{ok_item['id']}", json={"name": "Updated Name"})
        assert blocked.status_code == 409
    finally:
        app.dependency_overrides.clear()
        if os.path.exists(db_path):
            os.remove(db_path)