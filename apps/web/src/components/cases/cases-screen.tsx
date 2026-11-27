"use client";

import { formatDateDdMmYyyy } from "@lfai/i18n";
import { Plus } from "lucide-react";
import Link from "next/link";
import * as React from "react";
import { AppShell, useApp } from "@/components/app/app-shell";
import { Button } from "@/components/ui/button";
import { api, type CaseSummary } from "@/lib/api";
import { NewCaseForm } from "./new-case-form";
import { StatusBadge, toneFor } from "./status-badge";

export function CasesScreen() {
  return (
    <AppShell mode="private">
      <CasesContent />
    </AppShell>
  );
}

function CasesContent() {
  const { me, t } = useApp();
  const isClient = me.role === "client";
  const [attention, setAttention] = React.useState(!isClient);
  const [cases, setCases] = React.useState<CaseSummary[] | null>(null);
  const [failed, setFailed] = React.useState(false);
  const [showForm, setShowForm] = React.useState(false);

  const load = React.useCallback(() => {
    setFailed(false);
    api
      .listCases(!isClient && attention)
      .then(setCases)
      .catch(() => setFailed(true));
  }, [attention, isClient]);

  React.useEffect(load, [load]);

  const empty = isClient
    ? t.cases.emptyClient
    : attention
      ? t.cases.emptyAttention
      : t.cases.emptyAll;

  return (
    <>
      <div className="space-y-2">
        <h1 className="text-[28px] font-semibold text-[var(--text-primary)] sm:text-[36px]">
          {isClient ? t.cases.titleClient : t.cases.titleStaff}
        </h1>
        <p className="text-[16px] text-[var(--text-secondary)]">
          {isClient ? t.cases.introClient : t.cases.introStaff}
        </p>
      </div>

      {isClient && cases && cases.length > 0 && !showForm ? (
        <Button type="button" onClick={() => setShowForm(true)} data-testid="new-case-open">
          <Plus size={20} aria-hidden="true" />
          {t.cases.newCase}
        </Button>
      ) : null}

      {!isClient ? (
        <div role="group" aria-label={t.cases.filterLabel} className="flex gap-2">
          {[
            { value: true, label: t.cases.filterAttention, id: "filter-attention" },
            { value: false, label: t.cases.filterAll, id: "filter-all" },
          ].map((item) => (
            <button
              key={item.id}
              type="button"
              data-testid={item.id}
              aria-pressed={attention === item.value}
              onClick={() => setAttention(item.value)}
              className={`min-h-[44px] cursor-pointer rounded-[var(--radius-control)] border px-4 text-[14px] font-medium ${
                attention === item.value
                  ? "border-transparent bg-[var(--accent)] text-[var(--accent-foreground)]"
                  : "border-[var(--border-default)] bg-[var(--bg-surface)] text-[var(--text-primary)] hover:bg-[var(--bg-subtle)]"
              }`}
            >
              {item.label}
            </button>
          ))}
        </div>
      ) : null}

      {isClient && showForm ? (
        <NewCaseForm
          t={t}
          onCancel={() => setShowForm(false)}
          onCreated={(created) => {
            setShowForm(false);
            setCases((prev) => [created, ...(prev ?? [])]);
          }}
        />
      ) : null}

      {failed ? (
        <div role="alert" className="space-y-3" data-testid="cases-error">
          <p className="text-[14px] font-medium text-[var(--status-danger-text)]">
            {t.cases.detail.loadFailed}
          </p>
          <Button type="button" variant="secondary" onClick={load}>
            {t.cases.detail.retry}
          </Button>
        </div>
      ) : cases === null ? (
        <p role="status" className="text-[14px] text-[var(--text-muted)]">
          {t.auth.loading}
        </p>
      ) : cases.length === 0 ? (
        !showForm && (
          <div
            data-testid="cases-empty"
            className="space-y-4 rounded-[var(--radius-card)] border border-[var(--border-default)] bg-[var(--bg-surface)] p-6"
          >
            <p className="text-[16px] text-[var(--text-secondary)]">{empty}</p>
            {isClient ? (
              <Button type="button" onClick={() => setShowForm(true)} data-testid="new-case-open">
                {t.cases.emptyClientAction}
              </Button>
            ) : null}
          </div>
        )
      ) : (
        <ul aria-label={t.cases.listLabel} data-testid="cases-list" className="space-y-3">
          {cases.map((c) => {
            const label = isClient ? t.stages[c.client_stage] : t.statuses[c.status];
            return (
              <li key={c.id}>
                <Link
                  href={`/cases/${c.id}`}
                  data-testid="case-link"
                  className="block space-y-2 rounded-[var(--radius-card)] border border-[var(--border-default)] bg-[var(--bg-surface)] p-4 shadow-[var(--shadow-raised)] transition-[border-color] duration-[var(--duration-fast)] hover:border-[var(--border-strong)]"
                >
                  <div className="flex flex-wrap items-start justify-between gap-2">
                    <p className="font-display text-[20px] font-semibold text-[var(--text-primary)]">
                      {c.debtor_name ?? t.cases.unnamed}
                    </p>
                    <div className="flex flex-wrap gap-2">
                      {c.needs_attention ? (
                        <StatusBadge label={t.cases.needsYou} tone="attention" testId="needs-you" />
                      ) : null}
                      <StatusBadge
                        label={label}
                        tone={toneFor(isClient ? c.client_stage : c.status)}
                        testId="case-status"
                      />
                    </div>
                  </div>
                  <p className="text-[14px] text-[var(--text-secondary)]">
                    {t.cases.contract}: {c.contract_number ?? t.cases.noContract} ·{" "}
                    {t.cases.updated} {formatDateDdMmYyyy(c.updated_at)}
                  </p>
                </Link>
              </li>
            );
          })}
        </ul>
      )}
    </>
  );
}
