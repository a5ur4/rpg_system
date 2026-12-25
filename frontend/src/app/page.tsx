import Link from "next/link";

export default function Inicio() {
  return (
    <main className="mx-auto flex min-h-dvh max-w-xl flex-col justify-center gap-4 p-6 text-center">
      <h1>A Cripta do Último Juramento</h1>
      <p className="text-suave">Uma aventura para quem nunca jogou RPG.</p>
      <Link
        href="/entrar"
        className="flex min-h-12 items-center justify-center rounded-lg border border-ouro bg-ouro font-bold text-fundo"
      >
        Entrar como jogador
      </Link>
      <Link
        href="/ajuda"
        className="flex min-h-12 items-center justify-center rounded-lg border border-borda bg-realce"
      >
        Como se joga
      </Link>
      <Link href="/mestre" className="inline-flex min-h-11 items-center justify-center text-ouro underline">
        Sou o mestre
      </Link>
    </main>
  );
}
