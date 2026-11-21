import { Phase0Shell, type HealthPayload } from "@/components/phase0-shell";

export const dynamic = "force-dynamic";

async function loadInitialHealth(): Promise<HealthPayload> {
  const apiBase =
    process.env.API_INTERNAL_URL ??
    process.env.NEXT_PUBLIC_API_URL ??
    "http://127.0.0.1:8000";

  try {
    const res = await fetch(`${apiBase.replace(/\/$/, "")}/api/v1/health`, {
      cache: "no-store",
      signal: AbortSignal.timeout(2500),
    });
    const data = await res.json();
    return {
      apiReachable: true,
      ...data,
    };
  } catch {
    return {
      apiReachable: false,
      status: "unreachable",
      schema_version: null,
      checked_at: new Date().toISOString(),
      dependencies: {
        postgres: { ok: false, latency_ms: 0, detail: "API unreachable" },
        redis: { ok: false, latency_ms: 0, detail: "API unreachable" },
        s3: { ok: false, latency_ms: 0, detail: "API unreachable" },
      },
    };
  }
}

export default async function HomePage() {
  const initialHealth = await loadInitialHealth();
  return <Phase0Shell initialHealth={initialHealth} />;
}
