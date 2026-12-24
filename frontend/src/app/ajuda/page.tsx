import Link from "next/link";
import { Guia } from "@/components/Guia";

export default function Ajuda() {
  return (
    <main className="mx-auto flex max-w-xl flex-col gap-3 p-4">
      <h1>Guia do jogador</h1>
      <Link href="/entrar" className="inline-flex min-h-11 items-center text-ouro underline">
        ← Voltar para a entrada
      </Link>
      <Guia />
    </main>
  );
}
