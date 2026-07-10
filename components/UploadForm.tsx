"use client";

import { useState } from "react";
import { useRouter } from "next/navigation";

interface RejectedRow {
  row: number;
  numeroProcesso?: string;
  motivo: string;
}

interface UploadSummary {
  createdCount: number;
  updatedCount: number;
  rejected: RejectedRow[];
  total: number;
}

export function UploadForm() {
  const [file, setFile] = useState<File | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [summary, setSummary] = useState<UploadSummary | null>(null);
  const router = useRouter();

  async function handleSubmit(e: React.FormEvent) {
    e.preventDefault();
    if (!file) return;

    setLoading(true);
    setError(null);
    setSummary(null);

    try {
      const formData = new FormData();
      formData.append("file", file);
      const res = await fetch("/api/upload", { method: "POST", body: formData });
      const body = await res.json();

      if (!res.ok) {
        setError(body.error ?? "Falha ao importar a planilha");
        return;
      }

      setSummary(body.summary);
      router.refresh();
    } catch {
      setError("Falha ao enviar o arquivo. Tente novamente.");
    } finally {
      setLoading(false);
    }
  }

  return (
    <div className="flex flex-col gap-6">
      <form onSubmit={handleSubmit} className="flex flex-col gap-3 rounded border border-gray-200 bg-white p-4">
        <label className="text-sm font-medium text-gray-700">Planilha (.xlsx ou .csv)</label>
        <input
          type="file"
          accept=".xlsx,.xls,.csv"
          onChange={(e) => setFile(e.target.files?.[0] ?? null)}
          className="text-sm"
        />
        <button
          type="submit"
          disabled={!file || loading}
          className="self-start rounded bg-blue-600 px-4 py-1.5 text-sm font-medium text-white hover:bg-blue-700 disabled:opacity-50"
        >
          {loading ? "Importando…" : "Importar"}
        </button>
      </form>

      {error && <div className="rounded border border-red-200 bg-red-50 p-3 text-sm text-red-700">{error}</div>}

      {summary && (
        <div className="flex flex-col gap-3">
          <div className="rounded border border-green-200 bg-green-50 p-3 text-sm text-green-800">
            {summary.createdCount} processo(s) criado(s), {summary.updatedCount} atualizado(s) de {summary.total}{" "}
            linha(s) na planilha.
          </div>

          {summary.rejected.length > 0 && (
            <div className="rounded border border-yellow-200 bg-yellow-50 p-3">
              <p className="mb-2 text-sm font-medium text-yellow-800">
                {summary.rejected.length} linha(s) rejeitada(s):
              </p>
              <table className="min-w-full text-xs">
                <thead>
                  <tr className="text-left text-yellow-700">
                    <th className="pr-4 py-1">Linha</th>
                    <th className="pr-4 py-1">Número informado</th>
                    <th className="py-1">Motivo</th>
                  </tr>
                </thead>
                <tbody>
                  {summary.rejected.map((r, idx) => (
                    <tr key={idx} className="border-t border-yellow-100">
                      <td className="pr-4 py-1">{r.row}</td>
                      <td className="pr-4 py-1">{r.numeroProcesso ?? "—"}</td>
                      <td className="py-1">{r.motivo}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </div>
      )}
    </div>
  );
}
