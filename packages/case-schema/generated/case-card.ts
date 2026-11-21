/* eslint-disable */
// AUTO-GENERATED from packages/case-schema/src/lfai_schema/case_card.py.
// Do not edit manually; run `make schema-sync` after schema changes.

export const CASE_SCHEMA_VERSION = "0.1.0" as const;
export const DEFAULT_CONFIDENCE_THRESHOLD = 0.85 as const;

export interface ExtractedField<T> {
  value?: T | null;
  source?: FieldSource | null;
  confidence?: number;
}

export interface CalculatedValue<T> {
  value: T;
  formula: string;
  source_refs?: Array<FieldSource>;
}

export type ActorRole = "client" | "lawyer" | "operator" | "system";

export interface CalculationBlock {
  principal_kzt?: CalculatedValue<number | string> | null;
  penalty_kzt?: CalculatedValue<number | string> | null;
  state_duty_kzt?: CalculatedValue<number | string> | null;
  limitation_remaining_days?: CalculatedValue<number> | null;
  calculated_at?: string | null;
}

export type CaseStatus = "intake" | "qualifying" | "extracting" | "calculating" | "drafting" | "critiquing" | "awaiting_lawyer_signature" | "awaiting_client_approval" | "ready_to_send" | "sent" | "debtor_replied" | "escalated" | "closed";

export interface ContractBlock {
  number?: ExtractedField<string>;
  contract_date?: ExtractedField<string>;
  subject?: ExtractedField<string>;
  payment_term?: ExtractedField<string>;
  payment_due_date?: ExtractedField<string>;
  penalty_clause?: PenaltyClause;
}

export interface CriticNote {
  id: string;
  severity: CriticSeverity;
  field_path: string;
  message: string;
  resolved?: boolean;
}

export type CriticSeverity = "info" | "warning" | "blocker";

export interface DebtAcknowledgement {
  id: string;
  acknowledged_date?: ExtractedField<string>;
  summary?: ExtractedField<string>;
  acknowledged_amount_kzt?: ExtractedField<number | string> | null;
}

export type DecisionAction = "submit" | "advance" | "approve_lawyer_signature" | "approve_client" | "request_revision" | "escalate" | "send" | "record_reply" | "close";

export interface DecisionRecord {
  id: string;
  actor_id: string;
  actor_role: ActorRole;
  action: DecisionAction;
  from_status: CaseStatus;
  to_status: CaseStatus;
  comment?: string | null;
  decided_at: string;
  audit_log_id?: string | null;
}

export interface EscalationNote {
  id: string;
  reason: string;
  field_path?: string | null;
  created_at: string;
  resolved?: boolean;
}

export interface FieldSource {
  document_id: string;
  file_name: string;
  page?: number | null;
  fragment: string;
}

export interface PartiesBlock {
  creditor?: PartyInfo;
  debtor?: PartyInfo;
}

export interface PartyInfo {
  name?: ExtractedField<string>;
  bin?: ExtractedField<string>;
  address?: ExtractedField<string>;
  signatory?: ExtractedField<string>;
  authority?: ExtractedField<string>;
}

export type PenaltyBase = "overdue_amount" | "contract_total" | "unpaid_installment" | "other";

export interface PenaltyClause {
  rate_percent_per_day?: ExtractedField<number | string>;
  base?: ExtractedField<PenaltyBase>;
  cap_percent?: ExtractedField<number | string>;
  clause_reference?: ExtractedField<string>;
}

export interface PrimaryDocument {
  id: string;
  doc_type: PrimaryDocumentType;
  number?: ExtractedField<string>;
  doc_date?: ExtractedField<string>;
  amount_kzt?: ExtractedField<number | string>;
}

export type PrimaryDocumentType = "act" | "waybill" | "invoice";

export type ClientTimelineStage = "accepted" | "verified" | "awaiting_your_approval" | "sent" | "debtor_replied";

export const CASE_STATUS_TO_CLIENT_STAGE: Record<CaseStatus, ClientTimelineStage> = {
  "intake": "accepted",
  "qualifying": "accepted",
  "extracting": "accepted",
  "calculating": "accepted",
  "drafting": "accepted",
  "critiquing": "verified",
  "awaiting_lawyer_signature": "verified",
  "awaiting_client_approval": "awaiting_your_approval",
  "ready_to_send": "awaiting_your_approval",
  "sent": "sent",
  "debtor_replied": "debtor_replied",
  "escalated": "verified",
  "closed": "debtor_replied",
};

export interface CaseCard {
  id: string;
  schema_version?: string;
  status?: CaseStatus;
  created_at: string;
  updated_at: string;
  parties?: PartiesBlock;
  contract?: ContractBlock;
  primary_documents?: Array<PrimaryDocument>;
  correspondence?: Array<DebtAcknowledgement>;
  calculation?: CalculationBlock;
  critic_notes?: Array<CriticNote>;
  decision_history?: Array<DecisionRecord>;
  escalation_notes?: Array<EscalationNote>;
}
