import { type FormEvent, useEffect, useState } from "react";
import {
  ALLOWED_TRANSITIONS,
  type InventoryItem,
  type WorkflowEvent,
  type WorkflowState,
} from "./types";
import "./App.css";

interface Summary {
  total_items: number;
  low_stock_items: number;
  by_state: Record<string, number>;
}

export default function App() {
  const [items, setItems] = useState<InventoryItem[]>([]);
  const [summary, setSummary] = useState<Summary>({
    total_items: 0,
    low_stock_items: 0,
    by_state: {},
  });
  const [selectedItem, setSelectedItem] = useState<InventoryItem | null>(null);
  const [events, setEvents] = useState<WorkflowEvent[]>([]);
  const [stateFilter, setStateFilter] = useState<string>("");
  const [search, setSearch] = useState<string>("");
  const [error, setError] = useState<string | null>(null);

  const [sku, setSku] = useState("");
  const [name, setName] = useState("");
  const [category, setCategory] = useState("hardware");
  const [qty, setQty] = useState(0);
  const [threshold, setThreshold] = useState(5);
  const [restockQty, setRestockQty] = useState(10);

  async function loadDashboard(currentSelectedId?: number) {
    setError(null);
    const params = new URLSearchParams();
    if (stateFilter) params.set("state", stateFilter);
    if (search.trim()) params.set("search", search.trim());

    const [itemsRes, sumRes] = await Promise.all([
      fetch(`/api/items?${params.toString()}`),
      fetch("/api/summary"),
    ]);
    if (!itemsRes.ok || !sumRes.ok) {
      setError("Could not reach backend API. Make sure FastAPI is running on port 8000.");
      return;
    }
    const itemsData: InventoryItem[] = await itemsRes.json();
    const sumData: Summary = await sumRes.json();
    setItems(itemsData);
    setSummary(sumData);

    const targetId = currentSelectedId ?? selectedItem?.id;
    if (targetId) {
      const match = itemsData.find((i) => i.id === targetId) ?? null;
      setSelectedItem(match);
      if (match) {
        await loadEvents(match.id);
      } else {
        setEvents([]);
      }
    }
  }

  async function loadEvents(itemId: number) {
    const res = await fetch(`/api/items/${itemId}/events`);
    if (res.ok) {
      setEvents(await res.json());
    }
  }

  useEffect(() => {
    void loadDashboard();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [stateFilter, search]);

  async function handleCreate(e: FormEvent) {
    e.preventDefault();
    setError(null);
    const res = await fetch("/api/items", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        sku,
        name,
        category,
        quantity_on_hand: Number(qty),
        reorder_threshold: Number(threshold),
        restock_quantity: Number(restockQty),
      }),
    });
    const data = await res.json();
    if (!res.ok) {
      setError(data.detail ?? "Failed to create item");
      return;
    }
    setSku("");
    setName("");
    await loadDashboard(data.id);
  }

  async function handleTransition(itemId: number, toState: WorkflowState) {
    setError(null);
    const res = await fetch(`/api/items/${itemId}/transition`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        to_state: toState,
        note: `Moved to ${toState} via UI`,
      }),
    });
    const data = await res.json();
    if (!res.ok) {
      setError(data.detail ?? "Transition rejected");
      return;
    }
    await loadDashboard(itemId);
  }

  return (
    <div className="container">
      <header className="header">
        <div>
          <h1>Inventory & Workflow Console</h1>
          <p className="subtitle">
            Validated workflow states, stock adjustments, and immutable audit history
          </p>
        </div>
        <div className="stats">
          <div className="stat-card">
            <span className="stat-label">Total SKUs</span>
            <strong className="stat-value">{summary.total_items}</strong>
          </div>
          <div className="stat-card">
            <span className="stat-label">Low Stock</span>
            <strong className="stat-value">{summary.low_stock_items}</strong>
          </div>
          <div className="stat-card">
            <span className="stat-label">Fulfilled</span>
            <strong className="stat-value">{summary.by_state.fulfilled ?? 0}</strong>
          </div>
        </div>
      </header>

      {error && <div className="error-banner">{error}</div>}

      <section className="panel">
        <h2>New Inventory Item</h2>
        <form className="form-grid" onSubmit={handleCreate}>
          <input
            placeholder="SKU (e.g. PART-01)"
            value={sku}
            onChange={(e) => setSku(e.target.value)}
            required
          />
          <input
            placeholder="Item name"
            value={name}
            onChange={(e) => setName(e.target.value)}
            required
          />
          <input
            placeholder="Category"
            value={category}
            onChange={(e) => setCategory(e.target.value)}
            required
          />
          <label>
            On Hand
            <input
              type="number"
              min={0}
              value={qty}
              onChange={(e) => setQty(Number(e.target.value))}
            />
          </label>
          <label>
            Reorder At
            <input
              type="number"
              min={0}
              value={threshold}
              onChange={(e) => setThreshold(Number(e.target.value))}
            />
          </label>
          <label>
            Restock +
            <input
              type="number"
              min={1}
              value={restockQty}
              onChange={(e) => setRestockQty(Number(e.target.value))}
            />
          </label>
          <button type="submit" className="primary-btn">
            Create Draft
          </button>
        </form>
      </section>

      <section className="panel">
        <div className="toolbar">
          <input
            placeholder="Search SKU or name..."
            value={search}
            onChange={(e) => setSearch(e.target.value)}
          />
          <select value={stateFilter} onChange={(e) => setStateFilter(e.target.value)}>
            <option value="">All States</option>
            <option value="draft">draft</option>
            <option value="submitted">submitted</option>
            <option value="approved">approved</option>
            <option value="fulfilled">fulfilled</option>
            <option value="rejected">rejected</option>
          </select>
        </div>

        <table className="table">
          <thead>
            <tr>
              <th>SKU</th>
              <th>Name</th>
              <th>Category</th>
              <th>Stock</th>
              <th>Restock +</th>
              <th>State</th>
              <th>Actions</th>
            </tr>
          </thead>
          <tbody>
            {items.map((item) => {
              const nextStates = ALLOWED_TRANSITIONS[item.state] ?? [];
              const isLow = item.quantity_on_hand <= item.reorder_threshold;
              return (
                <tr
                  key={item.id}
                  className={selectedItem?.id === item.id ? "selected-row" : ""}
                  onClick={() => {
                    setSelectedItem(item);
                    void loadEvents(item.id);
                  }}
                >
                  <td><code>{item.sku}</code></td>
                  <td>{item.name}</td>
                  <td>{item.category}</td>
                  <td>
                    <span className={isLow ? "low-stock" : ""}>
                      {item.quantity_on_hand}
                    </span>{" "}
                    <small>(min {item.reorder_threshold})</small>
                  </td>
                  <td>+{item.restock_quantity}</td>
                  <td>
                    <span className={`badge state-${item.state}`}>{item.state}</span>
                  </td>
                  <td
                    className="actions-cell"
                    onClick={(e) => e.stopPropagation()}
                  >
                    {nextStates.length === 0 ? (
                      <span className="muted">Terminal</span>
                    ) : (
                      nextStates.map((next) => (
                        <button
                          key={next}
                          type="button"
                          className="action-btn"
                          onClick={() => void handleTransition(item.id, next)}
                        >
                          → {next}
                        </button>
                      ))
                    )}
                  </td>
                </tr>
              );
            })}
            {items.length === 0 && (
              <tr>
                <td colSpan={7} className="muted center">
                  No inventory items match the current filter.
                </td>
              </tr>
            )}
          </tbody>
        </table>
      </section>

      {selectedItem && (
        <section className="panel">
          <h2>Workflow Audit Trail — {selectedItem.sku} ({selectedItem.name})</h2>
          <ul className="event-list">
            {events.map((ev) => (
              <li key={ev.id} className="event-item">
                <div>
                  <strong>{ev.from_state ?? "new"}</strong> → <strong>{ev.to_state}</strong>
                  {ev.quantity_delta !== 0 && (
                    <span className="delta"> (stock {ev.quantity_delta > 0 ? `+${ev.quantity_delta}` : ev.quantity_delta})</span>
                  )}
                  {ev.note && <p className="note">{ev.note}</p>}
                </div>
                <span className="muted">{new Date(ev.created_at).toLocaleString()}</span>
              </li>
            ))}
          </ul>
        </section>
      )}
    </div>
  );
}