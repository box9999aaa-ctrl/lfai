import type { CaseStatus, ClientStage } from "@/lib/api";

const TONE: Record<string, string> = {
  attention:
    "border-[var(--status-warning-border)] bg-[var(--status-warning-bg)] text-[var(--status-warning-text)]",
  done: "border-[var(--status-success-border)] bg-[var(--status-success-bg)] text-[var(--status-success-text)]",
  neutral: "border-[var(--border-default)] bg-[var(--bg-subtle)] text-[var(--text-secondary)]",
};

export function StatusBadge({
  label,
  tone = "neutral",
  testId,
}: {
  label: string;
  tone?: "attention" | "done" | "neutral";
  testId?: string;
}) {
  return (
    <span
      data-testid={testId}
      className={`inline-flex items-center rounded-full border px-2.5 py-0.5 text-[12px] font-medium ${TONE[tone]}`}
    >
      {label}
    </span>
  );
}

export function toneFor(status: CaseStatus | ClientStage): "attention" | "done" | "neutral" {
  if (status === "sent" || status === "debtor_replied" || status === "closed") return "done";
  if (status === "awaiting_your_approval" || status === "awaiting_client_approval") return "attention";
  return "neutral";
}
