"use client";

import Link from "next/link";
import { useRouter, useSearchParams } from "next/navigation";
import { Suspense, useState, useSyncExternalStore, type FormEvent } from "react";
import { Aviso, Botao, Campo, Carregando } from "@/components/ui";
import { esquecerEntrada, guardarEntrada, lerEntrada } from "@/lib/acesso";
import { ErroApi, pedir } from "@/lib/api/cliente";
import type { Acesso } from "@/lib/api/tipos";

const semAssinatura = () => () => {};

export default function Entrar() {
  return (
    <Suspense fallback={<Carregando />}>
      <Formulario />
    </Suspense>
  );
}

function Formulario() {
  const router = useRouter();
  const parametros = useSearchParams();
  // O código vem no link do QR code.
  const codigoDoLink = parametros.get("codigo") ?? "";
  const [codigo, setCodigo] = useState(codigoDoLink);
  const [nome, setNome] = useState("");
  const [pin, setPin] = useState("");
  const [erro, setErro] = useState("");
  const [enviando, setEnviando] = useState(false);
  const jaEntrou = useSyncExternalStore(
    semAssinatura,
    () => lerEntrada()?.nome ?? null,
    () => null,
  );
  const [esquecido, setEsquecido] = useState(false);

  async function entrar(evento: FormEvent) {
    evento.preventDefault();
    setErro("");
    if (!codigo.trim() || !nome.trim() || !/^\d{4}$/.test(pin)) {
      setErro("Preencha o código da sala, o seu nome e um PIN de 4 números.");
      return;
    }
    setEnviando(true);
    try {
      const acesso = await pedir<Acesso>("/api/acesso/jogador", {
        metodo: "POST",
        corpo: { codigo: codigo.trim().toUpperCase(), nome, pin },
      });
      guardarEntrada(acesso);
      router.push("/jogador");
    } catch (e) {
      setErro(e instanceof ErroApi ? e.message : "Não deu para entrar.");
      setEnviando(false);
    }
  }

  return (
    <main className="mx-auto flex max-w-xl flex-col gap-4 p-4">
      <h1>A Cripta do Último Juramento</h1>
      {parametros.get("motivo") === "saiu" && (
        <Aviso>Seu acesso foi encerrado. Entre de novo com o mesmo nome e PIN.</Aviso>
      )}
      {jaEntrou && !esquecido && (
        <Aviso>
          <p className="mb-2">
            Você já entrou como <strong>{jaEntrou}</strong> neste aparelho.
          </p>
          <div className="flex flex-wrap gap-2">
            <Botao variante="primario" onClick={() => router.push("/jogador")}>
              Continuar
            </Botao>
            <Botao
              onClick={() => {
                esquecerEntrada();
                setEsquecido(true);
              }}
            >
              Sou outra pessoa
            </Botao>
          </div>
        </Aviso>
      )}
      <form onSubmit={entrar} noValidate className="flex flex-col gap-3">
        <Campo
          rotulo="Código da sala"
          dica="Está na tela do mestre."
          value={codigo}
          onChange={(e) => setCodigo(e.target.value.toUpperCase())}
          autoCapitalize="characters"
          autoComplete="off"
          maxLength={20}
        />
        <Campo
          rotulo="Seu nome"
          dica="O seu, não o do personagem."
          value={nome}
          onChange={(e) => setNome(e.target.value)}
          autoComplete="name"
          maxLength={80}
        />
        <Campo
          rotulo="PIN (4 números)"
          dica="Invente um e guarde: com o mesmo nome e PIN você volta de outro aparelho."
          value={pin}
          onChange={(e) => setPin(e.target.value.replace(/\D/g, "").slice(0, 4))}
          inputMode="numeric"
          autoComplete="off"
        />
        {erro && <Aviso tom="perigo">{erro}</Aviso>}
        <Botao type="submit" variante="primario" disabled={enviando}>
          {enviando ? "Entrando…" : "Entrar na mesa"}
        </Botao>
      </form>
      <Link href="/ajuda" className="inline-flex min-h-11 items-center justify-center text-ouro underline">
        Nunca joguei: como funciona?
      </Link>
    </main>
  );
}
