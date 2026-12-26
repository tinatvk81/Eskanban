import { NextResponse } from "next/server";
import { apiFetch } from "@/lib/api";
import { getSessionToken } from "@/lib/session";

export const dynamic = "force-dynamic";

export async function GET(
  _request: Request,
  { params }: { params: Promise<{ id: string }> },
) {
  const token = await getSessionToken();
  if (!token) {
    return NextResponse.json(
      { error: { code: "not_authenticated", message: "not signed in" } },
      { status: 401 },
    );
  }
  const { id } = await params;
  const result = await apiFetch<unknown>(`/api/v1/listings/collected/${id}/note`, { token });
  if (!result.ok) return NextResponse.json({ error: result.error }, { status: result.status });
  return NextResponse.json(result.data, { status: result.status });
}

export async function PUT(
  request: Request,
  { params }: { params: Promise<{ id: string }> },
) {
  const token = await getSessionToken();
  if (!token) {
    return NextResponse.json(
      { error: { code: "not_authenticated", message: "not signed in" } },
      { status: 401 },
    );
  }
  const { id } = await params;
  const body = await request.json();
  const result = await apiFetch<unknown>(`/api/v1/listings/collected/${id}/note`, {
    token,
    method: "PUT",
    body,
  });
  if (!result.ok) return NextResponse.json({ error: result.error }, { status: result.status });
  return NextResponse.json(result.data, { status: result.status });
}
