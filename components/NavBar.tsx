import Link from "next/link";
import { getSession } from "@/lib/session";
import { LogoutButton } from "./LogoutButton";

export async function NavBar() {
  const session = await getSession();
  const loggedIn = !!session.userId;

  return (
    <header className="no-print border-b bg-white">
      <div className="mx-auto flex max-w-7xl items-center justify-between px-4 py-3">
        <Link href="/" className="text-lg font-semibold text-gray-900">
          Monitor de Processos
        </Link>
        {loggedIn && (
          <nav className="flex items-center gap-5 text-sm font-medium text-gray-600">
            <Link href="/" className="hover:text-gray-900">
              Painel
            </Link>
            <Link href="/novidades" className="hover:text-gray-900">
              Novidades da semana
            </Link>
            <Link href="/upload" className="hover:text-gray-900">
              Importar planilha
            </Link>
            <span className="text-gray-300">|</span>
            <span className="text-gray-400">{session.email}</span>
            <LogoutButton />
          </nav>
        )}
      </div>
    </header>
  );
}
