"use client";

import { getMessages } from "@lfai/i18n";
import { AlertTriangle } from "lucide-react";
import { useRouter } from "next/navigation";
import * as React from "react";
import { LatinBackdrop } from "@/components/backdrop/latin-backdrop";
import { Button } from "@/components/ui/button";
import { Field } from "@/components/ui/field";
import { ApiError, login } from "@/lib/api";
import { AppShell } from "./app-shell";

export function LoginScreen() {
  return <AppShell mode="login">{({ locale }) => <LoginForm locale={locale} />}</AppShell>;
}

function LoginForm({ locale }: { locale: "ru" | "kk" }) {
  const t = getMessages(locale);
  const router = useRouter();
  const [email, setEmail] = React.useState("");
  const [password, setPassword] = React.useState("");
  const [error, setError] = React.useState<string | null>(null);
  const [busy, setBusy] = React.useState(false);

  async function submit(event: React.FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!email.trim() || !password) {
      setError(t.auth.errorRequired);
      return;
    }
    setBusy(true);
    setError(null);
    try {
      await login(email.trim(), password);
      router.replace("/cases");
    } catch (err) {
      if (err instanceof ApiError && err.status === 401) setError(t.auth.errorInvalid);
      else if (err instanceof ApiError && err.status === 429) setError(t.auth.errorRate);
      else setError(t.auth.errorGeneric);
      setBusy(false);
    }
  }

  return (
    <>
      <LatinBackdrop locale={locale}>
        <div className="space-y-3">
          <h1 className="text-[28px] font-semibold text-[var(--text-primary)] sm:text-[36px]">
            {t.auth.title}
          </h1>
          <p className="text-[16px] text-[var(--text-secondary)]">{t.auth.intro}</p>
        </div>
      </LatinBackdrop>

      <form
        noValidate
        onSubmit={submit}
        aria-labelledby="login-heading"
        data-testid="login-form"
        className="space-y-5 rounded-[var(--radius-card)] border border-[var(--border-default)] bg-[var(--bg-surface)] p-4 shadow-[var(--shadow-raised)] sm:p-6"
      >
        <h2
          id="login-heading"
          className="border-b border-[var(--brass-soft)] pb-2 text-[20px] font-semibold text-[var(--text-primary)]"
        >
          {t.auth.formHeading}
        </h2>
        {error ? (
          <p
            role="alert"
            data-testid="login-error"
            className="flex items-start gap-2 rounded-[var(--radius-control)] border border-[var(--status-danger-border)] bg-[var(--status-danger-bg)] px-3 py-2 text-[14px] font-medium text-[var(--status-danger-text)]"
          >
            <AlertTriangle size={20} className="mt-px shrink-0" aria-hidden="true" />
            <span>{error}</span>
          </p>
        ) : null}
        <Field
          name="email"
          label={t.auth.email}
          type="email"
          autoComplete="username"
          value={email}
          onChange={(e) => setEmail(e.target.value)}
        />
        <Field
          name="password"
          label={t.auth.password}
          type="password"
          autoComplete="current-password"
          value={password}
          onChange={(e) => setPassword(e.target.value)}
        />
        <Button type="submit" disabled={busy} data-testid="login-submit">
          {busy ? t.auth.submitting : t.auth.submit}
        </Button>
        <p className="text-[12px] text-[var(--text-muted)]">{t.auth.noAccount}</p>
      </form>
    </>
  );
}
