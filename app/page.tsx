import Link from "next/link";
import { listProcessesSummary } from "@/lib/processes-query";
import { ProcessTable, ProcessRow } from "@/components/ProcessTable";

export const dynamic = "force-dynamic";

export default async function DashboardPage() {
  const processes = await listProcessesSummary();

  const rows: ProcessRow[] = processes.map((p) => ({
    id: p.id,
    numeroCnjFmt: p.numeroCnjFmt,
    cliente: p.cliente,
    parteContraria: p.parteContraria,
    tribunal: p.tribunal,
    responsavel: p.responsavel,
    tags: p.tags,
    lastSyncAt: p.lastSyncAt ? p.lastSyncAt.toISOString() : null,
    lastMovement: p.lastMovement
      ? {
          dataHora: p.lastMovement.dataHora.toISOString(),
          descricao: p.lastMovement.descricao,
          categoria: p.lastMovement.categoria,
        }
      : null,
    novidadeCount: p.novidadeCount,
  }));

  return (
    <div className="flex flex-col gap-6">
      <div className="flex items-center justify-between">
        <div>
          <h1 className="text-xl font-semibold text-gray-900">Carteira de processos</h1>
          <p className="text-sm text-gray-500">Acompanhamento de movimentações via DataJud (CNJ)</p>
        </div>
        {processes.length === 0 && (
          <Link
            href="/upload"
            className="rounded bg-blue-600 px-3 py-1.5 text-sm font-medium text-white hover:bg-blue-700"
          >
            Importar planilha
          </Link>
        )}
      </div>

      {processes.length === 0 ? (
        <div className="rounded border border-dashed border-gray-300 bg-white p-10 text-center text-gray-500">
          Nenhum processo cadastrado ainda. Importe uma planilha para começar.
        </div>
      ) : (
        <ProcessTable processes={rows} />
      )}
    </div>
  );
}
