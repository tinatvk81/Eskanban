import { NextResponse } from "next/server";
import { apiFetch } from "@/lib/api";
import { isSameOrigin, originHeadersFrom } from "@/lib/origin";
import { getSessionToken } from "@/lib/session";

export const dynamic = "force-dynamic";

const fail = (status: number, code: string, message: string) =>
  NextResponse.json({ error: { code, message } }, { status });

const UUID_RE =
  /^[0-9a-f]{8}-[0-9a-f]{4}-[1-8][0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$/i;

export async function POST(
  request: Request,
  { params }: { params: Promise<{ id: string }> },
) {
  if (!isSameOrigin(originHeadersFrom(request))) {
    return fail(403, "forbidden", "bad origin");
  }

  const { id } = await params;
  if (!UUID_RE.test(id)) return fail(400, "invalid_input", "invalid listing id");

  let body: unknown = undefined;
  const text = await request.text();
  if (text) {
    try {
      body = JSON.parse(text);
    } catch {
      return fail(400, "invalid_input", "invalid JSON");
    }
  }

  const token = await getSessionToken();
  if (!token) return fail(401, "not_authenticated", "not signed in");

  const result = await apiFetch<unknown>(
    `/api/v1/listings/collected/${id}/add-to-property`,
    { method: "POST", token, body },
  );

  if (!result.ok) {
    return NextResponse.json({ error: result.error }, { status: result.status });
  }
  return NextResponse.json(result.data, { status: result.status });
}
