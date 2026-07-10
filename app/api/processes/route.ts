import { NextResponse } from "next/server";
import { listProcessesSummary } from "@/lib/processes-query";

export async function GET() {
  const processes = await listProcessesSummary();
  return NextResponse.json({ processes });
}
