"use client";

import { useState } from "react";
import { Termo, useCatalogo } from "@/components/Explicacao";
import { Condicoes } from "@/components/Condicoes";
import { Aviso, BarraDeVida, Botao, Cartao, Confirmacao, Folha } from "@/components/ui";
import type { TipoDescanso } from "@/lib/api/tipos";
import { resultadoValido } from "@/lib/ficha/formato";
import { magiasDe } from "@/lib/ficha/sessao";
import { useFicha } from "./contexto";

/** PV, condições, inspiração, concentração e descanso. */
export function FolhaDeVida({ aoFechar }: { aoFechar: () => void }) {
  const catalogo = useCatalogo();
  const { personagem, estado, acao, avisar } = useFicha();
  const [valor, setValor] = useState("");
  const [caindo, setCaindo] = useState(false);
  const [condicao, setCondicao] = useState("");
  const [descanso, setDescanso] = useState<TipoDescanso | null>(null);
  const maximo = personagem.pvMaximoEmVigor ?? 0;
  const id = personagem.id;
  const numero = Number(valor);

  async function aplicar(tipo: "dano" | "cura" | "temporario") {
    if (!valor) return avisar("Digite o número primeiro.");
    const ok =
      tipo === "dano"
        ? await acao("personagem.dano", {
            personagemId: id,
            valor: numero,
            critico: false,
            reduzMaximo: false,
          })
        : await acao(tipo === "cura" ? "personagem.cura" : "personagem.pv-temporario", {
            personagemId: id,
            valor: numero,
          });
    if (ok) setValor("");
  }

  function dano() {
    // Cair é o que não se desfaz com um toque.
    if (estado.pvAtual > 0 && numero >= estado.pvAtual + estado.pvTemporario) setCaindo(true);
    else void aplicar("dano");
  }

  return (
    <Folha titulo="Vida e condições" aoFechar={aoFechar}>
      <p className="text-center text-3xl">
        <strong data-testid="pv-grande">
          {estado.pvAtual}/{maximo}
        </strong>{" "}
        <Termo id="termo:pv" className="text-base">
          PV
        </Termo>
      </p>
      <BarraDeVida atual={estado.pvAtual} maximo={maximo} />
      {estado.pvTemporario > 0 && (
        <p>
          + {estado.pvTemporario} <Termo id="termo:pv-temporarios">PV temporários</Termo>
        </p>
      )}
      {estado.reducaoPvMaximo > 0 && (
        <Aviso tom="perigo">Seu máximo de PV está reduzido em {estado.reducaoPvMaximo}.</Aviso>
      )}
      <input
        className="campo text-center text-2xl!"
        aria-label="Quantos PV"
        placeholder="Quanto?"
        inputMode="numeric"
        value={valor}
        onChange={(e) => setValor(e.target.value.replace(/\D/g, "").slice(0, 3))}
      />
      <div className="grid grid-cols-3 gap-2">
        <Botao muda variante="perigo" className="px-1" onClick={() => (valor ? dano() : aplicar("dano"))}>
          − Dano
        </Botao>
        <Botao muda variante="cura" className="px-1" onClick={() => aplicar("cura")}>
          + Cura
        </Botao>
        <Botao muda className="px-1" onClick={() => aplicar("temporario")}>
          Temporários
        </Botao>
      </div>

      <Cartao titulo={<Termo id="termo:condicao">Condições</Termo>}>
        <Condicoes ids={estado.condicoes} />
        {!estado.condicoes.length && <p className="text-suave">Nenhuma.</p>}
        {[...new Set(estado.condicoes)].map((c) => (
          <Botao
            muda
            key={c}
            className="mt-2 w-full"
            onClick={() =>
              acao("personagem.condicao", { personagemId: id, condicaoId: c, ativa: false })
            }
          >
            {c === "caido" ? "Levantar (tirar Caído)" : `Tirar ${catalogo.condicoes.get(c)?.nome}`}
          </Botao>
        ))}
        <div className="mt-2 flex gap-2">
          <select
            className="campo"
            aria-label="Condição para adicionar"
            value={condicao}
            onChange={(e) => setCondicao(e.target.value)}
          >
            <option value="">Adicionar condição…</option>
            {catalogo.regras.condicoes.map((c) => (
              <option key={c.id} value={c.id}>
                {c.nome}
              </option>
            ))}
          </select>
          <Botao
            muda
            disabled={!condicao}
            onClick={async () => {
              const ok = await acao("personagem.condicao", {
                personagemId: id,
                condicaoId: condicao,
                ativa: true,
              });
              if (ok) setCondicao("");
            }}
          >
            Marcar
          </Botao>
        </div>
      </Cartao>

      <Cartao titulo={<Termo id="termo:inspiracao">Inspiração Heroica</Termo>}>
        <Botao
          muda
          className="w-full"
          aria-pressed={estado.inspiracao}
          onClick={() =>
            acao("personagem.inspiracao", { personagemId: id, inspiracao: !estado.inspiracao })
          }
        >
          {estado.inspiracao ? "✦ Você tem. Usar agora" : "Você não tem. O mestre me deu uma"}
        </Botao>
      </Cartao>

      {estado.concentracaoMagiaId && (
        <Cartao titulo={<Termo id="termo:concentracao">Concentração</Termo>}>
          <p className="mb-2">
            Em <strong>{catalogo.magias.get(estado.concentracaoMagiaId)?.nome}</strong>.
          </p>
          <Botao
            muda
            className="w-full"
            onClick={() => acao("personagem.concentracao", { personagemId: id, magiaId: null })}
          >
            Encerrar concentração
          </Botao>
        </Cartao>
      )}

      <Cartao titulo="Descansar">
        <div className="grid grid-cols-2 gap-2">
          <Botao onClick={() => setDescanso("curto")}>Descanso curto</Botao>
          <Botao onClick={() => setDescanso("longo")}>Descanso longo</Botao>
        </div>
        <p className="mt-2 text-sm">Só quando o mestre disser que dá.</p>
      </Cartao>

      {caindo && (
        <Confirmacao
          titulo="Cair a 0 PV?"
          confirmar="Sim, levei o dano"
          perigo
          muda
          aoFechar={() => setCaindo(false)}
          aoConfirmar={() => void aplicar("dano")}
        >
          <p>Com {numero} de dano você cai inconsciente. Confira o número.</p>
        </Confirmacao>
      )}
      {descanso === "longo" && (
        <Confirmacao
          titulo="Descanso longo?"
          confirmar="Descansar"
          muda
          aoFechar={() => setDescanso(null)}
          aoConfirmar={() =>
            void acao("personagem.descanso", {
              personagemId: id,
              tipo: "longo",
              resultados: [],
              virtuais: 0,
            })
          }
        >
          <p>Oito horas: volta tudo (PV, magias, habilidades e Dados de Vida).</p>
        </Confirmacao>
      )}
      {descanso === "curto" && <DescansoCurto aoFechar={() => setDescanso(null)} />}
    </Folha>
  );
}

function DescansoCurto({ aoFechar }: { aoFechar: () => void }) {
  const catalogo = useCatalogo();
  const { personagem, estado, derivados, sessao, acao } = useFicha();
  const faces = Number(
    catalogo.classes.get(personagem.escolhas.classeId ?? "")?.dadoDeVida.slice(1) ?? 8,
  );
  const restam = personagem.escolhas.nivel - estado.dadosVidaGastos;
  const [quantos, setQuantos] = useState(0);
  const [digitados, setDigitados] = useState<string[]>([]);
  const valores = Array.from({ length: quantos }, (_, i) =>
    resultadoValido(digitados[i] ?? "", faces),
  );
  const prontos = valores.every((v) => v !== null);

  async function descansar(virtual: boolean) {
    const ok = await acao("personagem.descanso", {
      personagemId: personagem.id,
      tipo: "curto",
      resultados: virtual ? [] : (valores as number[]),
      virtuais: virtual ? quantos : 0,
    });
    if (ok) aoFechar();
  }

  return (
    <Folha titulo="Descanso curto" aoFechar={aoFechar}>
      <p>
        Uma hora. Você tem <strong>{restam}</strong>{" "}
        <Termo id="termo:dados-de-vida">Dado(s) de Vida</Termo> (d{faces}). Cada um cura o resultado
        mais {derivados.modificadores.constituicao} (Constituição).
      </p>
      <label className="flex flex-col gap-1">
        Quantos dados gastar?
        <select
          className="campo"
          value={quantos}
          onChange={(e) => setQuantos(Number(e.target.value))}
        >
          {Array.from({ length: restam + 1 }, (_, i) => (
            <option key={i} value={i}>
              {i}
            </option>
          ))}
        </select>
      </label>
      {valores.map((_, i) => (
        <label key={i} className="flex flex-col gap-1">
          Resultado do d{faces} número {i + 1}
          <input
            className="campo"
            inputMode="numeric"
            value={digitados[i] ?? ""}
            onChange={(e) => {
              const copia = [...digitados];
              copia[i] = e.target.value.replace(/\D/g, "");
              setDigitados(copia);
            }}
          />
        </label>
      ))}
      <Botao muda variante="primario" disabled={!prontos} onClick={() => descansar(false)}>
        Descansar
      </Botao>
      {sessao.dadosVirtuais && quantos > 0 && (
        <Botao muda onClick={() => descansar(true)}>
          🎲 Rolar dados virtuais e descansar
        </Botao>
      )}
    </Folha>
  );
}

const DE_CA = [
  ["armadura-arcana", "Armadura Arcana"],
  ["escudo-da-fe", "Escudo da Fé"],
  ["escudo-arcano", "Escudo Arcano"],
] as const;

/** De onde vem a CA, e os efeitos de magia que dá para ligar e desligar. */
export function FolhaDeCA({ aoFechar }: { aoFechar: () => void }) {
  const catalogo = useCatalogo();
  const { sessao, personagem, derivados, estado, acao } = useFicha();
  const [conjurador, setConjurador] = useState(personagem.id);
  const minhas = magiasDe(catalogo, personagem).preparadas;

  const mudar = (
    efeito: (typeof DE_CA)[number][0] | "livre",
    ativo: boolean,
    quem: string | null = null,
    nome: string | null = null,
  ) =>
    acao("personagem.ajuste-ca", {
      personagemId: personagem.id,
      efeito,
      ativo,
      conjuradorId: quem,
      nome,
      origem: null,
      valor: null,
    });

  return (
    <Folha titulo="De onde vem a sua CA" aoFechar={aoFechar}>
      <p className="text-center text-3xl">
        <strong>{personagem.caEmVigor}</strong>{" "}
        <Termo id="termo:ca" className="text-base">
          CA
        </Termo>
      </p>
      <ul className="list-disc pl-5">
        <li>{derivados.ca} da ficha (armadura, escudo e Destreza)</li>
        {estado.ajustesCa.map((a) => (
          <li key={`${a.efeito}-${a.nome}`}>
            {a.base !== null ? `base ${a.base} + Destreza` : `${a.bonus > 0 ? "+" : ""}${a.bonus}`}:{" "}
            {a.nome} ({a.origem})
          </li>
        ))}
      </ul>
      {estado.ajustesCa
        .filter((a) => a.efeito !== "livre")
        .map((a) => (
          <Botao muda key={a.efeito} onClick={() => mudar(a.efeito, false)}>
            Desligar {a.nome}
          </Botao>
        ))}
      <Cartao titulo="Ligar um efeito">
        <p className="mb-2 text-sm text-suave">
          Só liga o efeito: o espaço de magia é gasto por quem conjura.
        </p>
        <label className="flex flex-col gap-1">
          Quem conjurou?
          <select
            className="campo"
            value={conjurador}
            onChange={(e) => setConjurador(e.target.value)}
          >
            <option value={personagem.id}>Eu</option>
            {sessao.grupo
              .filter((p) => p.id !== personagem.id)
              .map((p) => (
                <option key={p.id} value={p.id}>
                  {p.nome}
                </option>
              ))}
          </select>
        </label>
        {DE_CA.filter(
          ([id]) =>
            !estado.ajustesCa.some((a) => a.efeito === id) &&
            // O Escudo Arcano só protege quem conjura.
            (conjurador === personagem.id ? minhas.includes(id) : id !== "escudo-arcano"),
        ).map(([id, nome]) => (
          <Botao
            muda
            key={id}
            className="mt-2 w-full"
            onClick={() => mudar(id, true, conjurador === personagem.id ? null : conjurador)}
          >
            Ligar {nome}
          </Botao>
        ))}
      </Cartao>
    </Folha>
  );
}
