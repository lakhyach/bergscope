import { NextResponse } from "next/server";

export const dynamic = "force-dynamic";

export async function GET() {
  try {
    const response = await fetch(new URL("/health", process.env.ENGINE_URL ?? "http://127.0.0.1:8000"), {
      cache: "no-store",
      signal: AbortSignal.timeout(3000),
    });
    if (!response.ok) return NextResponse.json({ status: "degraded" }, { status: 503 });
    const result: unknown = await response.json();
    if (typeof result !== "object" || result === null || !("status" in result) || result.status !== "ready") {
      return NextResponse.json({ status: "degraded" }, { status: 503 });
    }
    return NextResponse.json({ status: "ready" }, { headers: { "Cache-Control": "no-store" } });
  } catch {
    return NextResponse.json({ status: "degraded" }, { status: 503 });
  }
}
