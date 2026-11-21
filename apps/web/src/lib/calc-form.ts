/**
 * Pure form logic for the public calculator: parsing, validation, request building.
 *
 * Amounts stay strings end to end. The API takes decimals as strings and the server does all
 * arithmetic; the browser never computes money.
 */

export interface CalcFormValues {
  debtAmount: string;
  dueDate: string;
  penaltyRate: string;
  penaltyCap: string;
  paidAmount: string;
  paidDate: string;
}

export const EMPTY_FORM: CalcFormValues = {
  debtAmount: "",
  dueDate: "",
  penaltyRate: "",
  penaltyCap: "",
  paidAmount: "",
  paidDate: "",
};

export type FieldName = keyof CalcFormValues;

export type ErrorCode =
  | "required"
  | "amountInvalid"
  | "amountPositive"
  | "amountTooLarge"
  | "dateInvalid"
  | "dateOutOfRange"
  | "rateInvalid"
  | "rateRange"
  | "capInvalid"
  | "capRange"
  | "capNeedsRate"
  | "paidDateRequired";

export type FormErrors = Partial<Record<FieldName, ErrorCode>>;

/** Request body of POST /api/v1/public/calculate. Optional keys are omitted, not null. */
export interface CalcRequest {
  debt_amount: string;
  due_date: string;
  penalty_rate_percent_per_day?: string;
  penalty_cap_percent?: string;
  paid_amount?: string;
  paid_date?: string;
  plaintiff: "legal_entity";
}

/** Limits mirror apps/api/src/lfai_api/public.py. The server stays the authority. */
const MIN_DATE = "2000-01-01";
const MAX_AMOUNT = 1_000_000_000_000;
const MAX_FUTURE_DAYS = 3650;

/** Order in which fields appear on screen, used to focus the first invalid one. */
export const FIELD_ORDER: readonly FieldName[] = [
  "debtAmount",
  "dueDate",
  "penaltyRate",
  "penaltyCap",
  "paidAmount",
  "paidDate",
];

/** Accepts "1 500 000,50", "1500000.5" and non-breaking spaces; returns "1500000.5" or null. */
export function normalizeDecimal(raw: string): string | null {
  const cleaned = raw.replace(/[\s  ]/g, "").replace(",", ".");
  if (cleaned === "") return "";
  return /^\d+(\.\d+)?$/.test(cleaned) ? cleaned : null;
}

function decimalPlaces(value: string): number {
  const dot = value.indexOf(".");
  return dot === -1 ? 0 : value.length - dot - 1;
}

/** Current calendar date in Kazakhstan (UTC+5), as YYYY-MM-DD. */
export function todayInKazakhstan(now: Date = new Date()): string {
  const parts = new Intl.DateTimeFormat("en-CA", {
    timeZone: "Asia/Almaty",
    year: "numeric",
    month: "2-digit",
    day: "2-digit",
  }).formatToParts(now);
  const get = (type: string) => parts.find((p) => p.type === type)?.value ?? "";
  return `${get("year")}-${get("month")}-${get("day")}`;
}

function addDays(isoDate: string, days: number): string {
  const [y, m, d] = isoDate.split("-").map(Number);
  const date = new Date(Date.UTC(y, m - 1, d + days));
  return date.toISOString().slice(0, 10);
}

function isRealDate(value: string): boolean {
  const match = /^(\d{4})-(\d{2})-(\d{2})$/.exec(value);
  if (!match) return false;
  const [, y, m, d] = match.map(Number);
  const date = new Date(Date.UTC(y, m - 1, d));
  return date.getUTCFullYear() === y && date.getUTCMonth() === m - 1 && date.getUTCDate() === d;
}

function checkDate(value: string, today: string, required: boolean): ErrorCode | null {
  if (value === "") return required ? "required" : null;
  if (!isRealDate(value)) return "dateInvalid";
  if (value < MIN_DATE || value > addDays(today, MAX_FUTURE_DAYS)) return "dateOutOfRange";
  return null;
}

export function validate(values: CalcFormValues, today: string = todayInKazakhstan()): FormErrors {
  const errors: FormErrors = {};

  const debt = normalizeDecimal(values.debtAmount);
  if (values.debtAmount.trim() === "") {
    errors.debtAmount = "required";
  } else if (debt === null || decimalPlaces(debt) > 2) {
    errors.debtAmount = "amountInvalid";
  } else if (Number(debt) <= 0) {
    errors.debtAmount = "amountPositive";
  } else if (Number(debt) > MAX_AMOUNT) {
    errors.debtAmount = "amountTooLarge";
  }

  const dueError = checkDate(values.dueDate, today, true);
  if (dueError) errors.dueDate = dueError;

  const rate = normalizeDecimal(values.penaltyRate);
  if (rate === null) {
    errors.penaltyRate = "rateInvalid";
  } else if (rate !== "" && Number(rate) > 100) {
    errors.penaltyRate = "rateRange";
  }

  const cap = normalizeDecimal(values.penaltyCap);
  if (cap === null) {
    errors.penaltyCap = "capInvalid";
  } else if (cap !== "" && (Number(cap) <= 0 || Number(cap) > 1000)) {
    errors.penaltyCap = "capRange";
  } else if (cap !== "" && (rate === "" || Number(rate) === 0)) {
    errors.penaltyCap = "capNeedsRate";
  }

  const paid = normalizeDecimal(values.paidAmount);
  if (paid === null || (paid !== "" && decimalPlaces(paid) > 2)) {
    errors.paidAmount = "amountInvalid";
  } else if (paid !== "" && Number(paid) > MAX_AMOUNT) {
    errors.paidAmount = "amountTooLarge";
  }

  const paidDateError = checkDate(values.paidDate, today, false);
  if (paidDateError) {
    errors.paidDate = paidDateError;
  } else if (paid && Number(paid) > 0 && values.paidDate === "") {
    errors.paidDate = "paidDateRequired";
  }

  return errors;
}

export function firstInvalidField(errors: FormErrors): FieldName | null {
  return FIELD_ORDER.find((name) => errors[name] !== undefined) ?? null;
}

/**
 * Build the API body from values that already passed validate().
 * The plaintiff is a legal entity: the service is for business-to-business claims.
 */
export function buildRequest(values: CalcFormValues): CalcRequest {
  const request: CalcRequest = {
    debt_amount: normalizeDecimal(values.debtAmount) ?? "",
    due_date: values.dueDate,
    plaintiff: "legal_entity",
  };

  const rate = normalizeDecimal(values.penaltyRate);
  if (rate && Number(rate) > 0) {
    request.penalty_rate_percent_per_day = rate;
    const cap = normalizeDecimal(values.penaltyCap);
    if (cap) request.penalty_cap_percent = cap;
  }

  const paid = normalizeDecimal(values.paidAmount);
  if (paid && Number(paid) > 0) {
    request.paid_amount = paid;
    request.paid_date = values.paidDate;
  }

  return request;
}
