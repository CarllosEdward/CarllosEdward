import { NextResponse } from "next/server";
import { prisma } from "@/lib/prisma";
import { syncProcessBatch } from "@/lib/sync";

export async function POST() {
  const processes = await prisma.process.findMany({ select: { id: true } });
  const results = await syncProcessBatch(processes.map((p) => p.id));
  return NextResponse.json({ results });
}
