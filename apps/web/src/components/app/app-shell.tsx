"use client";

import { getMessages, type Locale, type Messages } from "@lfai/i18n";
import { usePathname, useRouter } from "next/navigation";
import * as React from "react";
import { SiteHeader } from "@/components/site-header";
import { api, hasAccessToken, logout, refreshSession, type Me } from "@/lib/api";
import { usePreferences } from "@/lib/use-preferences";
import { AppNav } from "./app-nav";

interface AppContextValue {
  me: Me;
  locale: Locale;
  t: Messages;
  signOut: () => Promise<void>;
}

const AppContext = React.createContext<AppContextValue | null>(null);

export function useApp(): AppContextValue {
  const value = React.useContext(AppContext);
  if (!value) throw new Error("useApp must be used inside a private AppShell");
  return value;
}

type SessionState = { kind: "loading" } | { kind: "anonymous" } | { kind: "ready"; me: Me };

interface AppShellProps {
  /** "private" pages send an anonymous visitor to /login; "login" sends a signed-in one away. */
  mode: "private" | "login";
  children: React.ReactNode | ((ctx: { locale: Locale; t: Messages }) => React.ReactNode);
}

export function AppShell({ mode, children }: AppShellProps) {
  const { locale, setLocale, theme, setTheme } = usePreferences();
  const t = getMessages(locale);
  const router = useRouter();
  const pathname = usePathname();
  const [session, setSession] = React.useState<SessionState>({ kind: "loading" });

  React.useEffect(() => {
    let cancelled = false;
    (async () => {
      try {
        if (!hasAccessToken() && !(await refreshSession())) throw new Error("anonymous");
        const me = await api.me();
        if (!cancelled) setSession({ kind: "ready", me });
      } catch {
        if (!cancelled) setSession({ kind: "anonymous" });
      }
    })();
    return () => {
      cancelled = true;
    };
  }, []);

  React.useEffect(() => {
    if (mode === "private" && session.kind === "anonymous") router.replace("/login");
    if (mode === "login" && session.kind === "ready") router.replace("/cases");
  }, [mode, session.kind, router]);

  const signOut = React.useCallback(async () => {
    await logout();
    setSession({ kind: "anonymous" });
    router.replace("/login");
  }, [router]);

  const me = session.kind === "ready" ? session.me : null;
  const ctx = me ? { me, locale, t, signOut } : null;

  let body: React.ReactNode;
  if (mode === "login") {
    body = session.kind === "loading" ? <Loading label={t.auth.loading} /> : renderChildren(children, locale, t);
  } else if (ctx) {
    body = <AppContext.Provider value={ctx}>{renderChildren(children, locale, t)}</AppContext.Provider>;
  } else {
    body = <Loading label={t.auth.loading} />;
  }

  return (
    <div className="flex min-h-screen flex-col">
      <SiteHeader
        locale={locale}
        onLocaleChange={setLocale}
        theme={theme}
        onThemeChange={setTheme}
      />
      {me ? (
        <AppNav
          locale={locale}
          email={me.email}
          roleLabel={t.roles[me.role]}
          pathname={pathname}
          onSignOut={signOut}
        />
      ) : null}
      <main className="mx-auto w-full max-w-[720px] flex-1 space-y-6 px-4 py-8 sm:px-6">{body}</main>
    </div>
  );
}

function renderChildren(
  children: AppShellProps["children"],
  locale: Locale,
  t: Messages,
): React.ReactNode {
  return typeof children === "function" ? children({ locale, t }) : children;
}

function Loading({ label }: { label: string }) {
  return (
    <p role="status" className="text-[14px] text-[var(--text-muted)]">
      {label}
    </p>
  );
}
