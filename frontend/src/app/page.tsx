import { StatusServidor } from "@/components/StatusServidor";

export default function Inicio() {
  return (
    <main className="mx-auto flex max-w-xl flex-col gap-6 p-6">
      <h1 className="text-2xl font-bold">A Cripta do Último Juramento</h1>
      <StatusServidor />
    </main>
  );
}
