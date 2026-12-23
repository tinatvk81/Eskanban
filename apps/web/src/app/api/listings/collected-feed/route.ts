import { NextResponse } from "next/server";
import { apiFetch } from "@/lib/api";
import { getSessionToken } from "@/lib/session";

export const dynamic = "force-dynamic";

export async function GET(request: Request) {
  const token = await getSessionToken();
  if (!token) {
    return NextResponse.json(
      { error: { code: "not_authenticated", message: "not signed in" } },
      { status: 401 },
    );
  }

  const url = new URL(request.url);
  const page = url.searchParams.get("page");
  const pageSize = url.searchParams.get("page_size");
  const source = url.searchParams.get("source");

  const params = new URLSearchParams();
  params.set("page", page && /^[1-9]\d*$/.test(page) ? page : "1");
  params.set("page_size", pageSize && ["10", "20"].includes(pageSize) ? pageSize : "10");
  if (source) params.set("source", source);

  const result = await apiFetch<unknown>(
    `/api/v1/listings/collected?${params.toString()}`,
    { token },
  );
  if (!result.ok) return NextResponse.json({ error: result.error }, { status: result.status });
  return NextResponse.json(result.data, { status: result.status });
}