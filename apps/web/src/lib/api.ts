/**
 * Session and API client for the cabinet.
 *
 * The access token lives only in memory: page scripts can read it, so it is short-lived,
 * and a reload gets a fresh one from the HttpOnly refresh cookie (which scripts cannot read).
 */

export type Role = "client" | "lawyer" | "operator";

export interface Me {
  user_id: string;
  email: string;
  role: Role;
  organization_id: string | null;
}

export type ClientStage =
  | "accepted"
  | "verified"
  | "awaiting_your_approval"
  | "sent"
  | "debtor_replied";

export type CaseStatus =
  | "intake"
  | "qualifying"
  | "extracting"
  | "calculating"
  | "drafting"
  | "critiquing"
  | "awaiting_lawyer_signature"
  | "awaiting_client_approval"
  | "ready_to_send"
  | "sent"
  | "debtor_replied"
  | "escalated"
  | "closed";

export type DecisionAction =
  | "submit"
  | "advance"
  | "approve_lawyer_signature"
  | "approve_client"
  | "request_revision"
  | "escalate"
  | "send"
  | "record_reply"
  | "close";

export interface CaseSummary {
  id: string;
  status: CaseStatus;
  client_stage: ClientStage;
  debtor_name: string | null;
  debtor_bin: string | null;
  contract_number: string | null;
  created_at: string;
  updated_at: string;
  needs_attention: boolean;
}

export interface ActionOption {
  action: DecisionAction;
  to_status: CaseStatus;
  comment_required: boolean;
}

export interface DecisionEntry {
  id: string;
  actor_id: string;
  actor_role: "client" | "lawyer" | "operator" | "system";
  action: DecisionAction;
  from_status: CaseStatus;
  to_status: CaseStatus;
  comment: string | null;
  decided_at: string;
}

interface ExtractedValue<T> {
  value: T | null;
}

export interface CaseCardView {
  id: string;
  status: CaseStatus;
  parties: {
    creditor: { name: ExtractedValue<string>; bin: ExtractedValue<string> };
    debtor: { name: ExtractedValue<string>; bin: ExtractedValue<string> };
  };
  contract: {
    number: ExtractedValue<string>;
    contract_date: ExtractedValue<string>;
  };
  calculation: {
    principal_kzt: { value: string; formula: string } | null;
    penalty_kzt: { value: string; formula: string } | null;
    state_duty_kzt: { value: string; formula: string } | null;
    limitation_remaining_days: { value: number; formula: string } | null;
  };
  decision_history: DecisionEntry[];
}

export interface CaseDetail {
  summary: CaseSummary;
  case: CaseCardView;
  available_actions: ActionOption[];
  document_available: boolean;
  review_fields: string[];
}

export interface NotificationItem {
  id: string;
  case_id: string;
  kind: string;
  created_at: string;
  read: boolean;
}

export interface NewCaseInput {
  debtor_name: string;
  debtor_bin?: string;
  contract_number?: string;
  contract_date?: string;
}

export class ApiError extends Error {
  constructor(
    readonly status: number,
    readonly detail: string | null,
    readonly retryAfterSeconds: number | null = null,
  ) {
    super(`API ${status}`);
  }
}

function baseUrl(): string {
  return (process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000").replace(/\/$/, "");
}

let accessToken: string | null = null;
let refreshing: Promise<boolean> | null = null;

export function hasAccessToken(): boolean {
  return accessToken !== null;
}

async function readDetail(res: Response): Promise<string | null> {
  try {
    const data = (await res.json()) as { detail?: unknown };
    return typeof data.detail === "string" ? data.detail : null;
  } catch {
    return null;
  }
}

async function fail(res: Response): Promise<never> {
  const retry = Number(res.headers.get("Retry-After"));
  throw new ApiError(res.status, await readDetail(res), Number.isFinite(retry) && retry > 0 ? retry : null);
}

async function storeToken(res: Response): Promise<void> {
  const data = (await res.json()) as { access_token: string };
  accessToken = data.access_token;
}

export async function login(email: string, password: string): Promise<void> {
  const res = await fetch(`${baseUrl()}/api/v1/auth/login`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    credentials: "include",
    body: JSON.stringify({ email, password }),
  });
  if (!res.ok) return fail(res);
  await storeToken(res);
}

/** One refresh at a time: the server rotates the cookie, so two parallel refreshes would race. */
export function refreshSession(): Promise<boolean> {
  if (refreshing) return refreshing;
  refreshing = (async () => {
    try {
      const res = await fetch(`${baseUrl()}/api/v1/auth/refresh`, {
        method: "POST",
        credentials: "include",
      });
      if (!res.ok) {
        accessToken = null;
        return false;
      }
      await storeToken(res);
      return true;
    } catch {
      return false;
    } finally {
      refreshing = null;
    }
  })();
  return refreshing;
}

export async function logout(): Promise<void> {
  try {
    await fetch(`${baseUrl()}/api/v1/auth/logout`, { method: "POST", credentials: "include" });
  } finally {
    accessToken = null;
  }
}

async function authed(path: string, init: RequestInit = {}): Promise<Response> {
  const send = () =>
    fetch(`${baseUrl()}${path}`, {
      ...init,
      credentials: "include",
      headers: {
        ...(init.headers as Record<string, string> | undefined),
        ...(accessToken ? { Authorization: `Bearer ${accessToken}` } : {}),
      },
    });
  let res = await send();
  if (res.status === 401 && (await refreshSession())) res = await send();
  return res;
}

async function json<T>(path: string, init?: RequestInit): Promise<T> {
  const res = await authed(path, init);
  if (!res.ok) return fail(res);
  return (await res.json()) as T;
}

const JSON_HEADERS = { "Content-Type": "application/json" };

/** Fired when notifications may have changed, so the unread badge in the nav can refresh. */
export const NOTIFICATIONS_CHANGED = "lfai:notifications-changed";

function notifyChanged(): void {
  window.dispatchEvent(new Event(NOTIFICATIONS_CHANGED));
}

export const api = {
  me: () => json<Me>("/api/v1/auth/me"),
  listCases: (attention: boolean) =>
    json<CaseSummary[]>(`/api/v1/cases?attention=${attention ? "true" : "false"}`),
  getCase: (id: string) => json<CaseDetail>(`/api/v1/cases/${id}`),
  createCase: (input: NewCaseInput) =>
    json<CaseSummary>("/api/v1/cases", {
      method: "POST",
      headers: JSON_HEADERS,
      body: JSON.stringify(input),
    }),
  transition: (id: string, action: DecisionAction, toStatus: CaseStatus, comment: string | null) =>
    json<CaseDetail>(`/api/v1/cases/${id}/transitions`, {
      method: "POST",
      headers: JSON_HEADERS,
      body: JSON.stringify({ action, to_status: toStatus, comment }),
    }),
  notifications: (unreadOnly = false) =>
    json<NotificationItem[]>(`/api/v1/notifications${unreadOnly ? "?unread=true" : ""}`),
  markRead: async (id: string): Promise<void> => {
    const res = await authed(`/api/v1/notifications/${id}/read`, { method: "POST" });
    if (!res.ok) return fail(res);
    notifyChanged();
  },
  /** The document needs the bearer header, so it is fetched and shown from a blob URL. */
  documentBlobUrl: async (id: string): Promise<string> => {
    const res = await authed(`/api/v1/cases/${id}/document`);
    if (!res.ok) return fail(res);
    return URL.createObjectURL(await res.blob());
  },
};
