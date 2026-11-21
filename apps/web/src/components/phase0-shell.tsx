"use client";

import { CASE_SCHEMA_VERSION } from "@lfai/case-schema";
import {
  formatDateDdMmYyyy,
  formatKzt,
  getMessages,
  type Locale,
} from "@lfai/i18n";
import { CheckCircle2, AlertTriangle, Moon, RefreshCw, Sun, XCircle } from "lucide-react";
import * as React from "react";
import { Button } from "@/components/ui/button";

export interface DependencyCheck {
  ok: boolean;
  latency_ms: number;
  detail: string;
}

export interface HealthPayload {
  apiReachable: boolean;
  status: "ok" | "degraded" | "unreachable";
  schema_version: string | null;
  checked_at: string;
  dependencies: {
    postgres: DependencyCheck;
    redis: DependencyCheck;
    s3: DependencyCheck;
  };
}

type Theme = "light" | "dark";

interface Phase0ShellProps {
  initialHealth: HealthPayload;
}

export function Phase0Shell({ initialHealth }: Phase0ShellProps) {
  const [locale, setLocale] = React.useState<Locale>("ru");
  const [theme, setTheme] = React.useState<Theme>("light");
  const [health, setHealth] = React.useState<HealthPayload>(initialHealth);
  const [isChecking, setIsChecking] = React.useState(false);

  const t = getMessages(locale);

  React.useEffect(() => {
    document.documentElement.lang = locale;
  }, [locale]);

  React.useEffect(() => {
    const savedTheme = window.localStorage.getItem("lfai-theme");
    if (savedTheme === "dark" || savedTheme === "light") {
      setTheme(savedTheme);
    }
  }, []);

  React.useEffect(() => {
    document.documentElement.setAttribute("data-theme", theme);
    document.documentElement.classList.toggle("dark", theme === "dark");
    window.localStorage.setItem("lfai-theme", theme);
  }, [theme]);

  async function handleRefresh() {
    setIsChecking(true);
    try {
      const response = await fetch("/api/health", { cache: "no-store" });
      const data = (await response.json()) as HealthPayload;
      setHealth(data);
    } catch {
      setHealth((prev) => ({
        ...prev,
        apiReachable: false,
        status: "unreachable",
        checked_at: new Date().toISOString(),
      }));
    } finally {
      setIsChecking(false);
    }
  }

  const overallBadge = (() => {
    if (!health.apiReachable || health.status === "unreachable") {
      return {
        label: t.phase0.statusError,
        style:
          "bg-[var(--status-danger-bg)] border-[var(--status-danger-border)] text-[var(--status-danger-text)]",
        Icon: XCircle,
      };
    }
    if (health.status === "degraded") {
      return {
        label: t.phase0.statusDegraded,
        style:
          "bg-[var(--status-warning-bg)] border-[var(--status-warning-border)] text-[var(--status-warning-text)]",
        Icon: AlertTriangle,
      };
    }
    return {
      label: t.phase0.statusOk,
      style:
        "bg-[var(--status-success-bg)] border-[var(--status-success-border)] text-[var(--status-success-text)]",
      Icon: CheckCircle2,
    };
  })();

  const OverallIcon = overallBadge.Icon;

  const dependencyRows: Array<{
    key: "api" | "postgres" | "redis" | "s3";
    label: string;
    ok: boolean;
    latencyMs: number | null;
  }> = [
    {
      key: "api",
      label: t.phase0.dependencies.api,
      ok: health.apiReachable,
      latencyMs: null,
    },
    {
      key: "postgres",
      label: t.phase0.dependencies.postgres,
      ok: health.dependencies.postgres.ok,
      latencyMs: health.dependencies.postgres.latency_ms,
    },
    {
      key: "redis",
      label: t.phase0.dependencies.redis,
      ok: health.dependencies.redis.ok,
      latencyMs: health.dependencies.redis.latency_ms,
    },
    {
      key: "s3",
      label: t.phase0.dependencies.s3,
      ok: health.dependencies.s3.ok,
      latencyMs: health.dependencies.s3.latency_ms,
    },
  ];

  return (
    <div className="min-h-screen flex flex-col">
      <header className="border-b border-[var(--border-default)] bg-[var(--bg-surface)]">
        <div className="mx-auto flex w-full max-w-[720px] items-center justify-between gap-4 px-4 py-4 sm:px-6">
          <div className="min-w-0">
            <p className="text-[16px] font-semibold text-[var(--text-primary)] truncate">
              {t.brand.name}
            </p>
          </div>

          <nav
            aria-label={t.header.navLandmark}
            className="flex items-center gap-2 shrink-0"
          >
            <div
              role="group"
              aria-label={t.header.languageLabel}
              className="inline-flex rounded-[var(--radius-control)] border border-[var(--border-default)] bg-[var(--bg-subtle)] p-0.5"
            >
              <button
                type="button"
                data-testid="lang-ru"
                aria-pressed={locale === "ru"}
                onClick={() => setLocale("ru")}
                className={`rounded-[6px] px-2.5 py-1 text-[14px] font-medium transition-[background-color,color] duration-[var(--duration-fast)] ease-[var(--ease-out)] cursor-pointer ${
                  locale === "ru"
                    ? "bg-[var(--bg-surface)] text-[var(--text-primary)] border border-[var(--border-default)]"
                    : "text-[var(--text-secondary)] hover:text-[var(--text-primary)] border border-transparent"
                }`}
              >
                RU
              </button>
              <button
                type="button"
                data-testid="lang-kk"
                aria-pressed={locale === "kk"}
                onClick={() => setLocale("kk")}
                className={`rounded-[6px] px-2.5 py-1 text-[14px] font-medium transition-[background-color,color] duration-[var(--duration-fast)] ease-[var(--ease-out)] cursor-pointer ${
                  locale === "kk"
                    ? "bg-[var(--bg-surface)] text-[var(--text-primary)] border border-[var(--border-default)]"
                    : "text-[var(--text-secondary)] hover:text-[var(--text-primary)] border border-transparent"
                }`}
              >
                KZ
              </button>
            </div>

            <Button
              type="button"
              variant="secondary"
              data-testid="theme-toggle"
              aria-label={
                theme === "light" ? t.header.themeToggleToDark : t.header.themeToggleToLight
              }
              onClick={() => setTheme((prev) => (prev === "light" ? "dark" : "light"))}
              className="px-2.5 py-2"
            >
              {theme === "light" ? (
                <Moon size={20} aria-hidden="true" />
              ) : (
                <Sun size={20} aria-hidden="true" />
              )}
            </Button>
          </nav>
        </div>
      </header>

      <main className="mx-auto w-full max-w-[720px] flex-1 px-4 py-8 sm:px-6">
        <div className="space-y-6">
          <div className="space-y-3">
            <span className="inline-flex items-center rounded-[var(--radius-chip)] border border-[var(--border-default)] bg-[var(--bg-surface)] px-3 py-1 text-[12px] font-medium text-[var(--text-secondary)]">
              {t.phase0.badge}
            </span>
            <h1 className="text-[28px] sm:text-[36px] font-semibold text-[var(--text-primary)]">
              {t.phase0.heading}
            </h1>
            <p className="text-[16px] text-[var(--text-secondary)]">
              {t.phase0.description}
            </p>
          </div>

          <section
            aria-labelledby="stack-status-heading"
            className="rounded-[var(--radius-card)] border border-[var(--border-default)] bg-[var(--bg-surface)] p-6 shadow-[var(--shadow-raised)] space-y-6"
          >
            <div className="flex flex-wrap items-center justify-between gap-4 border-b border-[var(--border-default)] pb-4">
              <div>
                <h2
                  id="stack-status-heading"
                  className="text-[14px] font-medium text-[var(--text-secondary)]"
                >
                  {t.phase0.overallStatusLabel}
                </h2>
                <p className="mt-1 text-[14px] text-[var(--text-muted)]">
                  {t.brand.subtitle}
                </p>
              </div>
              <span
                data-testid="overall-status-badge"
                className={`inline-flex items-center gap-2 rounded-[var(--radius-chip)] border px-3 py-1 text-[14px] font-medium ${overallBadge.style}`}
              >
                <OverallIcon size={20} aria-hidden="true" />
                <span>{overallBadge.label}</span>
              </span>
            </div>

            <dl className="grid grid-cols-1 gap-4 sm:grid-cols-2">
              <div className="rounded-[var(--radius-control)] border border-[var(--border-default)] bg-[var(--bg-subtle)] p-4">
                <dt className="text-[12px] font-medium text-[var(--text-secondary)]">
                  {t.phase0.schemaVersionLabel}
                </dt>
                <dd
                  data-testid="schema-version-value"
                  className="mt-1 text-[20px] font-semibold text-[var(--text-primary)] tabular-nums"
                >
                  v{health.schema_version ?? CASE_SCHEMA_VERSION}
                </dd>
              </div>

              <div className="rounded-[var(--radius-control)] border border-[var(--border-default)] bg-[var(--bg-subtle)] p-4">
                <dt className="text-[12px] font-medium text-[var(--text-secondary)]">
                  {t.phase0.checkedAtLabel}
                </dt>
                <dd
                  data-testid="checked-at-value"
                  className="mt-1 text-[20px] font-semibold text-[var(--text-primary)] tabular-nums"
                >
                  {formatDateDdMmYyyy(health.checked_at)}
                </dd>
              </div>

              <div className="rounded-[var(--radius-control)] border border-[var(--border-default)] bg-[var(--bg-subtle)] p-4">
                <dt className="text-[12px] font-medium text-[var(--text-secondary)]">
                  {t.phase0.sampleAmountLabel}
                </dt>
                <dd className="mt-1 text-[16px] font-medium text-[var(--text-primary)] tabular-nums">
                  {formatKzt(1500000)}
                </dd>
              </div>

              <div className="rounded-[var(--radius-control)] border border-[var(--border-default)] bg-[var(--bg-subtle)] p-4">
                <dt className="text-[12px] font-medium text-[var(--text-secondary)]">
                  {t.phase0.sampleDateLabel}
                </dt>
                <dd className="mt-1 text-[16px] font-medium text-[var(--text-primary)] tabular-nums">
                  {formatDateDdMmYyyy("2026-11-20T00:00:00Z")}
                </dd>
              </div>
            </dl>

            <ul className="divide-y divide-[var(--border-default)] rounded-[var(--radius-control)] border border-[var(--border-default)]">
              {dependencyRows.map((row) => (
                <li
                  key={row.key}
                  data-testid={`dep-${row.key}`}
                  className="flex items-center justify-between gap-4 px-4 py-3 text-[14px]"
                >
                  <span className="font-medium text-[var(--text-primary)]">{row.label}</span>
                  <div className="flex items-center gap-3 shrink-0">
                    {row.latencyMs !== null && row.latencyMs > 0 ? (
                      <span className="text-[12px] text-[var(--text-muted)] tabular-nums">
                        {t.phase0.latencyMs.replace("{ms}", row.latencyMs.toFixed(1))}
                      </span>
                    ) : null}
                    <span
                      className={`inline-flex items-center rounded-[var(--radius-chip)] border px-2.5 py-0.5 text-[12px] font-medium ${
                        row.ok
                          ? "bg-[var(--status-success-bg)] border-[var(--status-success-border)] text-[var(--status-success-text)]"
                          : "bg-[var(--status-danger-bg)] border-[var(--status-danger-border)] text-[var(--status-danger-text)]"
                      }`}
                    >
                      {row.ok ? t.phase0.serviceUp : t.phase0.serviceDown}
                    </span>
                  </div>
                </li>
              ))}
            </ul>

            <div className="pt-2">
              <Button
                type="button"
                variant="primary"
                data-testid="refresh-health-btn"
                onClick={handleRefresh}
                disabled={isChecking}
                className="w-full sm:w-auto"
              >
                <RefreshCw size={20} aria-hidden="true" />
                <span>{isChecking ? t.phase0.checking : t.phase0.refreshAction}</span>
              </Button>
            </div>
          </section>
        </div>
      </main>
    </div>
  );
}
