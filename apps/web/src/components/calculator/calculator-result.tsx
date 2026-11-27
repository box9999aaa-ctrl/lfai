import { formatDateDdMmYyyy, getMessages, type Locale } from "@lfai/i18n";
import { AlertTriangle, CheckCircle2, Info, XCircle } from "lucide-react";
import * as React from "react";
import type { CalcResponse, LimitationResult } from "@/lib/calc-api";
import { fill, formatCalendarDays, formatPercent, formatTenge } from "@/lib/format";

interface CalculatorResultProps {
  locale: Locale;
  data: CalcResponse;
  headingRef: React.RefObject<HTMLHeadingElement | null>;
}

const CHIP_STYLES = {
  success:
    "bg-[var(--status-success-bg)] border-[var(--status-success-border)] text-[var(--status-success-text)]",
  warning:
    "bg-[var(--status-warning-bg)] border-[var(--status-warning-border)] text-[var(--status-warning-text)]",
  danger:
    "bg-[var(--status-danger-bg)] border-[var(--status-danger-border)] text-[var(--status-danger-text)]",
} as const;

function limitationView(
  locale: Locale,
  item: LimitationResult,
): { text: string; tone: keyof typeof CHIP_STYLES; Icon: typeof CheckCircle2 } {
  const t = getMessages(locale).calculator.result.limitation;
  const date = item.deadline ? formatDateDdMmYyyy(item.deadline) : "—";
  const days = formatCalendarDays(locale, item.remaining_days ?? 0);

  switch (item.status) {
    case "paid":
      return { text: t.paid, tone: "success", Icon: CheckCircle2 };
    case "expired":
      return { text: fill(t.expired, { date }), tone: "danger", Icon: XCircle };
    case "critical":
      return { text: fill(t.critical, { date, days }), tone: "warning", Icon: AlertTriangle };
    default:
      return { text: fill(t.ok, { date, days }), tone: "success", Icon: CheckCircle2 };
  }
}

export function CalculatorResult({ locale, data, headingRef }: CalculatorResultProps) {
  const t = getMessages(locale).calculator.result;
  const { result } = data;
  const penalty = result.penalty;
  const limitation = result.earliest_limitation ?? result.limitation[0] ?? null;
  const limitationInfo = limitation ? limitationView(locale, limitation) : null;
  const segments = penalty?.by_obligation.flatMap((row) => row.segments) ?? [];
  const showOverpayment = Number(result.overpayment) > 0;

  return (
    <section
      aria-labelledby="calc-result-heading"
      data-testid="calc-result"
      className="space-y-6 rounded-[var(--radius-card)] border border-[var(--border-default)] bg-[var(--bg-surface)] p-4 shadow-[var(--shadow-raised)] sm:p-6"
    >
      <div className="space-y-1">
        <h2
          id="calc-result-heading"
          ref={headingRef}
          tabIndex={-1}
          className="text-[20px] font-semibold text-[var(--text-primary)] outline-none"
        >
          {t.heading}
        </h2>
        <p className="text-[14px] text-[var(--text-secondary)] tabular-nums">
          {fill(t.asOf, { date: formatDateDdMmYyyy(result.as_of) })}
        </p>
      </div>

      <div className="double-frame bg-[var(--bg-surface)] px-4 py-5 text-center">
        <p className="text-[12px] font-semibold uppercase tracking-[0.08em] text-[var(--brass-text)]">
          {t.claimTotal}
        </p>
        <p
          data-testid="result-claim-total"
          className="font-display mt-2 text-[28px] font-bold leading-[1.2] text-[var(--brass-text)] tabular-nums sm:text-[36px]"
        >
          {formatTenge(result.claim_amount)}
        </p>
      </div>

      <dl className="divide-y divide-[var(--border-default)] rounded-[var(--radius-control)] border border-[var(--border-default)] text-[16px]">
        <Row label={t.principalOutstanding} testId="result-principal">
          {formatTenge(result.principal_outstanding)}
        </Row>
        {Number(result.paid_total) > 0 ? (
          <Row label={t.paidTotal} testId="result-paid">
            {formatTenge(result.paid_total)}
          </Row>
        ) : null}
        {showOverpayment ? (
          <Row label={t.overpayment} testId="result-overpayment">
            {formatTenge(result.overpayment)}
          </Row>
        ) : null}
        <Row label={t.penalty} testId="result-penalty">
          {penalty ? formatTenge(penalty.total) : "—"}
        </Row>
        <Row label={t.duty} testId="result-duty">
          <span className="block">{formatTenge(result.duty.amount)}</span>
          <span className="block text-[12px] font-normal text-[var(--text-muted)]">
            {fill(t.dutyRate, { rate: formatPercent(result.duty.rate_percent) })}
          </span>
        </Row>
      </dl>

      {!penalty ? <p className="text-[14px] text-[var(--text-secondary)]">{t.penaltyNone}</p> : null}
      {penalty?.cap_applied ? (
        <p data-testid="result-cap-note" className="text-[14px] text-[var(--text-secondary)]">
          {fill(t.penaltyCapApplied, { amount: formatTenge(penalty.uncapped_total) })}
        </p>
      ) : null}

      {limitationInfo ? (
        <div className="space-y-2">
          <h3 className="text-[14px] font-medium text-[var(--text-secondary)]">
            {t.limitationHeading}
          </h3>
          <p
            data-testid="result-limitation"
            data-status={limitation?.status}
            className={`inline-flex items-start gap-2 rounded-[var(--radius-control)] border px-3 py-2 text-[14px] font-medium tabular-nums ${CHIP_STYLES[limitationInfo.tone]}`}
          >
            <limitationInfo.Icon size={20} className="mt-px shrink-0" aria-hidden="true" />
            <span>{limitationInfo.text}</span>
          </p>
        </div>
      ) : null}

      {result.warnings.length > 0 ? (
        <div className="space-y-2" data-testid="result-warnings">
          <h3 className="text-[14px] font-medium text-[var(--text-secondary)]">
            {t.warningsHeading}
          </h3>
          <ul className="space-y-2">
            {result.warnings.map((warning) => (
              <li
                key={`${warning.code}-${warning.message}`}
                className={`flex items-start gap-2 rounded-[var(--radius-control)] border px-3 py-2 text-[14px] ${CHIP_STYLES.warning}`}
              >
                <AlertTriangle size={20} className="mt-px shrink-0" aria-hidden="true" />
                <span>{warning.message}</span>
              </li>
            ))}
          </ul>
        </div>
      ) : null}

      <details className="group rounded-[var(--radius-control)] border border-[var(--border-default)]">
        <summary
          data-testid="how-calculated"
          className="min-h-[44px] cursor-pointer list-none px-4 py-3 text-[14px] font-medium text-[var(--text-primary)]"
        >
          {t.howHeading}
        </summary>
        <div className="space-y-4 border-t border-[var(--border-default)] px-4 py-4">
          {segments.length > 0 ? (
            <div
              role="region"
              aria-label={t.tableCaption}
              tabIndex={0}
              className="overflow-x-auto rounded-[var(--radius-control)]"
            >
              <table className="w-full min-w-[480px] border-collapse text-left text-[14px] tabular-nums">
                <caption className="pb-2 text-left text-[12px] text-[var(--text-muted)]">
                  {t.tableCaption}
                </caption>
                <thead>
                  <tr className="border-b border-[var(--border-default)] text-[12px] text-[var(--text-secondary)]">
                    <th scope="col" className="py-2 pr-3 font-medium">
                      {t.periodColumn}
                    </th>
                    <th scope="col" className="py-2 pr-3 text-right font-medium">
                      {t.daysColumn}
                    </th>
                    <th scope="col" className="py-2 pr-3 text-right font-medium">
                      {t.balanceColumn}
                    </th>
                    <th scope="col" className="py-2 text-right font-medium">
                      {t.amountColumn}
                    </th>
                  </tr>
                </thead>
                <tbody>
                  {segments.map((segment) => (
                    <tr
                      key={`${segment.start}-${segment.end}`}
                      className="border-b border-[var(--border-default)] last:border-b-0"
                    >
                      <td className="py-2 pr-3">
                        {formatDateDdMmYyyy(segment.start)}
                        {" – "}
                        {formatDateDdMmYyyy(segment.end)}
                      </td>
                      <td className="py-2 pr-3 text-right">{segment.days}</td>
                      <td className="py-2 pr-3 text-right">{formatTenge(segment.balance)}</td>
                      <td className="py-2 text-right">{formatTenge(segment.amount)}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          ) : null}

          <ul className="space-y-2 text-[14px] text-[var(--text-secondary)] tabular-nums">
            {Object.entries(result.formulas).map(([key, formula]) => (
              <li key={key} className="whitespace-pre-wrap break-words">
                {formula}
              </li>
            ))}
          </ul>
        </div>
      </details>

      <div
        data-testid="calc-disclaimer"
        className="flex items-start gap-2 rounded-[var(--radius-control)] border border-[var(--border-default)] bg-[var(--bg-subtle)] px-3 py-3 text-[14px] text-[var(--text-secondary)]"
      >
        <Info size={20} className="mt-px shrink-0" aria-hidden="true" />
        <p>
          <span className="font-medium text-[var(--text-primary)]">{t.disclaimerHeading}. </span>
          {data.disclaimer}
        </p>
      </div>
    </section>
  );
}

function Row({
  label,
  testId,
  children,
}: {
  label: string;
  testId: string;
  children: React.ReactNode;
}) {
  return (
    <div className="flex items-start justify-between gap-4 px-4 py-3">
      <dt className="text-[14px] text-[var(--text-secondary)]">{label}</dt>
      <dd
        data-testid={testId}
        className="text-right font-medium text-[var(--text-primary)] tabular-nums"
      >
        {children}
      </dd>
    </div>
  );
}
