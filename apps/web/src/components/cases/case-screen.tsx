"use client";

import type { Messages } from "@lfai/i18n";
import { formatDateDdMmYyyy } from "@lfai/i18n";
import { AlertTriangle, ArrowLeft, FileText } from "lucide-react";
import Link from "next/link";
import * as React from "react";
import { AppShell, useApp } from "@/components/app/app-shell";
import { Button } from "@/components/ui/button";
import {
  ApiError,
  api,
  type ActionOption,
  type CaseDetail,
  type ClientStage,
} from "@/lib/api";
import { fill, formatDateTime, formatTenge } from "@/lib/format";
import { StatusBadge, toneFor } from "./status-badge";

const STAGES: ClientStage[] = [
  "accepted",
  "verified",
  "awaiting_your_approval",
  "sent",
  "debtor_replied",
];

/** The main step of a screen is a gate decision; everything else is secondary. */
const PRIMARY = new Set(["approve_lawyer_signature", "approve_client"]);

export function CaseScreen({ caseId }: { caseId: string }) {
  return (
    <AppShell mode="private">
      <CaseContent caseId={caseId} />
    </AppShell>
  );
}

function actionLabel(t: Messages, option: ActionOption): string {
  if (option.action === "advance") {
    return fill(t.actions.advance, { status: t.statuses[option.to_status] });
  }
  return t.actions[option.action];
}

function Section({
  id,
  title,
  children,
  testId,
}: {
  id: string;
  title: string;
  children: React.ReactNode;
  testId?: string;
}) {
  return (
    <section
      aria-labelledby={id}
      data-testid={testId}
      className="space-y-3 rounded-[var(--radius-card)] border border-[var(--border-default)] bg-[var(--bg-surface)] p-4 shadow-[var(--shadow-raised)] sm:p-6"
    >
      <h2
        id={id}
        className="border-b border-[var(--brass-soft)] pb-2 text-[20px] font-semibold text-[var(--text-primary)]"
      >
        {title}
      </h2>
      {children}
    </section>
  );
}

function CaseContent({ caseId }: { caseId: string }) {
  const { me, t } = useApp();
  const d = t.cases.detail;
  const isClient = me.role === "client";
  const [detail, setDetail] = React.useState<CaseDetail | null>(null);
  const [loadError, setLoadError] = React.useState<"failed" | "notFound" | null>(null);
  const [comment, setComment] = React.useState("");
  const [message, setMessage] = React.useState<string | null>(null);
  const [busy, setBusy] = React.useState(false);

  const load = React.useCallback(() => {
    setLoadError(null);
    api
      .getCase(caseId)
      .then(setDetail)
      .catch((err: unknown) =>
        setLoadError(err instanceof ApiError && err.status === 404 ? "notFound" : "failed"),
      );
  }, [caseId]);

  React.useEffect(load, [load]);

  async function run(option: ActionOption) {
    if (option.comment_required && !comment.trim()) {
      setMessage(d.commentRequired);
      return;
    }
    setBusy(true);
    setMessage(null);
    try {
      const updated = await api.transition(
        caseId,
        option.action,
        option.to_status,
        comment.trim() || null,
      );
      setDetail(updated);
      setComment("");
    } catch (err) {
      if (err instanceof ApiError && err.status === 409) {
        setMessage(d.conflict);
        load();
      } else {
        setMessage(d.actionFailed);
      }
    } finally {
      setBusy(false);
    }
  }

  async function openDocument() {
    setMessage(null);
    try {
      const url = await api.documentBlobUrl(caseId);
      const link = document.createElement("a");
      link.href = url;
      link.target = "_blank";
      link.rel = "noopener";
      link.click();
      window.setTimeout(() => URL.revokeObjectURL(url), 60_000);
    } catch {
      setMessage(d.documentError);
    }
  }

  const back = (
    <Link
      href="/cases"
      className="inline-flex min-h-[44px] items-center gap-1.5 text-[14px] font-medium text-[var(--accent-text,var(--text-primary))] underline-offset-4 hover:underline"
    >
      <ArrowLeft size={20} aria-hidden="true" />
      {d.back}
    </Link>
  );

  if (loadError) {
    return (
      <>
        {back}
        <div role="alert" className="space-y-3" data-testid="case-error">
          <h1 className="text-[28px] font-semibold text-[var(--text-primary)] sm:text-[36px]">
            {loadError === "notFound" ? d.notFound : d.loadFailed}
          </h1>
          {loadError === "failed" ? (
            <Button type="button" variant="secondary" onClick={load}>
              {d.retry}
            </Button>
          ) : null}
        </div>
      </>
    );
  }
  if (!detail) {
    return (
      <p role="status" className="text-[14px] text-[var(--text-muted)]">
        {t.auth.loading}
      </p>
    );
  }

  const { summary, case: card, available_actions: options } = detail;
  const currentStage = STAGES.indexOf(summary.client_stage);
  const notSet = d.notSet;
  const hasCommentOption = options.some((o) => o.comment_required);
  const primaryOption =
    options.find((o) => PRIMARY.has(o.action)) ??
    options.find((o) => o.action === "advance" || o.action === "send" || o.action === "record_reply");

  const calc = card.calculation;
  const calcRows: Array<[string, string, string]> = [];
  if (calc.principal_kzt) calcRows.push(["principal", formatTenge(calc.principal_kzt.value), calc.principal_kzt.formula]);
  if (calc.penalty_kzt) calcRows.push(["penalty", formatTenge(calc.penalty_kzt.value), calc.penalty_kzt.formula]);
  if (calc.state_duty_kzt) calcRows.push(["duty", formatTenge(calc.state_duty_kzt.value), calc.state_duty_kzt.formula]);

  return (
    <>
      {back}

      <div className="space-y-3">
        <h1
          data-testid="case-title"
          className="font-display text-[28px] font-semibold text-[var(--text-primary)] sm:text-[36px]"
        >
          {card.parties.debtor.name.value ?? t.cases.unnamed}
        </h1>
        <div className="flex flex-wrap gap-2">
          <StatusBadge
            label={isClient ? t.stages[summary.client_stage] : t.statuses[summary.status]}
            tone={toneFor(isClient ? summary.client_stage : summary.status)}
            testId="case-status"
          />
          {summary.needs_attention ? (
            <StatusBadge label={t.cases.needsYou} tone="attention" />
          ) : null}
        </div>
      </div>

      {message ? (
        <p
          role="alert"
          data-testid="case-message"
          className="flex items-start gap-2 rounded-[var(--radius-control)] border border-[var(--status-danger-border)] bg-[var(--status-danger-bg)] px-3 py-2 text-[14px] font-medium text-[var(--status-danger-text)]"
        >
          <AlertTriangle size={20} className="mt-px shrink-0" aria-hidden="true" />
          <span>{message}</span>
        </p>
      ) : null}

      <Section id="actions-heading" title={d.actions} testId="actions">
        {options.length === 0 ? (
          <p className="text-[14px] text-[var(--text-secondary)]">{d.actionsNone}</p>
        ) : (
          <div className="space-y-4">
            {options.some((o) => o.action === "approve_client") ? (
              <p className="text-[14px] text-[var(--text-secondary)]">{d.approveClientNote}</p>
            ) : null}
            {options.some((o) => o.action === "approve_lawyer_signature") ? (
              <p className="text-[14px] text-[var(--text-secondary)]">{d.signNote}</p>
            ) : null}
            {hasCommentOption ? (
              <div className="space-y-1.5">
                <label
                  htmlFor="action-comment"
                  className="block text-[14px] font-medium text-[var(--text-primary)]"
                >
                  {d.comment}
                </label>
                <textarea
                  id="action-comment"
                  data-testid="action-comment"
                  rows={3}
                  maxLength={2000}
                  value={comment}
                  onChange={(e) => setComment(e.target.value)}
                  className="block w-full rounded-[var(--radius-control)] border border-[var(--border-default)] bg-[var(--bg-surface)] px-3 py-2.5 text-[16px] text-[var(--text-primary)] hover:border-[var(--border-strong)]"
                />
              </div>
            ) : null}
            <div className="flex flex-wrap gap-3">
              {options.map((o) => (
                <Button
                  key={`${o.action}-${o.to_status}`}
                  type="button"
                  variant={o === primaryOption ? "primary" : "secondary"}
                  disabled={busy}
                  data-testid={`action-${o.action}${o.action === "advance" ? `-${o.to_status}` : ""}`}
                  onClick={() => run(o)}
                >
                  {actionLabel(t, o)}
                </Button>
              ))}
            </div>
          </div>
        )}
      </Section>

      <Section id="timeline-heading" title={d.timeline} testId="timeline">
        <ol className="space-y-2">
          {STAGES.map((stage, index) => {
            const current = index === currentStage;
            const passed = index < currentStage;
            return (
              <li
                key={stage}
                aria-current={current ? "step" : undefined}
                data-testid={`stage-${stage}`}
                data-state={current ? "current" : passed ? "passed" : "upcoming"}
                className={`flex items-center gap-3 text-[14px] ${
                  current
                    ? "font-semibold text-[var(--text-primary)]"
                    : passed
                      ? "text-[var(--text-secondary)]"
                      : "text-[var(--text-muted)]"
                }`}
              >
                <span
                  aria-hidden="true"
                  className={`h-2.5 w-2.5 shrink-0 rounded-full border ${
                    current || passed
                      ? "border-[var(--brass)] bg-[var(--brass)]"
                      : "border-[var(--border-strong)]"
                  }`}
                />
                <span>{t.stages[stage]}</span>
                {current ? (
                  <span className="text-[12px] font-normal text-[var(--text-muted)]">
                    ({d.timelineCurrent})
                  </span>
                ) : null}
              </li>
            );
          })}
        </ol>
      </Section>

      <Section id="document-heading" title={d.document} testId="document">
        {detail.document_available ? (
          <div className="space-y-3">
            <p className="text-[14px] text-[var(--text-secondary)]">{d.documentNote}</p>
            <Button type="button" variant="secondary" onClick={openDocument} data-testid="document-open">
              <FileText size={20} aria-hidden="true" />
              {d.documentOpen}
            </Button>
          </div>
        ) : (
          <p className="text-[14px] text-[var(--text-secondary)]">{d.documentNone}</p>
        )}
      </Section>

      <Section id="parties-heading" title={d.parties} testId="parties">
        <dl className="grid grid-cols-1 gap-x-6 gap-y-3 text-[14px] sm:grid-cols-2">
          {[
            [d.creditor, card.parties.creditor.name.value],
            [`${d.creditor}, ${d.bin}`, card.parties.creditor.bin.value],
            [d.debtor, card.parties.debtor.name.value],
            [`${d.debtor}, ${d.bin}`, card.parties.debtor.bin.value],
            [d.contractNumber, card.contract.number.value],
            [
              d.contractDate,
              card.contract.contract_date.value
                ? formatDateDdMmYyyy(card.contract.contract_date.value)
                : null,
            ],
          ].map(([label, value]) => (
            <div key={label}>
              <dt className="text-[12px] text-[var(--text-muted)]">{label}</dt>
              <dd className="tabular-nums text-[var(--text-primary)]">{value ?? notSet}</dd>
            </div>
          ))}
        </dl>
      </Section>

      <Section id="calc-heading" title={d.calculation} testId="calculation">
        {calcRows.length === 0 ? (
          <p className="text-[14px] text-[var(--text-secondary)]">{d.calculationNone}</p>
        ) : (
          <ul className="space-y-3">
            {calcRows.map(([key, value, formula]) => (
              <li key={key} className="text-[14px]">
                <p className="font-display text-[20px] font-bold tabular-nums text-[var(--text-primary)]">
                  {value}
                </p>
                <p className="text-[12px] text-[var(--text-muted)]">{formula}</p>
              </li>
            ))}
          </ul>
        )}
      </Section>

      {!isClient ? (
        <Section id="review-heading" title={d.review} testId="review">
          <p className="text-[14px] text-[var(--text-secondary)]">{d.reviewNote}</p>
          {detail.review_fields.length === 0 ? (
            <p className="text-[14px] text-[var(--text-secondary)]">{d.reviewNone}</p>
          ) : (
            <ul className="flex flex-wrap gap-2">
              {detail.review_fields.map((path) => (
                <li
                  key={path}
                  className="rounded-[6px] bg-[var(--bg-subtle)] px-2 py-1 font-mono text-[12px] text-[var(--text-secondary)]"
                >
                  {path}
                </li>
              ))}
            </ul>
          )}
        </Section>
      ) : null}

      <Section id="decisions-heading" title={d.decisions} testId="decisions">
        {card.decision_history.length === 0 ? (
          <p className="text-[14px] text-[var(--text-secondary)]">{d.decisionsNone}</p>
        ) : (
          <ol className="space-y-3">
            {[...card.decision_history].reverse().map((r) => (
              <li key={r.id} className="space-y-0.5 text-[14px]" data-testid="decision">
                <p className="text-[12px] text-[var(--text-muted)]">
                  {formatDateTime(r.decided_at)} · {t.roles[r.actor_role]}
                </p>
                <p className="font-medium text-[var(--text-primary)]">
                  {r.action === "advance"
                    ? fill(d.history.advance, { status: t.statuses[r.to_status] })
                    : d.history[r.action]}
                </p>
                {r.comment ? (
                  <p className="text-[var(--text-secondary)]">{r.comment}</p>
                ) : null}
              </li>
            ))}
          </ol>
        )}
      </Section>
    </>
  );
}
