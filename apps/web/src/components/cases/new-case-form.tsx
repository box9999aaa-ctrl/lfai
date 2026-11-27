"use client";

import type { Messages } from "@lfai/i18n";
import { AlertTriangle } from "lucide-react";
import * as React from "react";
import { Button } from "@/components/ui/button";
import { Field } from "@/components/ui/field";
import { api, type CaseSummary } from "@/lib/api";

interface NewCaseFormProps {
  t: Messages;
  onCreated: (created: CaseSummary) => void;
  onCancel: () => void;
}

export function NewCaseForm({ t, onCreated, onCancel }: NewCaseFormProps) {
  const f = t.cases.form;
  const [name, setName] = React.useState("");
  const [bin, setBin] = React.useState("");
  const [number, setNumber] = React.useState("");
  const [date, setDate] = React.useState("");
  const [errors, setErrors] = React.useState<{ name?: string; bin?: string }>({});
  const [serverError, setServerError] = React.useState(false);
  const [busy, setBusy] = React.useState(false);
  const nameRef = React.useRef<HTMLInputElement | null>(null);

  React.useEffect(() => nameRef.current?.focus(), []);

  async function submit(event: React.FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const next: { name?: string; bin?: string } = {};
    if (name.trim().length < 2) next.name = f.errorName;
    if (bin.trim() !== "" && !/^\d{12}$/.test(bin.trim())) next.bin = f.errorBin;
    setErrors(next);
    if (next.name || next.bin) return;

    setBusy(true);
    setServerError(false);
    try {
      const created = await api.createCase({
        debtor_name: name.trim(),
        ...(bin.trim() ? { debtor_bin: bin.trim() } : {}),
        ...(number.trim() ? { contract_number: number.trim() } : {}),
        ...(date ? { contract_date: date } : {}),
      });
      onCreated(created);
    } catch {
      setServerError(true);
      setBusy(false);
    }
  }

  return (
    <form
      noValidate
      onSubmit={submit}
      aria-labelledby="new-case-heading"
      data-testid="new-case-form"
      className="space-y-5 rounded-[var(--radius-card)] border border-[var(--border-default)] bg-[var(--bg-surface)] p-4 shadow-[var(--shadow-raised)] sm:p-6"
    >
      <h2
        id="new-case-heading"
        className="border-b border-[var(--brass-soft)] pb-2 text-[20px] font-semibold text-[var(--text-primary)]"
      >
        {f.heading}
      </h2>
      {serverError ? (
        <p
          role="alert"
          className="flex items-start gap-2 rounded-[var(--radius-control)] border border-[var(--status-danger-border)] bg-[var(--status-danger-bg)] px-3 py-2 text-[14px] font-medium text-[var(--status-danger-text)]"
        >
          <AlertTriangle size={20} className="mt-px shrink-0" aria-hidden="true" />
          <span>{f.errorServer}</span>
        </p>
      ) : null}
      <Field
        ref={nameRef}
        name="debtorName"
        label={f.debtorName}
        hint={f.debtorNameHint}
        error={errors.name}
        value={name}
        onChange={(e) => setName(e.target.value)}
        autoComplete="off"
      />
      <Field
        name="debtorBin"
        label={f.debtorBin}
        hint={f.debtorBinHint}
        error={errors.bin}
        value={bin}
        onChange={(e) => setBin(e.target.value)}
        inputMode="numeric"
        autoComplete="off"
      />
      <div className="grid grid-cols-1 gap-5 sm:grid-cols-2">
        <Field
          name="contractNumber"
          label={f.contractNumber}
          value={number}
          onChange={(e) => setNumber(e.target.value)}
          autoComplete="off"
        />
        <Field
          name="contractDate"
          label={f.contractDate}
          type="date"
          min="2000-01-01"
          value={date}
          onChange={(e) => setDate(e.target.value)}
          autoComplete="off"
        />
      </div>
      <p className="text-[12px] text-[var(--text-muted)]">{f.note}</p>
      <div className="flex flex-wrap gap-3">
        <Button type="submit" disabled={busy} data-testid="new-case-submit">
          {busy ? f.submitting : f.submit}
        </Button>
        <Button type="button" variant="secondary" onClick={onCancel}>
          {f.cancel}
        </Button>
      </div>
    </form>
  );
}
