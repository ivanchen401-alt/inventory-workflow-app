from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session
from app.models import InventoryItem, WorkflowEvent
from app.schemas import (
    ALLOWED_TRANSITIONS,
    InventoryItemCreate,
    InventoryItemUpdate,
    InventorySummaryRead,
    WorkflowTransitionRequest,
)


class ConflictError(Exception):
    pass


class NotFoundError(Exception):
    pass


def create_item(db: Session, payload: InventoryItemCreate) -> InventoryItem:
    item = InventoryItem(
        sku=payload.sku.strip().upper(),
        name=payload.name.strip(),
        category=payload.category.strip(),
        quantity_on_hand=payload.quantity_on_hand,
        reorder_threshold=payload.reorder_threshold,
        restock_quantity=payload.restock_quantity,
        state="draft",
    )
    db.add(item)
    try:
        db.flush()
        db.add(
            WorkflowEvent(
                item_id=item.id,
                from_state=None,
                to_state="draft",
                quantity_delta=0,
                note="Item created in draft state",
            )
        )
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise ConflictError(f"SKU '{item.sku}' already exists") from exc
    db.refresh(item)
    return item


def list_items(
    db: Session, state: str | None = None, category: str | None = None, search: str | None = None
) -> list[InventoryItem]:
    stmt = select(InventoryItem).order_by(InventoryItem.id.asc())
    if state:
        stmt = stmt.where(InventoryItem.state == state)
    if category:
        stmt = stmt.where(InventoryItem.category == category)
    if search:
        pattern = f"%{search.strip()}%"
        stmt = stmt.where(
            (InventoryItem.sku.ilike(pattern)) | (InventoryItem.name.ilike(pattern))
        )
    return list(db.scalars(stmt).all())


def get_item(db: Session, item_id: int) -> InventoryItem:
    item = db.get(InventoryItem, item_id)
    if not item:
        raise NotFoundError(f"Inventory item {item_id} not found")
    return item


def update_item(db: Session, item_id: int, payload: InventoryItemUpdate) -> InventoryItem:
    item = get_item(db, item_id)
    if item.state == "fulfilled":
        raise ConflictError("Cannot edit a fulfilled item")
    if payload.name is not None:
        item.name = payload.name.strip()
    if payload.category is not None:
        item.category = payload.category.strip()
    if payload.reorder_threshold is not None:
        item.reorder_threshold = payload.reorder_threshold
    if payload.restock_quantity is not None:
        item.restock_quantity = payload.restock_quantity
    db.commit()
    db.refresh(item)
    return item


def transition_item(
    db: Session, item_id: int, payload: WorkflowTransitionRequest
) -> tuple[InventoryItem, WorkflowEvent]:
    item = get_item(db, item_id)
    allowed = ALLOWED_TRANSITIONS.get(item.state, set())
    if payload.to_state not in allowed:
        raise ConflictError(
            f"Invalid transition from '{item.state}' to '{payload.to_state}'"
        )

    previous_state = item.state
    quantity_delta = 0
    if payload.to_state == "fulfilled":
        quantity_delta = item.restock_quantity
        item.quantity_on_hand += quantity_delta

    item.state = payload.to_state
    event = WorkflowEvent(
        item_id=item.id,
        from_state=previous_state,
        to_state=payload.to_state,
        quantity_delta=quantity_delta,
        note=payload.note.strip() if payload.note else None,
    )
    db.add(event)
    db.commit()
    db.refresh(item)
    db.refresh(event)
    return item, event


def list_events(db: Session, item_id: int) -> list[WorkflowEvent]:
    get_item(db, item_id)
    stmt = (
        select(WorkflowEvent)
        .where(WorkflowEvent.item_id == item_id)
        .order_by(WorkflowEvent.id.desc())
    )
    return list(db.scalars(stmt).all())


def get_summary(db: Session) -> InventorySummaryRead:
    items = list(db.scalars(select(InventoryItem)).all())
    by_state = {
        "draft": 0,
        "submitted": 0,
        "approved": 0,
        "fulfilled": 0,
        "rejected": 0,
    }
    low_stock = 0
    for item in items:
        by_state[item.state] = by_state.get(item.state, 0) + 1
        if item.quantity_on_hand <= item.reorder_threshold:
            low_stock += 1

    return InventorySummaryRead(
        total_items=len(items),
        low_stock_items=low_stock,
        by_state=by_state,
    )