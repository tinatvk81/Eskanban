import { NextResponse } from "next/server";
import { apiFetch } from "@/lib/api";
import { isSameOrigin, originHeadersFrom } from "@/lib/origin";
import { getSessionToken } from "@/lib/session";

export const dynamic = "force-dynamic";

const backendPath = "/api/v1/listings/agency-neighborhood-exclusions";

export async function GET() {
  const token = await getSessionToken();

  if (!token) {
    return NextResponse.json(
      { error: { code: "not_authenticated", message: "login required" } },
      { status: 401, headers: { "Cache-Control": "no-store" } },
    );
  }

  const result = await apiFetch<unknown>(backendPath, { token });

  if (!result.ok) {
    return NextResponse.json(
      { error: result.error },
      { status: result.status, headers: { "Cache-Control": "no-store" } },
    );
  }

  return NextResponse.json(result.data, {
    headers: { "Cache-Control": "no-store" },
  });
}

export async function PUT(request: Request) {
  if (!isSameOrigin(originHeadersFrom(request))) {
    return NextResponse.json(
      { error: { code: "forbidden", message: "bad origin" } },
      { status: 403 },
    );
  }

  const token = await getSessionToken();

  if (!token) {
    return NextResponse.json(
      { error: { code: "not_authenticated", message: "login required" } },
      { status: 401 },
    );
  }

  let body: unknown;

  try {
    body = await request.json();
  } catch {
    return NextResponse.json(
      { error: { code: "invalid_input", message: "invalid JSON" } },
      { status: 400 },
    );
  }

  const result = await apiFetch<unknown>(backendPath, {
    method: "PUT",
    token,
    body,
  });

  if (!result.ok) {
    return NextResponse.json(
      { error: result.error },
      { status: result.status },
    );
  }

  return NextResponse.json(result.data, { status: result.status });
}
