import type { Metadata } from "next";
import "./globals.css";
import { NavBar } from "@/components/NavBar";

export const metadata: Metadata = {
  title: "Monitor de Processos Judiciais",
  description: "Acompanhamento de carteira de processos via DataJud (CNJ)",
};

export default function RootLayout({
  children,
}: Readonly<{
  children: React.ReactNode;
}>) {
  return (
    <html lang="pt-BR">
      <body className="antialiased bg-gray-50 text-gray-900">
        <NavBar />
        <main className="mx-auto max-w-7xl px-4 py-6 print:px-0 print:py-0">{children}</main>
      </body>
    </html>
  );
}
