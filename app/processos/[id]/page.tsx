import { notFound } from "next/navigation";
import { getProcessDetail, markProcessViewed, buildTribunalSearchUrl } from "@/lib/processes-query";
import { CategoryBadge } from "@/components/CategoryBadge";
import { SyncButton } from "@/components/SyncButton";
import { ObservacoesForm } from "@/components/ObservacoesForm";
import { formatDateTime } from "@/lib/format";

export const dynamic = "force-dynamic";

export default async function ProcessDetailPage({ params }: { params: { id: string } }) {
  const proc = await getProcessDetail(params.id);
  if (!proc) notFound();

  const newlyViewedIds = new Set(proc.movements.filter((m) => m.isNew).map((m) => m.id));
  await markProcessViewed(params.id);

  const tribunalUrl = buildTribunalSearchUrl(proc.tribunal, proc.numeroCnjFmt);

  return (
    <div className="flex flex-col gap-6">
      <div className="flex flex-wrap items-start justify-between gap-4">
        <div>
          <h1 className="text-xl font-semibold text-gray-900">{proc.numeroCnjFmt}</h1>
          <p className="text-sm text-gray-500">
            {proc.tribunal} · {proc.cliente}
            {proc.parteContraria ? ` × ${proc.parteContraria}` : ""}
          </p>
          <a
            href={tribunalUrl}
            target="_blank"
            rel="noopener noreferrer"
            className="mt-1 inline-block text-sm text-blue-700 hover:underline"
          >
            Consultar texto integral no tribunal ↗
          </a>
        </div>
        <SyncButton processId={proc.id} />
      </div>

      <div className="grid grid-cols-1 gap-4 rounded border border-gray-200 bg-white p-4 text-sm sm:grid-cols-2 lg:grid-cols-4">
        <Field label="Responsável" value={proc.responsavel ?? "—"} />
        <Field label="Última sincronização" value={proc.lastSyncAt ? formatDateTime(proc.lastSyncAt) : "Nunca"} />
        <Field label="Tags" value={proc.tags.length > 0 ? proc.tags.join(", ") : "—"} />
        <Field label="Total de movimentações" value={String(proc.movements.length)} />
      </div>

      <section className="flex flex-col gap-2 rounded border border-gray-200 bg-white p-4">
        <h2 className="text-sm font-semibold text-gray-900">Anotações do advogado</h2>
        <ObservacoesForm processId={proc.id} initialValue={proc.observacoes ?? ""} />
      </section>

      <section className="flex flex-col gap-3">
        <h2 className="text-sm font-semibold text-gray-900">Linha do tempo</h2>
        {proc.movements.length === 0 ? (
          <p className="text-sm text-gray-400">Nenhuma movimentação registrada ainda. Sincronize para buscar.</p>
        ) : (
          <ol className="flex flex-col gap-3 border-l-2 border-gray-200 pl-4">
            {proc.movements.map((m) => (
              <li key={m.id} className="relative">
                <span className="absolute -left-[21px] top-1 h-2.5 w-2.5 rounded-full bg-gray-300" />
                <div className="flex flex-wrap items-center gap-2">
                  <span className="text-xs text-gray-500">{formatDateTime(m.dataHora)}</span>
                  <CategoryBadge category={m.categoria} />
                  {newlyViewedIds.has(m.id) && (
                    <span className="rounded-full bg-blue-600 px-2 py-0.5 text-xs font-semibold text-white">
                      Novo
                    </span>
                  )}
                </div>
                <p className="text-sm text-gray-800">{m.descricao}</p>
              </li>
            ))}
          </ol>
        )}
      </section>

      <section className="flex flex-col gap-2">
        <h2 className="text-sm font-semibold text-gray-900">Histórico de sincronizações</h2>
        {proc.syncLogs.length === 0 ? (
          <p className="text-sm text-gray-400">Nenhuma sincronização registrada ainda.</p>
        ) : (
          <div className="overflow-x-auto rounded border border-gray-200 bg-white">
            <table className="min-w-full divide-y divide-gray-200 text-sm">
              <thead className="bg-gray-50">
                <tr>
                  <th className="px-3 py-2 text-left text-xs font-semibold uppercase text-gray-500">Data</th>
                  <th className="px-3 py-2 text-left text-xs font-semibold uppercase text-gray-500">Status</th>
                  <th className="px-3 py-2 text-left text-xs font-semibold uppercase text-gray-500">Novos</th>
                  <th className="px-3 py-2 text-left text-xs font-semibold uppercase text-gray-500">Mensagem</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-gray-100">
                {proc.syncLogs.map((log) => (
                  <tr key={log.id}>
                    <td className="px-3 py-2 text-gray-500">{formatDateTime(log.timestamp)}</td>
                    <td className="px-3 py-2">
                      <StatusPill status={log.status} />
                    </td>
                    <td className="px-3 py-2">{log.novosCount}</td>
                    <td className="max-w-md truncate px-3 py-2 text-gray-600" title={log.mensagem ?? ""}>
                      {log.mensagem}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </section>
    </div>
  );
}

function Field({ label, value }: { label: string; value: string }) {
  return (
    <div>
      <div className="text-xs uppercase tracking-wide text-gray-400">{label}</div>
      <div className="text-gray-800">{value}</div>
    </div>
  );
}

function StatusPill({ status }: { status: string }) {
  const classes =
    status === "error"
      ? "bg-red-100 text-red-700"
      : status === "no_changes"
        ? "bg-gray-100 text-gray-600"
        : "bg-green-100 text-green-700";
  const label = status === "error" ? "Erro" : status === "no_changes" ? "Sem novidades" : "Sucesso";
  return <span className={`rounded-full px-2 py-0.5 text-xs font-medium ${classes}`}>{label}</span>;
}
