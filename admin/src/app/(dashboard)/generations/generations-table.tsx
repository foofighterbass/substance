"use client";

import { useState } from "react";
import {
  useReactTable,
  getCoreRowModel,
  flexRender,
  createColumnHelper,
} from "@tanstack/react-table";
import { useQuery } from "@tanstack/react-query";
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from "@/components/ui/table";
import { Button } from "@/components/ui/button";
import { Badge } from "@/components/ui/badge";
import type { AdminGenerationItem } from "@/types/api";
import { formatDate, formatUsd } from "@/lib/utils";

const STATUS_LABELS: Record<string, string> = {
  pending: "Ожидание",
  processing: "В работе",
  succeeded: "Успех",
  failed: "Ошибка",
  nsfw_rejected: "NSFW",
};

type BadgeVariant = "default" | "secondary" | "destructive" | "outline" | "success" | "warning" | "error";

const STATUS_VARIANTS: Record<string, BadgeVariant> = {
  pending: "secondary",
  processing: "warning",
  succeeded: "success",
  failed: "error",
  nsfw_rejected: "destructive",
};

const ALL_STATUSES = ["", "pending", "processing", "succeeded", "failed", "nsfw_rejected"];

const columnHelper = createColumnHelper<AdminGenerationItem>();

const columns = [
  columnHelper.accessor("id", {
    header: "ID",
    cell: (info) => (
      <span className="font-mono text-xs">{info.getValue().substring(0, 8)}…</span>
    ),
  }),
  columnHelper.accessor("user_id", {
    header: "User ID",
    cell: (info) => <span className="font-mono text-xs">{info.getValue()}</span>,
  }),
  columnHelper.accessor("status", {
    header: "Статус",
    cell: (info) => {
      const s = info.getValue();
      return (
        <Badge variant={STATUS_VARIANTS[s] ?? "outline"}>
          {STATUS_LABELS[s] ?? s}
        </Badge>
      );
    },
  }),
  columnHelper.accessor("provider", {
    header: "Провайдер",
    cell: (info) => info.getValue() ?? <span className="text-muted-foreground">—</span>,
  }),
  columnHelper.accessor("cost_usd", {
    header: "Стоимость",
    cell: (info) => formatUsd(info.getValue()),
  }),
  columnHelper.accessor("created_at", {
    header: "Создана",
    cell: (info) => formatDate(info.getValue()),
  }),
  columnHelper.accessor("finished_at", {
    header: "Завершена",
    cell: (info) => (info.getValue() ? formatDate(info.getValue()!) : <span className="text-muted-foreground">—</span>),
  }),
  columnHelper.display({
    id: "actions",
    header: "",
    cell: () => (
      <Button variant="ghost" size="sm" disabled>
        Детали
      </Button>
    ),
  }),
];

async function fetchGenerationsClient(status: string, offset: number, limit: number) {
  const sp = new URLSearchParams();
  sp.set("limit", String(limit));
  sp.set("offset", String(offset));
  if (status) sp.set("status", status);
  const res = await fetch(`/api/admin-proxy/generations?${sp.toString()}`);
  if (!res.ok) throw new Error("Ошибка загрузки");
  return res.json() as Promise<AdminGenerationItem[]>;
}

interface GenerationsTableProps {
  initialData: AdminGenerationItem[];
  initialStatus: string;
  initialOffset: number;
  limit: number;
}

export function GenerationsTable({
  initialData,
  initialStatus,
  initialOffset,
  limit,
}: GenerationsTableProps) {
  const [status, setStatus] = useState(initialStatus);
  const [offset, setOffset] = useState(initialOffset);

  const { data = initialData } = useQuery({
    queryKey: ["generations", status, offset],
    queryFn: () => fetchGenerationsClient(status, offset, limit),
    initialData:
      status === initialStatus && offset === initialOffset ? initialData : undefined,
    staleTime: 30_000,
  });

  const table = useReactTable({
    data,
    columns,
    getCoreRowModel: getCoreRowModel(),
  });

  return (
    <div className="space-y-4">
      <div className="flex items-center gap-2 flex-wrap">
        {ALL_STATUSES.map((s) => (
          <Button
            key={s}
            variant={status === s ? "default" : "outline"}
            size="sm"
            onClick={() => {
              setStatus(s);
              setOffset(0);
            }}
          >
            {s === "" ? "Все" : (STATUS_LABELS[s] ?? s)}
          </Button>
        ))}
        <span className="text-sm text-muted-foreground ml-2">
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
                <TableCell
                  colSpan={columns.length}
                  className="text-center text-muted-foreground py-8"
                >
                  Нет данных
                </TableCell>
              </TableRow>
            ) : (
              table.getRowModel().rows.map((row) => (
                <TableRow key={row.id}>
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
