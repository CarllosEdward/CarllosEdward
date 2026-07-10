"use client";

import { useState } from "react";
import { useRouter } from "next/navigation";

export function ObservacoesForm({ processId, initialValue }: { processId: string; initialValue: string }) {
  const [value, setValue] = useState(initialValue);
  const [saving, setSaving] = useState(false);
  const [savedAt, setSavedAt] = useState<Date | null>(null);
  const router = useRouter();

  async function handleSave() {
    setSaving(true);
    try {
      const res = await fetch(`/api/processes/${processId}`, {
        method: "PATCH",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ observacoes: value }),
      });
      if (res.ok) {
        setSavedAt(new Date());
        router.refresh();
      }
    } finally {
      setSaving(false);
    }
  }

  return (
    <div className="flex flex-col gap-2">
      <textarea
        value={value}
        onChange={(e) => setValue(e.target.value)}
        rows={4}
        placeholder="Anotações livres sobre este processo..."
        className="w-full rounded border border-gray-300 p-2 text-sm"
      />
      <div className="flex items-center gap-3">
        <button
          onClick={handleSave}
          disabled={saving}
          className="self-start rounded border border-gray-300 px-3 py-1.5 text-sm font-medium text-gray-700 hover:bg-gray-100 disabled:opacity-50"
        >
          {saving ? "Salvando…" : "Salvar anotações"}
        </button>
        {savedAt && <span className="text-xs text-gray-400">Salvo</span>}
      </div>
    </div>
  );
}
