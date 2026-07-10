import { NextRequest, NextResponse } from "next/server";
import { markProcessViewed } from "@/lib/processes-query";

/** Marca as novidades do processo como lidas (chamado ao abrir a tela de detalhe). */
export async function POST(_req: NextRequest, { params }: { params: { id: string } }) {
  await markProcessViewed(params.id);
  return NextResponse.json({ ok: true });
}
