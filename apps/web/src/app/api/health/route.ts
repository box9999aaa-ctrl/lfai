import { NextResponse } from "next/server";

export const dynamic = "force-dynamic";

export async function GET() {
  const apiBase =
    process.env.API_INTERNAL_URL ??
    process.env.NEXT_PUBLIC_API_URL ??
    "http://127.0.0.1:8000";

  try {
    const res = await fetch(`${apiBase.replace(/\/$/, "")}/api/v1/health`, {
      cache: "no-store",
      signal: AbortSignal.timeout(4000),
    });

    const data = await res.json();
    return NextResponse.json(
      {
        apiReachable: true,
        ...data,
      },
      { status: 200 },
    );
  } catch {
    return NextResponse.json(
      {
        apiReachable: false,
        status: "unreachable",
        schema_version: null,
        checked_at: new Date().toISOString(),
        dependencies: {
          postgres: { ok: false, latency_ms: 0, detail: "API unreachable" },
          redis: { ok: false, latency_ms: 0, detail: "API unreachable" },
          s3: { ok: false, latency_ms: 0, detail: "API unreachable" },
        },
      },
      { status: 200 },
    );
  }
}
