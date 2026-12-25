"use client";

import { useCallback, useState, useSyncExternalStore, type FormEvent } from "react";
import { Painel } from "@/components/mestre/Painel";
import { Aviso, Botao, Campo, Carregando } from "@/components/ui";
import { guardarToken, lerToken } from "@/lib/acesso";
import { ErroApi, pedir } from "@/lib/api/cliente";
import type { Acesso } from "@/lib/api/tipos";

const semAssinatura = () => () => {};

export default function Mestre() {
  const guardado = useSyncExternalStore(
    semAssinatura,
    () => lerToken("mestre"),
    () => undefined,
  );
  // `undefined`: vale o guardado; `null`: saiu.
  const [atual, setAtual] = useState<string | null | undefined>(undefined);
  const token = atual === undefined ? guardado : atual;

  const sair = useCallback(() => {
    const antigo = lerToken("mestre");
    if (antigo) void pedir("/api/acesso", { metodo: "DELETE", token: antigo }).catch(() => {});
    guardarToken("mestre", null);
    setAtual(null);
  }, []);

  if (token === undefined) return <Carregando />;
  if (token) return <Painel token={token} aoSair={sair} />;
  return (
    <Entrada
      aoEntrar={(novo) => {
        guardarToken("mestre", novo);
        setAtual(novo);
      }}
    />
  );
}

function Entrada({ aoEntrar }: { aoEntrar: (token: string) => void }) {
  const [senha, setSenha] = useState("");
  const [erro, setErro] = useState("");
  const [enviando, setEnviando] = useState(false);

  async function entrar(evento: FormEvent) {
    evento.preventDefault();
    setErro("");
    setEnviando(true);
    try {
      const acesso = await pedir<Acesso>("/api/acesso/mestre", {
        metodo: "POST",
        corpo: { senha },
      });
      aoEntrar(acesso.token);
    } catch (e) {
      setErro(e instanceof ErroApi ? e.message : "Não deu para entrar.");
      setEnviando(false);
    }
  }

  return (
    <main className="mx-auto flex min-h-dvh max-w-md flex-col justify-center gap-4 p-4">
      <h1>Painel do mestre</h1>
      <form onSubmit={entrar} className="flex flex-col gap-3">
        <Campo
          rotulo="Senha do mestre"
          type="password"
          required
          value={senha}
          onChange={(e) => setSenha(e.target.value)}
          autoComplete="current-password"
          dica="Aparece no terminal do servidor na primeira vez (ou em SENHA_MESTRE)."
        />
        {erro && <Aviso tom="perigo">{erro}</Aviso>}
        <Botao type="submit" variante="primario" disabled={enviando || !senha}>
          {enviando ? "Entrando…" : "Entrar"}
        </Botao>
      </form>
    </main>
  );
}
