import { NextRequest, NextResponse } from "next/server";
import { getToken } from "@/lib/auth";
import { fetchGenerations } from "@/lib/backend";

export async function GET(req: NextRequest) {
  const token = await getToken();
  if (!token) return NextResponse.json({ error: "Unauthorized" }, { status: 401 });

  const sp = req.nextUrl.searchParams;
  const limit = Number(sp.get("limit") ?? 50);
  const offset = Number(sp.get("offset") ?? 0);
  const status = sp.get("status") ?? undefined;

  try {
    const data = await fetchGenerations(token, { limit, offset, status });
    return NextResponse.json(data);
  } catch {
    return NextResponse.json({ error: "backend error" }, { status: 502 });
  }
}
