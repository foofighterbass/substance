import type {
  AdminStatsOut,
  AdminUserListItem,
  AdminGenerationItem,
} from "@/types/api";

const BACKEND_URL =
  process.env.BACKEND_URL ??
  process.env.NEXT_PUBLIC_BACKEND_URL ??
  "http://localhost:8000";

export class ApiError extends Error {
  constructor(
    public status: number,
    message: string,
  ) {
    super(message);
    this.name = "ApiError";
  }
}

async function apiFetch<T>(path: string, token: string, init?: RequestInit): Promise<T> {
  const res = await fetch(`${BACKEND_URL}${path}`, {
    ...init,
    headers: {
      "Content-Type": "application/json",
      Authorization: `Bearer ${token}`,
      ...(init?.headers ?? {}),
    },
    cache: "no-store",
  });

  if (res.status === 401) {
    throw new ApiError(401, "unauthorized");
  }

  if (!res.ok) {
    const text = await res.text().catch(() => res.statusText);
    throw new ApiError(res.status, text);
  }

  return res.json() as Promise<T>;
}

export async function adminLogin(email: string, password: string) {
  const res = await fetch(`${BACKEND_URL}/admin/auth/login`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ email, password }),
  });

  if (!res.ok) {
    const data = await res.json().catch(() => ({}));
    throw new ApiError(
      res.status,
      (data as { detail?: string }).detail ?? "Ошибка входа",
    );
  }

  return res.json();
}

export function fetchStats(token: string): Promise<AdminStatsOut> {
  return apiFetch<AdminStatsOut>("/admin/stats", token);
}

export function fetchUsers(
  token: string,
  params: { limit?: number; offset?: number; q?: string },
): Promise<AdminUserListItem[]> {
  const sp = new URLSearchParams();
  if (params.limit !== undefined) sp.set("limit", String(params.limit));
  if (params.offset !== undefined) sp.set("offset", String(params.offset));
  if (params.q) sp.set("q", params.q);
  const qs = sp.toString() ? `?${sp.toString()}` : "";
  return apiFetch<AdminUserListItem[]>(`/admin/users${qs}`, token);
}

export function fetchUser(token: string, id: number): Promise<AdminUserListItem> {
  return apiFetch<AdminUserListItem>(`/admin/users/${id}`, token);
}

export function fetchGenerations(
  token: string,
  params: { limit?: number; offset?: number; status?: string },
): Promise<AdminGenerationItem[]> {
  const sp = new URLSearchParams();
  if (params.limit !== undefined) sp.set("limit", String(params.limit));
  if (params.offset !== undefined) sp.set("offset", String(params.offset));
  if (params.status) sp.set("status", params.status);
  const qs = sp.toString() ? `?${sp.toString()}` : "";
  return apiFetch<AdminGenerationItem[]>(`/admin/generations${qs}`, token);
}
