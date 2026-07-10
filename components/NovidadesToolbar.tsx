"use client";

import { useState } from "react";
import { useRouter } from "next/navigation";

function toDateInputValue(date: Date): string {
  return date.toISOString().slice(0, 10);
}

export function NovidadesToolbar({ since }: { since: string }) {
  const [value, setValue] = useState(since);
  const router = useRouter();

  return (
    <div className="no-print flex flex-wrap items-end gap-3">
      <div className="flex flex-col">
        <label className="text-xs font-medium text-gray-500">Desde</label>
        <input
          type="date"
          value={value}
          onChange={(e) => setValue(e.target.value)}
          className="rounded border border-gray-300 px-2 py-1 text-sm"
        />
      </div>
      <button
        onClick={() => router.push(`/novidades?since=${value}`)}
        className="rounded border border-gray-300 px-3 py-1.5 text-sm font-medium text-gray-700 hover:bg-gray-100"
      >
        Aplicar
      </button>
      <a
        href={`/api/reports/weekly?since=${value}`}
        className="rounded bg-blue-600 px-3 py-1.5 text-sm font-medium text-white hover:bg-blue-700"
      >
        Exportar .xlsx
      </a>
      <button
        onClick={() => window.print()}
        className="rounded border border-gray-300 px-3 py-1.5 text-sm font-medium text-gray-700 hover:bg-gray-100"
      >
        Imprimir
      </button>
    </div>
  );
}

export { toDateInputValue };
