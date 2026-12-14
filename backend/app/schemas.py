from datetime import datetime
from typing import Literal
from pydantic import BaseModel, Field

WorkflowState = Literal["draft", "submitted", "approved", "fulfilled", "rejected"]

ALLOWED_TRANSITIONS: dict[str, set[str]] = {
    "draft": {"submitted", "rejected"},
    "submitted": {"approved", "rejected", "draft"},
    "approved": {"fulfilled", "rejected"},
    "fulfilled": set(),
    "rejected": {"draft"},
}


class InventoryItemCreate(BaseModel):
    sku: str = Field(min_length=1, max_length=64)
    name: str = Field(min_length=1, max_length=120)
    category: str = Field(default="general", min_length=1, max_length=64)
    quantity_on_hand: int = Field(default=0, ge=0)
    reorder_threshold: int = Field(default=5, ge=0)
    restock_quantity: int = Field(default=10, gt=0)


class InventoryItemUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=120)
    category: str | None = Field(default=None, min_length=1, max_length=64)
    reorder_threshold: int | None = Field(default=None, ge=0)
    restock_quantity: int | None = Field(default=None, gt=0)


class WorkflowTransitionRequest(BaseModel):
    to_state: WorkflowState
    note: str | None = Field(default=None, max_length=255)


class WorkflowEventRead(BaseModel):
    id: int
    item_id: int
    from_state: str | None
    to_state: str
    quantity_delta: int
    note: str | None
    created_at: datetime

    model_config = {"from_attributes": True}


class InventoryItemRead(BaseModel):
    id: int
    sku: str
    name: str
    category: str
    quantity_on_hand: int
    reorder_threshold: int
    restock_quantity: int
    state: WorkflowState
    updated_at: datetime

    model_config = {"from_attributes": True}


class InventorySummaryRead(BaseModel):
    total_items: int
    low_stock_items: int
    by_state: dict[str, int]