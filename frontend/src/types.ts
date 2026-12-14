export type WorkflowState =
  | "draft"
  | "submitted"
  | "approved"
  | "fulfilled"
  | "rejected";

export interface InventoryItem {
  id: number;
  sku: string;
  name: string;
  category: string;
  quantity_on_hand: number;
  reorder_threshold: number;
  restock_quantity: number;
  state: WorkflowState;
  updated_at: string;
}

export interface WorkflowEvent {
  id: number;
  item_id: number;
  from_state: WorkflowState | null;
  to_state: WorkflowState;
  quantity_delta: number;
  note: string | null;
  created_at: string;
}

export const ALLOWED_TRANSITIONS: Record<WorkflowState, WorkflowState[]> = {
  draft: ["submitted", "rejected"],
  submitted: ["approved", "rejected", "draft"],
  approved: ["fulfilled", "rejected"],
  fulfilled: [],
  rejected: ["draft"],
};