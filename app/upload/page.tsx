import { UploadForm } from "@/components/UploadForm";

export default function UploadPage() {
  return (
    <div className="flex flex-col gap-6">
      <div>
        <h1 className="text-xl font-semibold text-gray-900">Importar planilha de processos</h1>
        <p className="text-sm text-gray-500">
          Colunas obrigatórias: <code>numero_processo</code>, <code>cliente</code>, <code>tribunal</code>. Reimportar
          a mesma planilha atualiza os processos existentes (chave: número CNJ).
        </p>
      </div>

      <a href="/api/template" className="self-start text-sm text-blue-700 hover:underline">
        Baixar planilha modelo (.xlsx)
      </a>

      <UploadForm />
    </div>
  );
}
