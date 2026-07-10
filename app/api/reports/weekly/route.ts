import { NextRequest, NextResponse } from "next/server";
import { buildWeeklyReportBuffer } from "@/lib/reports";

export async function GET(req: NextRequest) {
  const sinceParam = req.nextUrl.searchParams.get("since");
  const since = sinceParam ? new Date(sinceParam) : new Date(Date.now() - 7 * 24 * 60 * 60 * 1000);

  if (Number.isNaN(since.getTime())) {
    return NextResponse.json({ error: "Parâmetro 'since' inválido" }, { status: 400 });
  }

  const buffer = await buildWeeklyReportBuffer(since);
  return new NextResponse(new Uint8Array(buffer), {
    headers: {
      "Content-Type": "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
      "Content-Disposition": 'attachment; filename="relatorio-semanal-novidades.xlsx"',
    },
  });
}
