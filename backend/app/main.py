from contextlib import asynccontextmanager
from fastapi import Depends, FastAPI, HTTPException, Query, status
from sqlalchemy.orm import Session
from app import repository
from app.db import Base, engine, get_db
from app.schemas import (
    InventoryItemCreate,
    InventoryItemRead,
    InventoryItemUpdate,
    InventorySummaryRead,
    WorkflowEventRead,
    WorkflowTransitionRequest,
)


@asynccontextmanager
async def lifespan(_: FastAPI):
    Base.metadata.create_all(bind=engine)
    yield


app = FastAPI(title="Inventory & Workflow API", version="0.1.0", lifespan=lifespan)


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


@app.get("/summary", response_model=InventorySummaryRead)
def summary(db: Session = Depends(get_db)) -> InventorySummaryRead:
    return repository.get_summary(db)


@app.post("/items", response_model=InventoryItemRead, status_code=status.HTTP_201_CREATED)
def create_item(payload: InventoryItemCreate, db: Session = Depends(get_db)) -> InventoryItemRead:
    try:
        return repository.create_item(db, payload)
    except repository.ConflictError as exc:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(exc)) from exc


@app.get("/items", response_model=list[InventoryItemRead])
def list_items(
    state: str | None = Query(default=None),
    category: str | None = Query(default=None),
    search: str | None = Query(default=None),
    db: Session = Depends(get_db),
) -> list[InventoryItemRead]:
    return repository.list_items(db, state=state, category=category, search=search)


@app.get("/items/{item_id}", response_model=InventoryItemRead)
def get_item(item_id: int, db: Session = Depends(get_db)) -> InventoryItemRead:
    try:
        return repository.get_item(db, item_id)
    except repository.NotFoundError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc


@app.patch("/items/{item_id}", response_model=InventoryItemRead)
def update_item(
    item_id: int, payload: InventoryItemUpdate, db: Session = Depends(get_db)
) -> InventoryItemRead:
    try:
        return repository.update_item(db, item_id, payload)
    except repository.NotFoundError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc
    except repository.ConflictError as exc:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(exc)) from exc


@app.post("/items/{item_id}/transition", response_model=InventoryItemRead)
def transition_item(
    item_id: int, payload: WorkflowTransitionRequest, db: Session = Depends(get_db)
) -> InventoryItemRead:
    try:
        item, _ = repository.transition_item(db, item_id, payload)
        return item
    except repository.NotFoundError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc
    except repository.ConflictError as exc:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(exc)) from exc


@app.get("/items/{item_id}/events", response_model=list[WorkflowEventRead])
def list_events(item_id: int, db: Session = Depends(get_db)) -> list[WorkflowEventRead]:
    try:
        return repository.list_events(db, item_id)
    except repository.NotFoundError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc