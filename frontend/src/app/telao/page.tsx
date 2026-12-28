"use client";

import { useRouter, useSearchParams } from "next/navigation";
import { Suspense, useCallback, useEffect, useState, useSyncExternalStore } from "react";
import { AvisoDeConexao } from "@/components/AvisoDeConexao";
import { Cena } from "@/components/telao/Cena";
import { Aviso, Botao, Carregando } from "@/components/ui";
import { guardarToken, lerToken } from "@/lib/acesso";
import { ErroApi, pedir } from "@/lib/api/cliente";
import type { Acesso, Regras, SalaDeJogo, SessaoTelao } from "@/lib/api/tipos";
import { useSessao } from "@/lib/tempo-real/useSessao";

const semAssinatura = () => () => {};
const PERDEU =
  "O acesso do telão venceu ou o link mudou. Abra o link do telão de novo; se ele não " +
  "entrar, peça um novo ao mestre.";

export default function Telao() {
  return (
    <Suspense fallback={<Carregando />}>
      <Entrada />
    </Suspense>
  );
}

/** Troca a chave do link por um token, guardado neste navegador. */
function Entrada() {
  const router = useRouter();
  const chave = useSearchParams().get("chave");
  const guardado = useSyncExternalStore(
    semAssinatura,
    () => lerToken("telao"),
    () => undefined,
  );
  const [novo, setNovo] = useState<string | null>(null);
  const [erro, setErro] = useState("");
  const [perdeu, setPerdeu] = useState(false);

  useEffect(() => {
    if (!chave) return;
    let parado = false;
    let repetir: ReturnType<typeof setTimeout>;
    const entrar = () =>
      pedir<Acesso>("/api/acesso/telao", { metodo: "POST", corpo: { chave } }).then(
        ({ token }) => {
          if (parado) return;
          guardarToken("telao", token);
          setNovo(token);
          setErro("");
          setPerdeu(false);
          // A chave não fica na barra de endereço, à vista da sala.
          router.replace("/telao");
        },
        (e: unknown) => {
          if (parado) return;
          setErro(e instanceof ErroApi ? e.message : "Não deu para abrir o telão.");
          if (e instanceof ErroApi && e.status === 0) repetir = setTimeout(entrar, 2000);
        },
      );
    void entrar();
    return () => {
      parado = true;
      clearTimeout(repetir);
    };
  }, [chave, router]);

  const perdeuAcesso = useCallback(() => {
    guardarToken("telao", null);
    setNovo(null);
    setPerdeu(true);
  }, []);

  // Com uma chave no endereço, espera a troca terminar.
  const token = perdeu ? null : (novo ?? (chave ? null : guardado));
  if (token) return <TelaCheia token={token} aoPerderAcesso={perdeuAcesso} />;
  if (token === undefined || (chave && !erro)) return <Carregando>Abrindo o telão…</Carregando>;
  return (
    <main className="mx-auto flex min-h-dvh max-w-2xl flex-col justify-center gap-4 p-6 text-center text-2xl">
      <h1>Telão</h1>
      <Aviso tom="perigo">
        {erro ||
          (perdeu
            ? PERDEU
            : "Para abrir o telão, use o link que o mestre gera no painel, em “Mesa e backup”.")}
      </Aviso>
    </main>
  );
}

function TelaCheia({ token, aoPerderAcesso }: { token: string; aoPerderAcesso: () => void }) {
  const { sessao, situacao } = useSessao<SessaoTelao>(token, aoPerderAcesso);
  const [entrada, setEntrada] = useState<SalaDeJogo | null>(null);
  const [condicoes, setCondicoes] = useState<Map<string, { nome: string }>>();
  const cheia = useSyncExternalStore(
    (avisar) => {
      document.addEventListener("fullscreenchange", avisar);
      return () => document.removeEventListener("fullscreenchange", avisar);
    },
    () => !!document.fullscreenElement,
    () => false,
  );

  // Buscados de novo a cada conexão: o servidor pode ter subido em outro endereço.
  const ligado = situacao === "conectado";
  useEffect(() => {
    if (!ligado) return;
    pedir<SalaDeJogo>("/api/telao/entrada", { token }).then(setEntrada, () => {});
    pedir<Regras>("/api/regras", { token }).then(
      (r) => setCondicoes(new Map(r.condicoes.map((c) => [c.id, c]))),
      () => {},
    );
  }, [ligado, token]);

  return (
    <main className="h-dvh w-screen overflow-hidden">
      <AvisoDeConexao situacao={situacao} />
      {sessao ? (
        <Cena sessao={sessao} entrada={entrada} condicoes={condicoes} />
      ) : (
        <Carregando>Abrindo o telão…</Carregando>
      )}
      {!cheia && (
        <Botao
          className="fixed right-3 bottom-3 opacity-60 hover:opacity-100"
          onClick={() => void document.documentElement.requestFullscreen?.()}
        >
          ⛶ Tela cheia
        </Botao>
      )}
    </main>
  );
}
