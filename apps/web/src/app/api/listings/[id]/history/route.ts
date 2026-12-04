import { NextResponse } from "next/server";
import { apiFetch } from "@/lib/api";
import { getSessionToken } from "@/lib/session";

export const dynamic = "force-dynamic";

const UUID_RE =
  /^[0-9a-f]{8}-[0-9a-f]{4}-[1-8][0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$/i;

export async function GET(
  _request: Request,
  { params }: { params: Promise<{ id: string }> },
) {
  const { id } = await params;
  if (!UUID_RE.test(id)) {
    return NextResponse.json(
      { error: { code: "invalid_input", message: "invalid listing id" } },
      { status: 400, headers: { "Cache-Control": "no-store" } },
    );
  }
  const token = await getSessionToken();
  if (!token) {
    return NextResponse.json(
      { error: { code: "not_authenticated", message: "not signed in" } },
      { status: 401, headers: { "Cache-Control": "no-store" } },
    );
  }
  const result = await apiFetch<unknown>(`/api/v1/listings/${id}/history`, { token });
  if (!result.ok) {
    return NextResponse.json(
      { error: result.error },
      { status: result.status, headers: { "Cache-Control": "no-store" } },
    );
  }
  return NextResponse.json(result.data, {
    status: result.status,
    headers: { "Cache-Control": "no-store" },
  });
}
