"use client";

import { useState, useCallback, useRef } from "react";
import { useRouter } from "next/navigation";
import {
  useReactTable,
  getCoreRowModel,
  flexRender,
  createColumnHelper,
} from "@tanstack/react-table";
import { useQuery } from "@tanstack/react-query";
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from "@/components/ui/table";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import type { AdminUserListItem } from "@/types/api";
import { formatDate } from "@/lib/utils";

const columnHelper = createColumnHelper<AdminUserListItem>();

const columns = [
  columnHelper.accessor("id", {
    header: "ID",
    cell: (info) => <span className="font-mono text-xs">{info.getValue()}</span>,
  }),
  columnHelper.accessor("telegram_id", {
    header: "Telegram ID",
    cell: (info) => <span className="font-mono text-xs">{info.getValue()}</span>,
  }),
  columnHelper.accessor("username", {
    header: "Username",
    cell: (info) => info.getValue() ? `@${info.getValue()}` : <span className="text-muted-foreground">—</span>,
  }),
  columnHelper.accessor("first_name", {
    header: "Имя",
    cell: (info) => info.getValue() ?? <span className="text-muted-foreground">—</span>,
  }),
  columnHelper.accessor("created_at", {
    header: "Регистрация",
    cell: (info) => formatDate(info.getValue()),
  }),
  columnHelper.accessor("consent_biometric_at", {
    header: "Согласие",
    cell: (info) =>
      info.getValue() ? (
        <span className="text-green-700 font-medium">Да</span>
      ) : (
        <span className="text-muted-foreground">Нет</span>
      ),
  }),
  columnHelper.accessor("generations_balance", {
    header: "Баланс",
    cell: (info) => info.getValue(),
  }),
];

async function fetchUsersClient(q: string, offset: number, limit: number) {
  const sp = new URLSearchParams();
  sp.set("limit", String(limit));
  sp.set("offset", String(offset));
  if (q) sp.set("q", q);
  const res = await fetch(`/api/admin-proxy/users?${sp.toString()}`);
  if (!res.ok) throw new Error("Ошибка загрузки");
  return res.json() as Promise<AdminUserListItem[]>;
}

interface UsersTableProps {
  initialData: AdminUserListItem[];
  initialQ: string;
  initialOffset: number;
  limit: number;
}

export function UsersTable({ initialData, initialQ, initialOffset, limit }: UsersTableProps) {
  const router = useRouter();
  const [q, setQ] = useState(initialQ);
  const [debouncedQ, setDebouncedQ] = useState(initialQ);
  const [offset, setOffset] = useState(initialOffset);
  const searchTimer = useRef<ReturnType<typeof setTimeout> | null>(null);

  const { data = initialData } = useQuery({
    queryKey: ["users", debouncedQ, offset],
    queryFn: () => fetchUsersClient(debouncedQ, offset, limit),
    initialData: debouncedQ === initialQ && offset === initialOffset ? initialData : undefined,
    staleTime: 30_000,
  });

  const handleSearch = useCallback(
    (value: string) => {
      setQ(value);
      if (searchTimer.current) clearTimeout(searchTimer.current);
      searchTimer.current = setTimeout(() => {
        setDebouncedQ(value);
        setOffset(0);
      }, 400);
    },
    [],
  );

  const table = useReactTable({
    data,
    columns,
    getCoreRowModel: getCoreRowModel(),
  });

  return (
    <div className="space-y-4">
      <div className="flex items-center gap-3">
        <Input
          placeholder="Поиск по имени / username..."
          value={q}
          onChange={(e) => handleSearch(e.target.value)}
          className="max-w-sm"
        />
        <span className="text-sm text-muted-foreground">
          Показано {data.length} записей
        </span>
      </div>

      <div className="rounded-md border">
        <Table>
          <TableHeader>
            {table.getHeaderGroups().map((hg) => (
              <TableRow key={hg.id}>
                {hg.headers.map((h) => (
                  <TableHead key={h.id}>
                    {flexRender(h.column.columnDef.header, h.getContext())}
                  </TableHead>
                ))}
              </TableRow>
            ))}
          </TableHeader>
          <TableBody>
            {table.getRowModel().rows.length === 0 ? (
              <TableRow>
                <TableCell colSpan={columns.length} className="text-center text-muted-foreground py-8">
                  Нет данных
                </TableCell>
              </TableRow>
            ) : (
              table.getRowModel().rows.map((row) => (
                <TableRow
                  key={row.id}
                  className="cursor-pointer"
                  onClick={() => router.push(`/users/${row.original.id}`)}
                >
                  {row.getVisibleCells().map((cell) => (
                    <TableCell key={cell.id}>
                      {flexRender(cell.column.columnDef.cell, cell.getContext())}
                    </TableCell>
                  ))}
                </TableRow>
              ))
            )}
          </TableBody>
        </Table>
      </div>

      <div className="flex items-center gap-2">
        <Button
          variant="outline"
          size="sm"
          disabled={offset === 0}
          onClick={() => setOffset(Math.max(0, offset - limit))}
        >
          Назад
        </Button>
        <span className="text-sm text-muted-foreground">
          Страница {Math.floor(offset / limit) + 1}
        </span>
        <Button
          variant="outline"
          size="sm"
          disabled={data.length < limit}
          onClick={() => setOffset(offset + limit)}
        >
          Вперёд
        </Button>
      </div>
    </div>
  );
}
