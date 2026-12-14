# Inventory & Workflow Web Application



Full-stack inventory and restock workflow application built with FastAPI, SQLAlchemy 2.0, Pydantic v2, and SQLite on the backend, paired with a React + TypeScript (Vite) console on the frontend and pytest tests.



## Architecture & Workflow Rules



- Relational Model (backend/app/models.py): InventoryItem tracks SKU, name, category, quantity_on_hand, reorder_threshold, restock_quantity, and workflow state. WorkflowEvent records each state transition, quantity_delta, optional note, and timestamp.

- State Machine (backend/app/schemas.py, backend/app/repository.py):

  - draft -> submitted, rejected

  - submitted -> approved, rejected, draft

  - approved -> fulfilled, rejected

  - fulfilled -> terminal; increments quantity_on_hand by restock_quantity and blocks edits

  - rejected -> draft

- Frontend (frontend/src/App.tsx): Summary counters, SKU/name search and state filtering, item creation form, workflow action buttons, and per-item audit history.



## Run Locally



### Backend API & Tests

pip install -r backend/requirements.txt

(cd backend && python3 -m uvicorn app.main:app --reload --port 8000)

(cd backend && python3 -m pytest -v)



### Frontend Dev Server

(cd frontend && npm ci && npm run build)

(cd frontend && npm run dev -- --host 0.0.0.0 --port 5173)