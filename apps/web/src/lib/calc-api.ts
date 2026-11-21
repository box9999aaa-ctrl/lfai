import type { CalcRequest } from "./calc-form";

/** Shape of the `result` object returned by POST /api/v1/public/calculate (Decimals are strings). */
export interface PenaltySegment {
  start: string;
  end: string;
  days: number;
  balance: string;
  amount: string;
  formula: string;
}

export interface ObligationPenalty {
  obligation_id: string;
  segments: PenaltySegment[];
  uncapped: string;
  cap_amount: string | null;
  amount: string;
  cap_applied: boolean;
}

export interface PenaltyResult {
  total: string;
  uncapped_total: string;
  cap_applied: boolean;
  by_obligation: ObligationPenalty[];
  formula: string;
}

export type LimitationStatus = "paid" | "expired" | "critical" | "ok";

export interface LimitationResult {
  obligation_id: string;
  status: LimitationStatus;
  start_trigger: string;
  deadline: string | null;
  remaining_days: number | null;
  interrupted_on: string[];
}

export interface CalcWarning {
  code: string;
  message: string;
}

export interface CalcResult {
  as_of: string;
  principal_total: string;
  paid_total: string;
  principal_outstanding: string;
  overpayment: string;
  penalty: PenaltyResult | null;
  claim_amount: string;
  duty: {
    amount: string;
    rate_percent: string;
    claim_amount: string;
    formula: string;
  };
  limitation: LimitationResult[];
  earliest_limitation: LimitationResult | null;
  warnings: CalcWarning[];
  formulas: Record<string, string>;
}

export interface CalcResponse {
  result: CalcResult;
  disclaimer: string;
}

export type CalcFailure =
  | { kind: "rate_limited"; retryAfterSeconds: number }
  | { kind: "network" }
  | { kind: "server" }
  | { kind: "rejected"; detail: string | null };

export class CalcApiError extends Error {
  readonly failure: CalcFailure;

  constructor(failure: CalcFailure) {
    super(failure.kind);
    this.failure = failure;
  }
}

/**
 * The browser talks to the API directly (CORS is configured on the API). A server-side proxy
 * would make every visitor share one IP, and the API rate-limits by IP.
 */
export function apiBaseUrl(): string {
  return (process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000").replace(/\/$/, "");
}

export async function requestCalculation(
  body: CalcRequest,
  signal?: AbortSignal,
): Promise<CalcResponse> {
  let response: Response;
  try {
    response = await fetch(`${apiBaseUrl()}/api/v1/public/calculate`, {
      method: "POST",
      headers: { "Content-Type": "application/json", Accept: "application/json" },
      body: JSON.stringify(body),
      cache: "no-store",
      signal,
    });
  } catch (error) {
    if (error instanceof DOMException && error.name === "AbortError") throw error;
    throw new CalcApiError({ kind: "network" });
  }

  if (response.ok) {
    return (await response.json()) as CalcResponse;
  }

  if (response.status === 429) {
    const retry = Number(response.headers.get("Retry-After"));
    throw new CalcApiError({
      kind: "rate_limited",
      retryAfterSeconds: Number.isFinite(retry) && retry > 0 ? retry : 60,
    });
  }

  if (response.status === 422 || response.status === 400) {
    let detail: string | null = null;
    try {
      const data = (await response.json()) as { detail?: unknown };
      // CalculationError arrives as a string; request validation errors as an array.
      if (typeof data.detail === "string") detail = data.detail;
    } catch {
      detail = null;
    }
    throw new CalcApiError({ kind: "rejected", detail });
  }

  throw new CalcApiError({ kind: "server" });
}
