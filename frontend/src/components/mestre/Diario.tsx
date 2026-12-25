"use client";

import { useState } from "react";
import { Botao, Cartao, Etiqueta, Segmentos } from "@/components/ui";
import type { Dado } from "@/lib/api/tipos";
import { inteiro, soNumero } from "@/lib/combate";
import { nomeDoDano } from "@/lib/ficha/formato";
import { secoesDoRoteiro } from "@/lib/mestre/textos";
import { Erro, useAcao, useMestre } from "./contexto";
import { Texto } from "./Texto";

type Parte = "registro" | "dados" | "regras" | "roteiro";

export function Diario() {
  const [parte, setParte] = useState<Parte>("registro");
  return (
    <div className="flex flex-col gap-3">
      <Segmentos
        rotulo="Parte do diário"
        valor={parte}
        aoMudar={setParte}
        opcoes={[
          { id: "registro", nome: "Registro da sessão" },
          { id: "dados", nome: "Dados" },
          { id: "regras", nome: "Consulta de regras" },
          { id: "roteiro", nome: "Roteiro completo" },
        ]}
      />
      {parte === "registro" && <Registro />}
      {parte === "dados" && <Dados />}
      {parte === "regras" && <Regras />}
      {parte === "roteiro" && <Roteiro />}
    </div>
  );
}

function Registro() {
  const { sessao } = useMestre();
  return (
    <Cartao titulo="Registro da sessão">
      {!sessao.registro.length && <p className="text-suave">Nada registrado.</p>}
      <ol className="flex flex-col gap-1">
        {[...sessao.registro].reverse().map((r) => (
          <li key={r.id}>
            <span className="text-sm text-suave">
              {new Date(r.criadoEm).toLocaleTimeString("pt-BR", {
                hour: "2-digit",
                minute: "2-digit",
              })}
            </span>{" "}
            {r.texto} {r.visibilidade === "mestre" && <Etiqueta>só você</Etiqueta>}
          </li>
        ))}
      </ol>
    </Cartao>
  );
}

const DADOS: Dado[] = ["d20", "d4", "d6", "d8", "d10", "d12", "d100"];

function Dados() {
  const { sessao, enviar } = useMestre();
  const [dado, setDado] = useState<Dado>("d20");
  const [quantidade, setQuantidade] = useState("1");
  const [modificador, setModificador] = useState("0");
  const [motivo, setMotivo] = useState("");
  const [fisico, setFisico] = useState("");
  const [secreta, setSecreta] = useState(true);
  const { erro, ocupado, rodar } = useAcao();

  async function rolar(virtual: boolean) {
    const ok = await rodar(async () => {
      const resultados = fisico.split(/[^0-9]+/).filter(Boolean).map(Number);
      if (!virtual && !resultados.length) throw new Error("Digite o que saiu no dado.");
      return enviar("dados.rolar", {
        dado,
        quantidade: virtual ? inteiro(quantidade || "1") : resultados.length,
        modificador: inteiro(modificador || "0", true),
        modo: "normal",
        fonte: virtual ? "virtual" : "fisico",
        resultados: virtual ? null : resultados,
        motivo,
        secreta,
      });
    });
    if (ok) setFisico("");
  }

  return (
    <>
      <Cartao titulo="Rolar">
        <div className="flex flex-wrap items-end gap-2">
          <label className="text-sm">
            Quantos
            <input
              className="campo w-20!"
              inputMode="numeric"
              value={quantidade}
              onChange={(e) => setQuantidade(soNumero(e.target.value, 2))}
            />
          </label>
          <label className="text-sm">
            Dado
            <select
              className="campo w-24!"
              value={dado}
              onChange={(e) => setDado(e.target.value as Dado)}
            >
              {DADOS.map((d) => (
                <option key={d}>{d}</option>
              ))}
            </select>
          </label>
          <label className="text-sm">
            Modificador
            <input
              className="campo w-24!"
              value={modificador}
              onChange={(e) => setModificador(soNumero(e.target.value, 3))}
            />
          </label>
          <label className="min-w-48 flex-1 text-sm">
            Para quê
            <input className="campo" value={motivo} maxLength={200} onChange={(e) => setMotivo(e.target.value)} />
          </label>
          <label className="flex min-h-11 items-center gap-1">
            <input type="checkbox" checked={secreta} onChange={(e) => setSecreta(e.target.checked)} />
            secreta
          </label>
        </div>
        <div className="mt-2 flex flex-wrap items-center gap-2">
          <Botao variante="primario" disabled={ocupado} onClick={() => rolar(true)}>
            🎲 Rolar virtual
          </Botao>
          <span>ou</span>
          <input
            className="campo w-40!"
            aria-label="Resultado do dado físico"
            placeholder="saiu no dado"
            value={fisico}
            onChange={(e) => setFisico(e.target.value)}
          />
          <Botao disabled={ocupado} onClick={() => rolar(false)}>
            Anotar
          </Botao>
        </div>
        <Erro texto={erro} />
      </Cartao>
      <Cartao titulo="Rolagens">
        <ul className="flex flex-col gap-1">
          {[...sessao.rolagens]
            .reverse()
            .slice(0, 30)
            .map((r) => (
              <li key={r.id}>
                <strong>{r.autorNome}</strong>
                {r.motivo && ` · ${r.motivo}`}: <strong>{r.total}</strong>{" "}
                <span className="text-sm text-suave">
                  ({r.resultados.join(", ")} em {r.dado}
                  {r.fonte === "virtual" ? ", virtual" : ""})
                </span>{" "}
                {r.secreta && <Etiqueta>secreta</Etiqueta>}
              </li>
            ))}
          {!sessao.rolagens.length && <li className="text-suave">Ninguém rolou ainda.</li>}
        </ul>
      </Cartao>
    </>
  );
}

const semAcento = (texto: string) =>
  texto
    .normalize("NFD")
    .replace(/[\u0300-\u036f]/g, "")
    .toLowerCase();

function Regras() {
  const { catalogo, roteiro } = useMestre();
  const [busca, setBusca] = useState("");
  const { condicoes, magias, glossario, armas, maestrias } = catalogo.regras;
  const comRegra = [
    ...condicoes.map((c) => ({ grupo: "Condição", nome: c.nome, texto: c.descricao })),
    ...magias.map((m) => ({ grupo: "Magia", nome: m.nome, texto: m.descricao })),
    ...maestrias.map((m) => ({ grupo: "Maestria", nome: m.nome, texto: m.descricao })),
    ...armas.map((a) => ({
      grupo: "Arma",
      nome: a.nome,
      texto: `Dano ${a.dano} ${nomeDoDano(a.tipoDano)}.`,
    })),
  ];
  // Do glossário, só o nome em inglês dos termos que não têm texto de regra.
  const nomes = new Set(comRegra.map((i) => i.nome));
  const itens = [
    ...comRegra,
    ...glossario
      .filter((g) => !nomes.has(g.nome))
      .map((g) => ({ grupo: "Termo", nome: g.nome, texto: `Em inglês: ${g.nomeOriginal}.` })),
  ];
  const termo = semAcento(busca.trim());
  const achados = termo ? itens.filter((i) => semAcento(i.nome).includes(termo)).slice(0, 30) : [];
  const rapida = secoesDoRoteiro(roteiro).find((s) => s.titulo === "Consulta rápida");

  return (
    <>
      <input
        className="campo"
        aria-label="Procurar nas regras"
        placeholder="Condição, magia, arma ou termo…"
        value={busca}
        onChange={(e) => setBusca(e.target.value)}
      />
      {termo && !achados.length && <p className="text-suave">Nada com esse nome.</p>}
      {achados.map((i) => (
        <Cartao key={`${i.grupo}:${i.nome}`} titulo={i.nome} acao={<Etiqueta>{i.grupo}</Etiqueta>}>
          <p>{i.texto}</p>
        </Cartao>
      ))}
      {!termo && rapida && (
        <Cartao titulo="Consulta rápida">
          <Texto>{rapida.corpo}</Texto>
        </Cartao>
      )}
      {!termo && (
        <Cartao titulo="Condições">
          <dl>
            {condicoes.map((c) => (
              <div key={c.id} className="mb-2">
                <dt className="font-bold">{c.nome}</dt>
                <dd className="text-sm">{c.resumo}</dd>
              </div>
            ))}
          </dl>
        </Cartao>
      )}
    </>
  );
}

function Roteiro() {
  const { roteiro } = useMestre();
  const secoes = secoesDoRoteiro(roteiro);
  const [escolhida, setEscolhida] = useState(0);
  if (!secoes.length) return <p>O roteiro (docs/aventura.md) não está neste computador.</p>;
  return (
    <Cartao titulo="Roteiro">
      <select
        className="campo"
        aria-label="Parte do roteiro"
        value={escolhida}
        onChange={(e) => setEscolhida(Number(e.target.value))}
      >
        {secoes.map((s, i) => (
          <option key={s.titulo} value={i}>
            {s.titulo}
          </option>
        ))}
      </select>
      <Texto>{secoes[escolhida].corpo}</Texto>
    </Cartao>
  );
}
