"use client";

import { getMessages, type Locale } from "@lfai/i18n";
import { Bell, LogOut } from "lucide-react";
import Link from "next/link";
import * as React from "react";
import { Button } from "@/components/ui/button";
import { NOTIFICATIONS_CHANGED, api } from "@/lib/api";
import { fill } from "@/lib/format";

interface AppNavProps {
  locale: Locale;
  email: string;
  roleLabel: string;
  pathname: string;
  onSignOut: () => void;
}

const POLL_MS = 60_000;

export function AppNav({ locale, email, roleLabel, pathname, onSignOut }: AppNavProps) {
  const t = getMessages(locale);
  const [unread, setUnread] = React.useState(0);

  React.useEffect(() => {
    let cancelled = false;
    const load = () => {
      api
        .notifications(true)
        .then((items) => {
          if (!cancelled) setUnread(items.length);
        })
        .catch(() => undefined);
    };
    load();
    const timer = window.setInterval(load, POLL_MS);
    window.addEventListener(NOTIFICATIONS_CHANGED, load);
    return () => {
      cancelled = true;
      window.clearInterval(timer);
      window.removeEventListener(NOTIFICATIONS_CHANGED, load);
    };
  }, [pathname]);

  const link = (href: string, active: boolean) =>
    `inline-flex min-h-[44px] items-center border-b-2 px-1 text-[14px] font-medium transition-[border-color,color] duration-[var(--duration-fast)] ${
      active
        ? "border-[var(--brass)] text-[var(--text-primary)]"
        : "border-transparent text-[var(--text-secondary)] hover:text-[var(--text-primary)]"
    }`;

  return (
    <nav
      aria-label={t.nav.landmark}
      className="border-b border-[var(--border-default)] bg-[var(--bg-surface)]"
    >
      <div className="mx-auto flex w-full max-w-[720px] flex-wrap items-center justify-between gap-x-4 gap-y-1 px-4 sm:px-6">
        <div className="flex items-center gap-5">
          <Link href="/cases" className={link("/cases", pathname.startsWith("/cases"))} data-testid="nav-cases">
            {t.nav.cases}
          </Link>
          <Link
            href="/notifications"
            className={`${link("/notifications", pathname.startsWith("/notifications"))} gap-1.5`}
            data-testid="nav-notifications"
          >
            <Bell size={20} aria-hidden="true" />
            <span>{t.nav.notifications}</span>
            {unread > 0 ? (
              <span
                data-testid="unread-count"
                aria-label={fill(t.nav.unread, { count: unread })}
                className="rounded-full bg-[var(--accent)] px-1.5 text-[12px] font-semibold text-[var(--accent-foreground)]"
              >
                {unread}
              </span>
            ) : null}
          </Link>
          <Link href="/calculator" className={link("/calculator", false)}>
            {t.nav.calculator}
          </Link>
        </div>
        <div className="flex items-center gap-3">
          <p className="min-w-0 truncate text-[12px] text-[var(--text-muted)]" data-testid="who">
            {email} · {roleLabel}
          </p>
          <Button type="button" variant="secondary" onClick={onSignOut} data-testid="logout" className="px-3 py-1.5">
            <LogOut size={20} aria-hidden="true" />
            {t.auth.logout}
          </Button>
        </div>
      </div>
    </nav>
  );
}
