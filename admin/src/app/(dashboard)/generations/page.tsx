import { requireAuth } from "@/lib/auth";
import { fetchGenerations, ApiError } from "@/lib/backend";
import { redirect } from "next/navigation";
import { GenerationsTable } from "./generations-table";

interface SearchParams {
  status?: string;
  offset?: string;
}

export default async function GenerationsPage({
  searchParams,
}: {
  searchParams: Promise<SearchParams>;
}) {
  const token = await requireAuth();
  const sp = await searchParams;
  const status = sp.status ?? "";
  const offset = Number(sp.offset ?? 0);
  const limit = 50;

  let generations;
  try {
    generations = await fetchGenerations(token, {
      limit,
      offset,
      status: status || undefined,
    });
  } catch (err) {
    if (err instanceof ApiError && err.status === 401) redirect("/login");
    throw err;
  }

  return (
    <div className="space-y-4">
      <h1 className="text-xl font-semibold">Генерации</h1>
      <GenerationsTable
        initialData={generations}
        initialStatus={status}
        initialOffset={offset}
        limit={limit}
      />
    </div>
  );
}
