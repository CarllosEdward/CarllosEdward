import { NextRequest, NextResponse } from "next/server";
import { prisma } from "@/lib/prisma";
import { getProcessDetail } from "@/lib/processes-query";

export async function GET(_req: NextRequest, { params }: { params: { id: string } }) {
  const proc = await getProcessDetail(params.id);
  if (!proc) {
    return NextResponse.json({ error: "Processo não encontrado" }, { status: 404 });
  }
  return NextResponse.json({ process: proc });
}

export async function PATCH(req: NextRequest, { params }: { params: { id: string } }) {
  const body = await req.json();
  const data: Record<string, unknown> = {};

  if (typeof body.observacoes === "string") data.observacoes = body.observacoes;
  if (typeof body.responsavel === "string") data.responsavel = body.responsavel || null;
  if (typeof body.tags === "string") data.tags = body.tags || null;

  if (Object.keys(data).length === 0) {
    return NextResponse.json({ error: "Nenhum campo válido para atualizar" }, { status: 400 });
  }

  try {
    const updated = await prisma.process.update({ where: { id: params.id }, data });
    return NextResponse.json({ process: updated });
  } catch {
    return NextResponse.json({ error: "Processo não encontrado" }, { status: 404 });
  }
}
