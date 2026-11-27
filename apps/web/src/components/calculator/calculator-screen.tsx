"use client";

import { getMessages } from "@lfai/i18n";
import { AlertTriangle } from "lucide-react";
import * as React from "react";
import { LatinBackdrop } from "@/components/backdrop/latin-backdrop";
import { SiteHeader } from "@/components/site-header";
import { Button } from "@/components/ui/button";
import { Field } from "@/components/ui/field";
import {
  CalcApiError,
  requestCalculation,
  type CalcFailure,
  type CalcResponse,
} from "@/lib/calc-api";
import {
  EMPTY_FORM,
  buildRequest,
  firstInvalidField,
  todayInKazakhstan,
  validate,
  type CalcFormValues,
  type FieldName,
  type FormErrors,
} from "@/lib/calc-form";
import { fill } from "@/lib/format";
import { usePreferences } from "@/lib/use-preferences";
import { CalculatorResult } from "./calculator-result";

export function CalculatorScreen() {
  const { locale, setLocale, theme, setTheme } = usePreferences();
  const t = getMessages(locale);
  const c = t.calculator;

  const [values, setValues] = React.useState<CalcFormValues>(EMPTY_FORM);
  const [errors, setErrors] = React.useState<FormErrors>({});
  const [submitting, setSubmitting] = React.useState(false);
  const [response, setResponse] = React.useState<CalcResponse | null>(null);
  const [failure, setFailure] = React.useState<CalcFailure | null>(null);
  const resultHeadingRef = React.useRef<HTMLHeadingElement | null>(null);
  const abortRef = React.useRef<AbortController | null>(null);

  React.useEffect(() => () => abortRef.current?.abort(), []);

  React.useEffect(() => {
    if (response) resultHeadingRef.current?.focus();
  }, [response]);

  function update(name: FieldName, value: string) {
    setValues((prev) => ({ ...prev, [name]: value }));
    setErrors((prev) => {
      if (prev[name] === undefined) return prev;
      const next = { ...prev };
      delete next[name];
      return next;
    });
  }

  async function handleSubmit(event: React.FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (submitting) return;

    const found = validate(values);
    setErrors(found);
    setFailure(null);

    const firstInvalid = firstInvalidField(found);
    if (firstInvalid) {
      document.getElementById(`field-${firstInvalid}`)?.focus();
      return;
    }

    abortRef.current?.abort();
    const controller = new AbortController();
    abortRef.current = controller;
    setSubmitting(true);
    try {
      setResponse(await requestCalculation(buildRequest(values), controller.signal));
    } catch (error) {
      if (error instanceof DOMException && error.name === "AbortError") return;
      setResponse(null);
      setFailure(
        error instanceof CalcApiError ? error.failure : { kind: "server" },
      );
    } finally {
      setSubmitting(false);
    }
  }

  function handleReset() {
    abortRef.current?.abort();
    setValues(EMPTY_FORM);
    setErrors({});
    setFailure(null);
    setResponse(null);
    setSubmitting(false);
  }

  const errorText = (name: FieldName): string | undefined => {
    const code = errors[name];
    return code ? c.errors[code] : undefined;
  };

  const failureText = (() => {
    if (!failure) return null;
    switch (failure.kind) {
      case "rate_limited":
        return fill(c.apiErrors.rateLimited, { seconds: failure.retryAfterSeconds });
      case "network":
        return c.apiErrors.network;
      case "rejected":
        return failure.detail ?? c.apiErrors.rejected;
      default:
        return c.apiErrors.server;
    }
  })();

  const invalidCount = Object.keys(errors).length;
  const today = todayInKazakhstan();

  return (
    <div className="flex min-h-screen flex-col">
      <SiteHeader
        locale={locale}
        onLocaleChange={setLocale}
        theme={theme}
        onThemeChange={setTheme}
      />

      <main className="mx-auto w-full max-w-[720px] flex-1 space-y-6 px-4 py-8 sm:px-6">
        <LatinBackdrop locale={locale}>
          <div className="space-y-3">
            <h1 className="text-[28px] font-semibold text-[var(--text-primary)] sm:text-[36px]">
              {c.title}
            </h1>
            <p className="text-[16px] text-[var(--text-secondary)]">{c.intro}</p>
          </div>
        </LatinBackdrop>

        <form
          noValidate
          onSubmit={handleSubmit}
          aria-labelledby="calc-form-heading"
          data-testid="calc-form"
          className="space-y-5 rounded-[var(--radius-card)] border border-[var(--border-default)] bg-[var(--bg-surface)] p-4 shadow-[var(--shadow-raised)] sm:p-6"
        >
          <h2
            id="calc-form-heading"
            className="border-b border-[var(--brass-soft)] pb-2 text-[20px] font-semibold text-[var(--text-primary)]"
          >
            {c.formHeading}
          </h2>

          {invalidCount > 0 ? (
            <p
              role="alert"
              data-testid="calc-error-summary"
              className="flex items-start gap-2 rounded-[var(--radius-control)] border border-[var(--status-danger-border)] bg-[var(--status-danger-bg)] px-3 py-2 text-[14px] font-medium text-[var(--status-danger-text)]"
            >
              <AlertTriangle size={20} className="mt-px shrink-0" aria-hidden="true" />
              <span>{c.errors.summary}</span>
            </p>
          ) : null}

          <Field
            name="debtAmount"
            label={c.fields.debtAmount.label}
            hint={c.fields.debtAmount.hint}
            error={errorText("debtAmount")}
            value={values.debtAmount}
            onChange={(e) => update("debtAmount", e.target.value)}
            inputMode="decimal"
            autoComplete="off"
            placeholder="1 500 000"
          />

          <Field
            name="dueDate"
            label={c.fields.dueDate.label}
            hint={c.fields.dueDate.hint}
            error={errorText("dueDate")}
            value={values.dueDate}
            onChange={(e) => update("dueDate", e.target.value)}
            type="date"
            min="2000-01-01"
            autoComplete="off"
          />

          <div className="grid grid-cols-1 gap-5 sm:grid-cols-2">
            <Field
              name="penaltyRate"
              label={c.fields.penaltyRate.label}
              hint={c.fields.penaltyRate.hint}
              optionalLabel={c.optional}
              error={errorText("penaltyRate")}
              value={values.penaltyRate}
              onChange={(e) => update("penaltyRate", e.target.value)}
              inputMode="decimal"
              autoComplete="off"
              placeholder="0,1"
            />
            <Field
              name="penaltyCap"
              label={c.fields.penaltyCap.label}
              hint={c.fields.penaltyCap.hint}
              optionalLabel={c.optional}
              error={errorText("penaltyCap")}
              value={values.penaltyCap}
              onChange={(e) => update("penaltyCap", e.target.value)}
              inputMode="decimal"
              autoComplete="off"
              placeholder="10"
            />
          </div>

          <div className="grid grid-cols-1 gap-5 sm:grid-cols-2">
            <Field
              name="paidAmount"
              label={c.fields.paidAmount.label}
              hint={c.fields.paidAmount.hint}
              optionalLabel={c.optional}
              error={errorText("paidAmount")}
              value={values.paidAmount}
              onChange={(e) => update("paidAmount", e.target.value)}
              inputMode="decimal"
              autoComplete="off"
            />
            <Field
              name="paidDate"
              label={c.fields.paidDate.label}
              hint={c.fields.paidDate.hint}
              optionalLabel={c.optional}
              error={errorText("paidDate")}
              value={values.paidDate}
              onChange={(e) => update("paidDate", e.target.value)}
              type="date"
              min="2000-01-01"
              max={today}
              autoComplete="off"
            />
          </div>

          <div className="flex flex-col gap-3 pt-1 sm:flex-row">
            <Button
              type="submit"
              variant="primary"
              data-testid="calc-submit"
              disabled={submitting}
              aria-busy={submitting}
              className="min-h-[44px] w-full sm:w-auto"
            >
              {submitting ? c.actions.submitting : c.actions.submit}
            </Button>
            <Button
              type="button"
              variant="secondary"
              data-testid="calc-reset"
              onClick={handleReset}
              className="min-h-[44px] w-full sm:w-auto"
            >
              {c.actions.reset}
            </Button>
          </div>

          {failureText ? (
            <p
              role="alert"
              data-testid="calc-failure"
              className="flex items-start gap-2 rounded-[var(--radius-control)] border border-[var(--status-danger-border)] bg-[var(--status-danger-bg)] px-3 py-2 text-[14px] font-medium text-[var(--status-danger-text)]"
            >
              <AlertTriangle size={20} className="mt-px shrink-0" aria-hidden="true" />
              <span>{failureText}</span>
            </p>
          ) : null}
        </form>

        {response ? (
          <CalculatorResult locale={locale} data={response} headingRef={resultHeadingRef} />
        ) : null}
      </main>

      <footer className="mx-auto w-full max-w-[720px] px-4 pb-10 pt-2 sm:px-6">
        <p
          data-testid="principle"
          className="font-display border-t border-[var(--brass-soft)] pt-4 text-center text-[16px] italic text-[var(--brass-text)]"
        >
          {t.brand.principle}
        </p>
      </footer>
    </div>
  );
}
