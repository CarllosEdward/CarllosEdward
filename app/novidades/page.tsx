import Link from "next/link";
import { getWeeklyNovidades } from "@/lib/novidades";
import { CategoryBadge } from "@/components/CategoryBadge";
import { NovidadesToolbar } from "@/components/NovidadesToolbar";
import { formatDateTime, formatDate } from "@/lib/format";

export const dynamic = "force-dynamic";

export default async function NovidadesPage({
  searchParams,
}: {
  searchParams: { since?: string };
}) {
  const since = searchParams.since ? new Date(searchParams.since) : new Date(Date.now() - 7 * 24 * 60 * 60 * 1000);
  const sinceValue = Number.isNaN(since.getTime()) ? new Date(Date.now() - 7 * 24 * 60 * 60 * 1000) : since;

  const groups = await getWeeklyNovidades(sinceValue);

  return (
    <div className="flex flex-col gap-6">
      <div>
        <h1 className="text-xl font-semibold text-gray-900">Novidades da semana</h1>
        <p className="text-sm text-gray-500">
          Movimentações a partir de {formatDate(sinceValue)}, agrupadas por processo.
        </p>
      </div>

      <NovidadesToolbar since={sinceValue.toISOString().slice(0, 10)} />

      {groups.length === 0 ? (
        <div className="rounded border border-dashed border-gray-300 bg-white p-10 text-center text-gray-500">
          Nenhuma movimentação encontrada no período selecionado.
        </div>
      ) : (
        <div className="flex flex-col gap-4">
          {groups.map((g) => (
            <section key={g.processId} className="rounded border border-gray-200 bg-white p-4">
              <div className="mb-2 flex flex-wrap items-baseline justify-between gap-2">
                <Link href={`/processos/${g.processId}`} className="font-medium text-blue-700 hover:underline">
                  {g.numeroCnjFmt}
                </Link>
                <span className="text-sm text-gray-500">
                  {g.tribunal} · {g.cliente}
                </span>
              </div>
              <ul className="flex flex-col gap-2">
                {g.items.map((item) => (
                  <li key={item.movementId} className="flex flex-wrap items-center gap-2 text-sm">
                    <span className="text-xs text-gray-500">{formatDateTime(item.dataHora)}</span>
                    <CategoryBadge category={item.categoria} />
                    {item.alertKeyword && (
                      <span
                        className="rounded-full bg-amber-500 px-2 py-0.5 text-xs font-semibold text-white"
                        title={`Palavra-chave de alerta: "${item.alertKeyword}"`}
                      >
                        Atenção
                      </span>
                    )}
                    <span className="text-gray-800">{item.descricao}</span>
                  </li>
                ))}
              </ul>
            </section>
          ))}
        </div>
      )}
    </div>
  );
}
