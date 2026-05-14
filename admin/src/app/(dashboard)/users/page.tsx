import { requireAuth } from "@/lib/auth";
import { fetchUsers } from "@/lib/backend";
import { ApiError } from "@/lib/backend";
import { redirect } from "next/navigation";
import { UsersTable } from "./users-table";

interface SearchParams {
  q?: string;
  offset?: string;
}

export default async function UsersPage({
  searchParams,
}: {
  searchParams: Promise<SearchParams>;
}) {
  const token = await requireAuth();
  const sp = await searchParams;
  const q = sp.q ?? "";
  const offset = Number(sp.offset ?? 0);
  const limit = 50;

  let users;
  try {
    users = await fetchUsers(token, { limit, offset, q: q || undefined });
  } catch (err) {
    if (err instanceof ApiError && err.status === 401) redirect("/login");
    throw err;
  }

  return (
    <div className="space-y-4">
      <h1 className="text-xl font-semibold">Пользователи</h1>
      <UsersTable
        initialData={users}
        initialQ={q}
        initialOffset={offset}
        limit={limit}
      />
    </div>
  );
}
