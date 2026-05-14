import { NextRequest, NextResponse } from "next/server";
import { adminLogin } from "@/lib/backend";
import { COOKIE_NAME } from "@/lib/auth";
import type { AdminTokenOut } from "@/types/api";

export async function POST(req: NextRequest) {
  try {
    const body = await req.json();
    const { email, password } = body as { email: string; password: string };

    if (!email || !password) {
      return NextResponse.json({ error: "Email и пароль обязательны" }, { status: 400 });
    }

    const data: AdminTokenOut = await adminLogin(email, password);

    const response = NextResponse.json({ ok: true });
    response.cookies.set(COOKIE_NAME, data.access_token, {
      httpOnly: true,
      secure: process.env.NODE_ENV === "production",
      sameSite: "lax",
      maxAge: data.expires_in,
      path: "/",
    });

    return response;
  } catch (err) {
    const error = err as { status?: number; message?: string };
    if (error.status === 401) {
      return NextResponse.json({ error: "Неверный email или пароль" }, { status: 401 });
    }
    console.error("Login error:", error);
    return NextResponse.json({ error: "Ошибка сервера" }, { status: 500 });
  }
}
