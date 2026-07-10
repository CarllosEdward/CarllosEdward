import cron from "node-cron";

let started = false;

/**
 * Agenda a sincronização diária de todos os processos (06:00, horário do servidor).
 *
 * Atenção: node-cron só funciona enquanto o processo Node do servidor Next
 * permanece de pé. Em deploys serverless (Vercel, etc.) o processo não roda
 * continuamente e este agendamento NÃO é confiável — nesse cenário, use um
 * cron externo (ex.: Vercel Cron, GitHub Actions) para chamar periodicamente
 * o endpoint POST /api/cron/sync com o header `x-cron-secret`.
 */
export function startSyncCron(): void {
  if (started) return;
  started = true;

  cron.schedule("0 6 * * *", async () => {
    const { prisma } = await import("./prisma");
    const { syncProcessBatch } = await import("./sync");

    const processes = await prisma.process.findMany({ select: { id: true } });
    console.log(`[cron] iniciando sincronização diária de ${processes.length} processo(s)`);
    const results = await syncProcessBatch(processes.map((p) => p.id));
    const errors = results.filter((r) => r.result.status === "error").length;
    console.log(`[cron] sincronização diária concluída: ${results.length} processo(s), ${errors} erro(s)`);
  });

  console.log("[cron] sincronização diária agendada para as 06:00");
}
