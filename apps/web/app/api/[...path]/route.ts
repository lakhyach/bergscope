import type { NextRequest } from "next/server";

export const runtime = "nodejs";
export const dynamic = "force-dynamic";
export const maxDuration = 60;

async function forward(request: NextRequest, context: { params: Promise<{ path: string[] }> }) {
  const segments = (await context.params).path;
  if (segments.some((segment) => segment === "." || segment === ".." || !/^[\w.-]+$/.test(segment))) {
    return new Response("Invalid API route", { status: 400 });
  }
  const origin = process.env.ENGINE_URL ?? "http://127.0.0.1:8000";
  const destination = new URL("/api/" + segments.map(encodeURIComponent).join("/"), origin);
  destination.search = request.nextUrl.search;
  const headers = new Headers();
  for (const key of ["accept", "authorization", "content-type", "cookie", "origin", "idempotency-key",
    "x-bergscope-analysis-options", "stripe-signature",
    "paddle-signature", "x-signature", "webhook-id", "webhook-signature", "webhook-timestamp", "x-forwarded-for"]) {
    const value = request.headers.get(key);
    if (value) headers.set(key, value);
  }
  const options: RequestInit & { duplex?: "half" } = { method: request.method, headers, redirect: "manual",
    cache: "no-store", signal: request.signal };
  if (request.body) {
    options.body = request.body;
    options.duplex = "half";
  }
  try {
    const response = await fetch(destination, options);
    const outgoing = new Headers(response.headers);
    outgoing.delete("content-encoding");
    outgoing.delete("content-length");
    outgoing.delete("connection");
    outgoing.delete("set-cookie");
    for (const cookie of response.headers.getSetCookie()) outgoing.append("set-cookie", cookie);
    return new Response(response.body, { status: response.status, headers: outgoing });
  } catch {
    return Response.json({ detail: "The verification service is starting or temporarily unavailable." }, { status: 503 });
  }
}

export { forward as GET, forward as POST, forward as PUT, forward as DELETE, forward as PATCH };
