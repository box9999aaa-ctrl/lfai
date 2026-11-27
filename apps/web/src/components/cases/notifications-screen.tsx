"use client";

import Link from "next/link";
import * as React from "react";
import { AppShell, useApp } from "@/components/app/app-shell";
import { Button } from "@/components/ui/button";
import { api, type NotificationItem } from "@/lib/api";
import { formatDateTime } from "@/lib/format";

export function NotificationsScreen() {
  return (
    <AppShell mode="private">
      <NotificationsContent />
    </AppShell>
  );
}

function NotificationsContent() {
  const { t } = useApp();
  const n = t.notifications;
  const [items, setItems] = React.useState<NotificationItem[] | null>(null);
  const [failed, setFailed] = React.useState(false);

  const load = React.useCallback(() => {
    setFailed(false);
    api
      .notifications()
      .then(setItems)
      .catch(() => setFailed(true));
  }, []);

  React.useEffect(load, [load]);

  async function markRead(id: string) {
    try {
      await api.markRead(id);
      setItems((prev) => prev?.map((i) => (i.id === id ? { ...i, read: true } : i)) ?? prev);
    } catch {
      setFailed(true);
    }
  }

  return (
    <>
      <div className="space-y-2">
        <h1 className="text-[28px] font-semibold text-[var(--text-primary)] sm:text-[36px]">
          {n.title}
        </h1>
        <p className="text-[16px] text-[var(--text-secondary)]">{n.intro}</p>
      </div>

      {failed ? (
        <p role="alert" className="text-[14px] font-medium text-[var(--status-danger-text)]">
          {n.loadFailed}
        </p>
      ) : items === null ? (
        <p role="status" className="text-[14px] text-[var(--text-muted)]">
          {t.auth.loading}
        </p>
      ) : items.length === 0 ? (
        <p
          data-testid="notifications-empty"
          className="rounded-[var(--radius-card)] border border-[var(--border-default)] bg-[var(--bg-surface)] p-6 text-[16px] text-[var(--text-secondary)]"
        >
          {n.empty}
        </p>
      ) : (
        <ul className="space-y-3" data-testid="notifications-list">
          {items.map((item) => (
            <li
              key={item.id}
              data-testid="notification"
              data-read={item.read}
              className={`flex flex-wrap items-center justify-between gap-3 rounded-[var(--radius-card)] border bg-[var(--bg-surface)] p-4 ${
                item.read
                  ? "border-[var(--border-default)]"
                  : "border-[var(--brass)] shadow-[var(--shadow-raised)]"
              }`}
            >
              <div className="space-y-0.5">
                <p
                  className={`text-[14px] text-[var(--text-primary)] ${item.read ? "" : "font-semibold"}`}
                >
                  {(n.kinds as Record<string, string>)[item.kind] ?? item.kind}
                </p>
                <p className="text-[12px] text-[var(--text-muted)]">
                  {formatDateTime(item.created_at)}
                </p>
              </div>
              <div className="flex flex-wrap items-center gap-3">
                <Link
                  href={`/cases/${item.case_id}`}
                  className="text-[14px] font-medium text-[var(--text-primary)] underline underline-offset-4"
                >
                  {n.openCase}
                </Link>
                {item.read ? (
                  <span className="text-[12px] text-[var(--text-muted)]">{n.read}</span>
                ) : (
                  <Button
                    type="button"
                    variant="secondary"
                    className="px-3 py-1.5"
                    data-testid="mark-read"
                    onClick={() => markRead(item.id)}
                  >
                    {n.markRead}
                  </Button>
                )}
              </div>
            </li>
          ))}
        </ul>
      )}
    </>
  );
}
