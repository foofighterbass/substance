import { cookies } from "next/headers";
import { redirect } from "next/navigation";

const COOKIE_NAME = "admin_token";

export async function getToken(): Promise<string | null> {
  const cookieStore = await cookies();
  return cookieStore.get(COOKIE_NAME)?.value ?? null;
}

export async function requireAuth(): Promise<string> {
  const token = await getToken();
  if (!token) {
    redirect("/login");
  }
  return token;
}

export { COOKIE_NAME };
