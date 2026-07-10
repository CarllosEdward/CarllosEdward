import { Suspense } from "react";
import { LoginForm } from "@/components/LoginForm";

export default function LoginPage() {
  return (
    <div className="flex min-h-[70vh] flex-col items-center justify-center gap-6">
      <div className="text-center">
        <h1 className="text-xl font-semibold text-gray-900">Monitor de Processos Judiciais</h1>
        <p className="text-sm text-gray-500">Entre com seu e-mail e senha para acessar a carteira.</p>
      </div>
      <Suspense>
        <LoginForm />
      </Suspense>
    </div>
  );
}
