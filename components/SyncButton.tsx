"use client";

import { useRouter } from "next/navigation";
import { useState } from "react";

export function SyncButton({ processId }: { processId: string }) {
  const [loading, setLoading] = useState(false);
  const router = useRouter();

  async function handleClick() {
    setLoading(true);
    try {
      const res = await fetch(`/api/processes/${processId}/sync`, { method: "POST" });
      const body = await res.json().catch(() => ({}));
      if (!res.ok) {
        alert(`Falha ao sincronizar: ${body.error ?? res.statusText}`);
      } else if (body.result?.status === "error") {
        alert(`Sincronização com erro: ${body.result.mensagem}`);
      }
      router.refresh();
    } finally {
      setLoading(false);
    }
  }

  return (
    <button
      onClick={handleClick}
      disabled={loading}
      className="rounded bg-blue-600 px-3 py-1.5 text-sm font-medium text-white hover:bg-blue-700 disabled:opacity-50"
    >
      {loading ? "Sincronizando…" : "Sincronizar agora"}
    </button>
  );
}
