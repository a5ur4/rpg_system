"use client";

import { useEffect, useState } from "react";
import { ComTermos, Termo, useCatalogo } from "@/components/Explicacao";
import { Aviso, Botao, Carregando, Cartao, Confirmacao, Etiqueta, Folha } from "@/components/ui";
import { ErroApi, pedir } from "@/lib/api/cliente";
import type { Dificuldade, FichaSalva, Personagem } from "@/lib/api/tipos";
import { sinal } from "@/lib/ficha/formato";
import { escolhasVazias } from "@/lib/montagem/passos";
import { Montador } from "./Montador";
import { Personalizar } from "./Personalizar";

export type PropsDaMontagem = { token: string; aoSair: () => void };

const DIFICULDADES: Record<Dificuldade, string> = {
  facil: "Fácil de jogar",
  media: "Dificuldade média",
  dificil: "Para quem gosta de detalhes",
};

/** Sem ficha: os dois caminhos. Com rascunho: continua de onde parou. */
export function Montagem({
  personagem,
  ...props
}: PropsDaMontagem & { personagem: Personagem | null }) {
  if (!personagem) return <Inicio {...props} />;
  // Só os prontos trazem as dicas de turno.
  return personagem.escolhas.detalhes.noSeuTurno.length ? (
    <Personalizar key={personagem.id} personagem={personagem} {...props} />
  ) : (
    <Montador key={personagem.id} personagem={personagem} {...props} />
  );
}

function Inicio({ token, aoSair }: PropsDaMontagem) {
  const [vendo, setVendo] = useState<"inicio" | "prontos">("inicio");
  const [erro, setErro] = useState("");
  const [criando, setCriando] = useState(false);

  async function criar(corpo: object) {
    setErro("");
    setCriando(true);
    try {
      await pedir<FichaSalva>("/api/personagens", { metodo: "POST", corpo, token });
      // A ficha nova chega pelo tempo real e troca esta tela.
    } catch (e) {
      // 409: já existe (criada em outro aparelho); ela também chega pelo tempo real.
      if (!(e instanceof ErroApi && e.status === 409)) {
        setErro(e instanceof Error ? e.message : "Não deu para criar a ficha.");
      }
      setCriando(false);
    }
  }

  return (
    <main className="mx-auto flex max-w-xl flex-col gap-4 p-4">
      <h1>Monte o seu herói</h1>
      {erro && <Aviso tom="perigo">{erro}</Aviso>}
      {vendo === "prontos" ? (
        <Prontos
          token={token}
          criando={criando}
          aoEscolher={(prontoId) => criar({ prontoId })}
          aoVoltar={() => setVendo("inicio")}
        />
      ) : (
        <>
          <Cartao titulo="Herói pronto">
            <p className="mb-3">
              Recomendado na primeira vez: escolha um dos seis, mude o nome e o visual e jogue.
            </p>
            <Botao variante="primario" className="w-full" onClick={() => setVendo("prontos")}>
              Escolher um herói pronto
            </Botao>
          </Cartao>
          <Cartao titulo="Criar do zero">
            <p className="mb-3">
              Passo a passo, com sugestões. Leva uns 20 minutos e salva sozinho.
            </p>
            <Botao
              className="w-full"
              disabled={criando}
              onClick={() => criar({ escolhas: escolhasVazias() })}
            >
              Criar do zero
            </Botao>
          </Cartao>
          <Botao variante="fantasma" onClick={aoSair}>
            Sair
          </Botao>
        </>
      )}
    </main>
  );
}

function Prontos({
  token,
  criando,
  aoEscolher,
  aoVoltar,
}: {
  token: string;
  criando: boolean;
  aoEscolher: (id: string) => void;
  aoVoltar: () => void;
}) {
  const catalogo = useCatalogo();
  const [prontos, setProntos] = useState<Personagem[] | null>(null);
  const [erro, setErro] = useState("");
  const [vendo, setVendo] = useState<Personagem | null>(null);
  const [tentativa, setTentativa] = useState(0);

  useEffect(() => {
    pedir<Personagem[]>("/api/personagens/prontos", { token }).then(
      (lista) => {
        setErro("");
        setProntos(lista);
      },
      (e: Error) => setErro(e.message),
    );
  }, [token, tentativa]);

  const de = (p: Personagem) =>
    `${catalogo.especies.get(p.escolhas.especieId ?? "")?.nome} · ${catalogo.classes.get(p.escolhas.classeId ?? "")?.nome}`;

  return (
    <>
      <Botao variante="fantasma" className="self-start" onClick={aoVoltar}>
        ← Voltar
      </Botao>
      {erro && (
        <Aviso tom="perigo">
          {erro} <Botao onClick={() => setTentativa((t) => t + 1)}>Tentar de novo</Botao>
        </Aviso>
      )}
      {!prontos && !erro && <Carregando />}
      {prontos?.map((p) => (
        <Cartao key={p.id}>
          <h2>{p.escolhas.nome}</h2>
          <p className="text-suave">{de(p)}</p>
          {p.escolhas.detalhes.dificuldade && (
            <Etiqueta tom="ouro">{DIFICULDADES[p.escolhas.detalhes.dificuldade]}</Etiqueta>
          )}
          <p className="my-2">{p.escolhas.detalhes.conceito}</p>
          <p className="mb-2 text-sm">{p.escolhas.detalhes.papel}</p>
          <Botao
            className="w-full"
            aria-label={`Ver ${p.escolhas.nome}`}
            onClick={() => setVendo(p)}
          >
            Ver ficha
          </Botao>
        </Cartao>
      ))}
      {vendo?.derivados && (
        <Folha titulo={vendo.escolhas.nome} aoFechar={() => setVendo(null)}>
          <p>{vendo.escolhas.detalhes.conceito}</p>
          <p className="flex flex-wrap gap-x-4">
            <Termo id="termo:pv">PV {vendo.derivados.pvMaximo}</Termo>
            <Termo id="termo:ca">CA {vendo.derivados.ca}</Termo>
            <Termo id="termo:iniciativa">Iniciativa {sinal(vendo.derivados.iniciativa)}</Termo>
          </p>
          <ul>
            {vendo.derivados.ataques.map((a) => (
              <li key={a.nome}>
                {a.nome}: ataque {sinal(a.bonus)}, dano {a.dano}
              </li>
            ))}
          </ul>
          <h3>No seu turno, normalmente você…</h3>
          <ol className="list-decimal pl-5">
            {vendo.escolhas.detalhes.noSeuTurno.map((d) => (
              <li key={d}>
                <ComTermos texto={d} />
              </li>
            ))}
          </ol>
          <Botao variante="primario" disabled={criando} onClick={() => aoEscolher(vendo.id)}>
            Escolher {vendo.escolhas.nome}
          </Botao>
        </Folha>
      )}
    </>
  );
}

/** Apagar o rascunho e voltar aos dois caminhos. */
export function Recomecar({ id, token, rotulo }: { id: string; token: string; rotulo: string }) {
  const [confirmando, setConfirmando] = useState(false);
  const [erro, setErro] = useState("");
  return (
    <>
      <Botao variante="fantasma" onClick={() => setConfirmando(true)}>
        {rotulo}
      </Botao>
      {erro && <Aviso tom="perigo">{erro}</Aviso>}
      {confirmando && (
        <Confirmacao
          titulo="Apagar o rascunho?"
          confirmar="Apagar"
          perigo
          aoFechar={() => setConfirmando(false)}
          aoConfirmar={() => {
            localStorage.removeItem(`cripta.rascunho.${id}`);
            pedir(`/api/personagens/${id}`, { metodo: "DELETE", token }).catch((e: Error) =>
              setErro(e.message),
            );
          }}
        >
          <p>O que você montou até aqui se perde.</p>
        </Confirmacao>
      )}
    </>
  );
}
