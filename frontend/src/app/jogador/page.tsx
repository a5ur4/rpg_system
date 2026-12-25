"use client";

import { useRouter } from "next/navigation";
import { useCallback, useEffect, useMemo, useState, useSyncExternalStore } from "react";
import { ProvedorDeExplicacoes } from "@/components/Explicacao";
import { Ficha } from "@/components/ficha/Ficha";
import { Montagem } from "@/components/montagem/Montagem";
import { AvisoDeConexao } from "@/components/AvisoDeConexao";
import { DestaqueNoCelular } from "@/components/DestaqueNoCelular";
import { Carregando } from "@/components/ui";
import { esquecerEntrada, lerEntrada } from "@/lib/acesso";
import { ErroApi, pedir } from "@/lib/api/cliente";
import type { Regras } from "@/lib/api/tipos";
import { montarCatalogo } from "@/lib/ficha/catalogo";
import { useSessao } from "@/lib/tempo-real/useSessao";

const semAssinatura = () => () => {};

export default function Jogador() {
  // No servidor não há como saber quem é: `undefined` enquanto não chega ao navegador.
  const token = useSyncExternalStore(
    semAssinatura,
    () => lerEntrada()?.token ?? null,
    () => undefined,
  );
  const router = useRouter();
  useEffect(() => {
    if (token === null) router.replace("/entrar");
  }, [token, router]);
  if (!token) return <Carregando />;
  return <Mesa token={token} />;
}

function Mesa({ token }: { token: string }) {
  const router = useRouter();
  const perdeuAcesso = useCallback(() => {
    esquecerEntrada();
    router.replace("/entrar?motivo=saiu");
  }, [router]);
  const { sessao, situacao, enviar, obter } = useSessao(token, perdeuAcesso);
  const [regras, setRegras] = useState<Regras | null>(null);

  useEffect(() => {
    let repetir: ReturnType<typeof setTimeout>;
    let parado = false;
    const buscar = () => {
      pedir<Regras>("/api/regras", { token }).then(setRegras, (erro) => {
        if (parado) return;
        if (erro instanceof ErroApi && erro.status === 401) perdeuAcesso();
        else repetir = setTimeout(buscar, 2000);
      });
    };
    buscar();
    return () => {
      parado = true;
      clearTimeout(repetir);
    };
  }, [token, perdeuAcesso]);

  const catalogo = useMemo(() => regras && montarCatalogo(regras), [regras]);

  function sair() {
    void pedir("/api/acesso", { metodo: "DELETE", token }).catch(() => {});
    esquecerEntrada();
    router.replace("/entrar");
  }

  if (!catalogo || !sessao) {
    return (
      <>
        <AvisoDeConexao situacao={situacao} />
        <Carregando>Abrindo a mesa…</Carregando>
      </>
    );
  }

  const { personagem } = sessao;
  return (
    <ProvedorDeExplicacoes catalogo={catalogo}>
      <DestaqueNoCelular destaque={sessao.destaque} />
      {personagem?.finalizado ? (
        // A ficha mostra o aviso de conexão junto com os recados dela.
        <Ficha
          sessao={sessao}
          personagem={personagem}
          token={token}
          situacao={situacao}
          enviar={enviar}
          obter={obter}
          aoSair={sair}
        />
      ) : (
        <>
          <AvisoDeConexao situacao={situacao} />
          <Montagem personagem={personagem} token={token} aoSair={sair} />
        </>
      )}
    </ProvedorDeExplicacoes>
  );
}
