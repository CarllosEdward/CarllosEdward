"use client";

import { useMemo, useState, useTransition } from "react";
import Link from "next/link";
import {
  useReactTable,
  getCoreRowModel,
  getSortedRowModel,
  createColumnHelper,
  flexRender,
  SortingState,
} from "@tanstack/react-table";
import { CategoryBadge, NovidadeBadge } from "./CategoryBadge";
import { formatDateTime } from "@/lib/format";

export interface ProcessRow {
  id: string;
  numeroCnjFmt: string;
  cliente: string;
  parteContraria: string | null;
  tribunal: string;
  responsavel: string | null;
  tags: string[];
  lastSyncAt: string | null;
  lastMovement: { dataHora: string; descricao: string; categoria: string } | null;
  novidadeCount: number;
}

const columnHelper = createColumnHelper<ProcessRow>();

export function ProcessTable({ processes }: { processes: ProcessRow[] }) {
  const [search, setSearch] = useState("");
  const [tribunal, setTribunal] = useState("");
  const [tag, setTag] = useState("");
  const [responsavel, setResponsavel] = useState("");
  const [onlyNovidades, setOnlyNovidades] = useState(false);
  const [sorting, setSorting] = useState<SortingState>([{ id: "lastMovement", desc: true }]);
  const [syncingId, setSyncingId] = useState<string | null>(null);
  const [syncingAll, setSyncingAll] = useState(false);
  const [isPending, startTransition] = useTransition();

  const tribunais = useMemo(() => Array.from(new Set(processes.map((p) => p.tribunal))).sort(), [processes]);
  const responsaveis = useMemo(
    () => Array.from(new Set(processes.map((p) => p.responsavel).filter((r): r is string => !!r))).sort(),
    [processes]
  );
  const allTags = useMemo(() => Array.from(new Set(processes.flatMap((p) => p.tags))).sort(), [processes]);

  const filtered = useMemo(() => {
    const searchLower = search.trim().toLowerCase();
    return processes.filter((p) => {
      if (tribunal && p.tribunal !== tribunal) return false;
      if (responsavel && p.responsavel !== responsavel) return false;
      if (tag && !p.tags.includes(tag)) return false;
      if (onlyNovidades && p.novidadeCount <= 0) return false;
      if (searchLower) {
        const haystack = [p.numeroCnjFmt, p.cliente, p.parteContraria ?? "", p.lastMovement?.descricao ?? ""]
          .join(" ")
          .toLowerCase();
        if (!haystack.includes(searchLower)) return false;
      }
      return true;
    });
  }, [processes, search, tribunal, tag, responsavel, onlyNovidades]);

  async function handleSync(id: string) {
    setSyncingId(id);
    try {
      const res = await fetch(`/api/processes/${id}/sync`, { method: "POST" });
      if (!res.ok) {
        const body = await res.json().catch(() => ({}));
        alert(`Falha ao sincronizar: ${body.error ?? res.statusText}`);
      }
    } finally {
      setSyncingId(null);
      startTransition(() => {
        window.location.reload();
      });
    }
  }

  async function handleSyncAll() {
    setSyncingAll(true);
    try {
      const res = await fetch(`/api/processes/sync-all`, { method: "POST" });
      if (!res.ok) {
        const body = await res.json().catch(() => ({}));
        alert(`Falha ao sincronizar em lote: ${body.error ?? res.statusText}`);
      }
    } finally {
      setSyncingAll(false);
      startTransition(() => {
        window.location.reload();
      });
    }
  }

  const columns = useMemo(
    () => [
      columnHelper.accessor("numeroCnjFmt", {
        header: "Processo",
        cell: (info) => (
          <Link href={`/processos/${info.row.original.id}`} className="font-medium text-blue-700 hover:underline">
            {info.getValue()}
          </Link>
        ),
      }),
      columnHelper.accessor("cliente", { header: "Cliente" }),
      columnHelper.accessor("tribunal", { header: "Tribunal" }),
      columnHelper.accessor((row) => row.lastMovement?.dataHora ?? "", {
        id: "lastMovement",
        header: "Última movimentação",
        sortingFn: "alphanumeric",
        cell: (info) => {
          const m = info.row.original.lastMovement;
          if (!m) return <span className="text-gray-400">Sem movimentações</span>;
          return (
            <div className="flex flex-col gap-1">
              <span className="text-xs text-gray-500">{formatDateTime(m.dataHora)}</span>
              <span className="max-w-xs truncate" title={m.descricao}>
                {m.descricao}
              </span>
              <CategoryBadge category={m.categoria} />
            </div>
          );
        },
      }),
      columnHelper.display({
        id: "novidade",
        header: "Novidade",
        cell: (info) => <NovidadeBadge count={info.row.original.novidadeCount} />,
      }),
      columnHelper.accessor("tags", {
        header: "Tags",
        cell: (info) => (
          <div className="flex flex-wrap gap-1">
            {info.getValue().map((t) => (
              <span key={t} className="rounded bg-gray-100 px-1.5 py-0.5 text-xs text-gray-600">
                {t}
              </span>
            ))}
          </div>
        ),
      }),
      columnHelper.accessor("responsavel", {
        header: "Responsável",
        cell: (info) => info.getValue() ?? <span className="text-gray-400">—</span>,
      }),
      columnHelper.display({
        id: "acoes",
        header: "Ações",
        cell: (info) => (
          <button
            onClick={() => handleSync(info.row.original.id)}
            disabled={syncingId === info.row.original.id || isPending}
            className="rounded border border-gray-300 px-2 py-1 text-xs font-medium text-gray-700 hover:bg-gray-100 disabled:opacity-50"
          >
            {syncingId === info.row.original.id ? "Sincronizando…" : "Sincronizar"}
          </button>
        ),
      }),
    ],
    [syncingId, isPending]
  );

  const table = useReactTable({
    data: filtered,
    columns,
    state: { sorting },
    onSortingChange: setSorting,
    getCoreRowModel: getCoreRowModel(),
    getSortedRowModel: getSortedRowModel(),
  });

  return (
    <div className="flex flex-col gap-4">
      <div className="flex flex-wrap items-end gap-3 no-print">
        <div className="flex flex-col">
          <label className="text-xs font-medium text-gray-500">Buscar</label>
          <input
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            placeholder="Número, cliente, movimentação..."
            className="w-64 rounded border border-gray-300 px-2 py-1 text-sm"
          />
        </div>
        <div className="flex flex-col">
          <label className="text-xs font-medium text-gray-500">Tribunal</label>
          <select
            value={tribunal}
            onChange={(e) => setTribunal(e.target.value)}
            className="rounded border border-gray-300 px-2 py-1 text-sm"
          >
            <option value="">Todos</option>
            {tribunais.map((t) => (
              <option key={t} value={t}>
                {t}
              </option>
            ))}
          </select>
        </div>
        <div className="flex flex-col">
          <label className="text-xs font-medium text-gray-500">Tag</label>
          <select
            value={tag}
            onChange={(e) => setTag(e.target.value)}
            className="rounded border border-gray-300 px-2 py-1 text-sm"
          >
            <option value="">Todas</option>
            {allTags.map((t) => (
              <option key={t} value={t}>
                {t}
              </option>
            ))}
          </select>
        </div>
        <div className="flex flex-col">
          <label className="text-xs font-medium text-gray-500">Responsável</label>
          <select
            value={responsavel}
            onChange={(e) => setResponsavel(e.target.value)}
            className="rounded border border-gray-300 px-2 py-1 text-sm"
          >
            <option value="">Todos</option>
            {responsaveis.map((r) => (
              <option key={r} value={r}>
                {r}
              </option>
            ))}
          </select>
        </div>
        <label className="flex items-center gap-2 pb-1 text-sm text-gray-700">
          <input type="checkbox" checked={onlyNovidades} onChange={(e) => setOnlyNovidades(e.target.checked)} />
          Somente com novidades
        </label>
        <div className="ml-auto flex gap-2">
          <button
            onClick={handleSyncAll}
            disabled={syncingAll}
            className="rounded bg-blue-600 px-3 py-1.5 text-sm font-medium text-white hover:bg-blue-700 disabled:opacity-50"
          >
            {syncingAll ? "Sincronizando todos…" : "Sincronizar agora"}
          </button>
        </div>
      </div>

      <div className="text-sm text-gray-500">
        {filtered.length} de {processes.length} processo(s)
      </div>

      <div className="overflow-x-auto rounded border border-gray-200 bg-white">
        <table className="min-w-full divide-y divide-gray-200 text-sm">
          <thead className="bg-gray-50">
            {table.getHeaderGroups().map((headerGroup) => (
              <tr key={headerGroup.id}>
                {headerGroup.headers.map((header) => (
                  <th
                    key={header.id}
                    onClick={header.column.getToggleSortingHandler()}
                    className="cursor-pointer select-none px-3 py-2 text-left text-xs font-semibold uppercase tracking-wide text-gray-500"
                  >
                    {flexRender(header.column.columnDef.header, header.getContext())}
                    {{ asc: " ▲", desc: " ▼" }[header.column.getIsSorted() as string] ?? ""}
                  </th>
                ))}
              </tr>
            ))}
          </thead>
          <tbody className="divide-y divide-gray-100">
            {table.getRowModel().rows.map((row) => (
              <tr key={row.id} className="hover:bg-gray-50">
                {row.getVisibleCells().map((cell) => (
                  <td key={cell.id} className="px-3 py-2 align-top">
                    {flexRender(cell.column.columnDef.cell, cell.getContext())}
                  </td>
                ))}
              </tr>
            ))}
            {table.getRowModel().rows.length === 0 && (
              <tr>
                <td colSpan={columns.length} className="px-3 py-8 text-center text-gray-400">
                  Nenhum processo encontrado com os filtros atuais.
                </td>
              </tr>
            )}
          </tbody>
        </table>
      </div>
    </div>
  );
}
