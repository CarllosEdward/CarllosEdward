import { NextRequest, NextResponse } from "next/server";
import { prisma } from "@/lib/prisma";
import { syncProcessBatch } from "@/lib/sync";

/**
 * Ponto de entrada para acionar a sincronização diária a partir de um cron
 * externo (ex.: Vercel Cron, GitHub Actions), necessário em deploys
 * serverless onde node-cron não roda de forma confiável. Protegido por
 * segredo compartilhado (CRON_SECRET), não por sessão de usuário.
 */
export async function POST(req: NextRequest) {
  const secret = process.env.CRON_SECRET;
  if (!secret) {
    return NextResponse.json({ error: "CRON_SECRET não configurado no servidor" }, { status: 500 });
  }
  if (req.headers.get("x-cron-secret") !== secret) {
    return NextResponse.json({ error: "Não autorizado" }, { status: 401 });
  }

  const processes = await prisma.process.findMany({ select: { id: true } });
  const results = await syncProcessBatch(processes.map((p) => p.id));

  return NextResponse.json({
    total: results.length,
    errors: results.filter((r) => r.result.status === "error").length,
  });
}
