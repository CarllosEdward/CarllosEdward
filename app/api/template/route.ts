import { NextResponse } from "next/server";
import { buildTemplateWorkbook } from "@/lib/excel-parser";

export async function GET() {
  const buffer = buildTemplateWorkbook();
  return new NextResponse(new Uint8Array(buffer), {
    headers: {
      "Content-Type": "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
      "Content-Disposition": 'attachment; filename="modelo-processos.xlsx"',
    },
  });
}
