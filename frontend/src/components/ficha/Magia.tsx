"use client";

import { useState } from "react";
import { Termo, useCatalogo } from "@/components/Explicacao";
import { Aviso, Botao, Folha } from "@/components/ui";
import { impedeAgir } from "@/lib/ficha/custos";
import { formatarDados, lerDados, nomeDoDano, sinal } from "@/lib/ficha/formato";
import { espacos, temArmadura, usoGratis } from "@/lib/ficha/sessao";
import { useFicha } from "./contexto";

/** Magias que mudam a CA: o app liga o efeito junto com a conjuração. */
const MUDAM_CA = ["armadura-arcana", "escudo-da-fe", "escudo-arcano"] as const;
/** O dado de `dano` é de um projétil só: a magia lança vários. */
const DARDOS: Record<string, number> = { "misseis-magicos": 3 };
type MagiaDeCA = (typeof MUDAM_CA)[number];

function mudaCA(id: string): id is MagiaDeCA {
  return (MUDAM_CA as readonly string[]).includes(id);
}

export function FolhaDeMagia({ magiaId, aoFechar }: { magiaId: string; aoFechar: () => void }) {
  const catalogo = useCatalogo();
  const { sessao, personagem, derivados, estado, acao, rolar } = useFicha();
  const magia = catalogo.magias.get(magiaId)!;
  const [alvo, setAlvo] = useState(personagem.id);
  const [feito, setFeito] = useState("");
  const [ocupado, setOcupado] = useState(false);
  const semAgir =
    estado.pvAtual === 0
      ? "Com 0 PV você não conjura."
      : impedeAgir(estado.condicoes)
        ? `${catalogo.condicoes.get(impedeAgir(estado.condicoes)!)?.nome}: você não conjura.`
        : null;

  const espaco = espacos(derivados, estado).find((e) => e.circulo === magia.circulo);
  const gratis = usoGratis(catalogo, derivados, estado, magiaId);
  const preparada = [...personagem.escolhas.magias, ...derivados.magiasConcedidas].includes(magiaId);
  const conjuracao = derivados.conjuracao;
  const outra = derivados.outrasConjuracoes[0];
  const nomeDoAlvo = sessao.grupo.find((p) => p.id === alvo)?.nome ?? "o aliado";
  const emMim = alvo === personagem.id;
  const armadura = magiaId === "armadura-arcana" && emMim && temArmadura(catalogo, estado.inventario);
  const concentrando = estado.concentracaoMagiaId
    ? catalogo.magias.get(estado.concentracaoMagiaId)
    : null;

  const temAtaque = /ataque(s)? mágico/i.test(magia.descricao);
  const temSalvaguarda = /salvaguarda de/i.test(magia.descricao);
  const somaModificador = /modificador/i.test(magia.descricao);
  const modificador = conjuracao ? derivados.modificadores[conjuracao.atributo] : 0;
  const dano = magia.dano ? lerDados(magia.dano) : null;
  const dardos = DARDOS[magia.id];
  const todos = dano &&
    dardos && {
      quantidade: dano.quantidade * dardos,
      faces: dano.faces,
      modificador: dano.modificador * dardos,
    };
  const cura = magia.cura ? lerDados(magia.cura) : null;
  const curaTotal = cura && {
    ...cura,
    modificador: cura.modificador + (somaModificador ? modificador : 0),
  };

  /** Liga o efeito, gasta o recurso e avisa o que aconteceu. */
  async function conjurar(custo: "espaco" | "gratis" | "nenhum") {
    setOcupado(true);
    const eu = personagem.id;
    const avisos: string[] = [];
    const passos: (() => Promise<boolean>)[] = [];
    // O efeito primeiro: se o servidor recusar, nada é gasto.
    if (mudaCA(magiaId) && emMim) {
      passos.push(() =>
        acao("personagem.ajuste-ca", {
          personagemId: eu,
          efeito: magiaId,
          ativo: true,
          conjuradorId: null,
          nome: null,
          origem: null,
          valor: null,
        }),
      );
      avisos.push("Sua CA já mudou.");
    } else {
      if (magia.concentracao) {
        passos.push(() => acao("personagem.concentracao", { personagemId: eu, magiaId }));
        avisos.push("Você está se concentrando nela.");
      }
      if (mudaCA(magiaId)) {
        avisos.push(`Peça para ${nomeDoAlvo} ligar o efeito na CA, na ficha dele (toque em CA).`);
      }
    }
    if (custo === "espaco") {
      passos.push(() =>
        acao("personagem.espaco-magia", {
          personagemId: eu,
          circulo: magia.circulo,
          quantidade: 1,
        }),
      );
      avisos.unshift("Gastou um espaço de magia.");
    } else if (custo === "gratis" && gratis) {
      passos.push(() =>
        acao("personagem.uso", { personagemId: eu, usoId: gratis.id, quantidade: 1 }),
      );
      avisos.unshift("Usou a conjuração grátis: nenhum espaço gasto.");
    }
    for (const passo of passos) {
      if (!(await passo())) {
        setOcupado(false);
        return;
      }
    }
    setFeito([`${magia.nome} conjurada.`, ...avisos].join(" "));
    setOcupado(false);
  }

  return (
    <Folha titulo={magia.nome} aoFechar={aoFechar}>
      <p>{magia.resumo}</p>
      <p className="text-sm text-suave">
        {magia.circulo ? `${magia.circulo}º círculo` : "Truque"} · {magia.tempoConjuracao} ·
        alcance {magia.alcance} · {magia.duracao}
        {magia.concentracao && " (concentração)"}
      </p>
      <Termo id={`magia:${magia.id}`}>Ler a regra completa</Termo>

      {(temAtaque || temSalvaguarda) && conjuracao && (
        <p>
          {temAtaque && (
            <>
              <Termo id="termo:ataque-magico">Ataque mágico</Termo> {sinal(conjuracao.bonusAtaque)}.{" "}
            </>
          )}
          {temSalvaguarda && (
            <>
              O alvo faz salvaguarda: <Termo id="termo:cd-magia">CD {conjuracao.cd}</Termo>.
            </>
          )}
          {outra && (
            <span className="block text-sm text-suave">
              Se a magia veio da espécie ou de um talento: ataque {sinal(outra.bonusAtaque)}, CD{" "}
              {outra.cd}.
            </span>
          )}
        </p>
      )}

      {mudaCA(magiaId) && magiaId !== "escudo-arcano" && (
        <label className="flex flex-col gap-1">
          Em quem?
          <select className="campo" value={alvo} onChange={(e) => setAlvo(e.target.value)}>
            <option value={personagem.id}>Em mim</option>
            {sessao.grupo
              .filter((p) => p.id !== personagem.id)
              .map((p) => (
                <option key={p.id} value={p.id}>
                  {p.nome}
                </option>
              ))}
          </select>
        </label>
      )}
      {armadura && (
        <Aviso tom="perigo">Armadura Arcana não vale em quem está vestindo armadura.</Aviso>
      )}
      {magia.concentracao && concentrando && (
        <Aviso>
          {concentrando.id !== magia.id
            ? `Isto encerra sua concentração em ${concentrando.nome}.`
            : `Conjurar de novo encerra o efeito anterior de ${magia.nome}.`}
        </Aviso>
      )}
      {semAgir && <Aviso tom="perigo">{semAgir}</Aviso>}

      {feito ? (
        <Aviso tom="cura">{feito}</Aviso>
      ) : magia.circulo === 0 ? (
        magia.concentracao ? (
          <Botao
            muda
            variante="primario"
            disabled={ocupado || !!semAgir}
            onClick={() => conjurar("nenhum")}
          >
            Conjurar (não gasta nada)
          </Botao>
        ) : (
          <p>
            <strong>Truque:</strong> não gasta nada.
          </p>
        )
      ) : (
        <>
          {!preparada && (
            <Aviso>Não está preparada: só dá para conjurar como ritual.</Aviso>
          )}
          {preparada && gratis && (
            <Botao
              muda
              variante="primario"
              disabled={ocupado || !!semAgir || armadura || gratis.livres < 1}
              onClick={() => conjurar("gratis")}
            >
              Usar sem gastar espaço (restam {gratis.livres})
            </Botao>
          )}
          {preparada && (
            <Botao
              muda
              variante={gratis?.livres ? "secundario" : "primario"}
              disabled={ocupado || !!semAgir || armadura || !espaco?.livres}
              onClick={() => conjurar("espaco")}
            >
              Gastar espaço de magia (restam {espaco?.livres ?? 0})
            </Botao>
          )}
          {magia.ritual && (
            <Botao muda disabled={ocupado || !!semAgir} onClick={() => conjurar("nenhum")}>
              Como ritual: +10 minutos, sem gastar
            </Botao>
          )}
        </>
      )}

      <div className="grid gap-2">
        {temAtaque && conjuracao && (
          <Botao
            onClick={() =>
              rolar({
                titulo: `Ataque: ${magia.nome}`,
                faces: 20,
                quantidade: 1,
                modificador: conjuracao.bonusAtaque,
                teste: { tipo: "ataque" },
              })
            }
          >
            Rolar ataque ({sinal(conjuracao.bonusAtaque)})
          </Botao>
        )}
        {todos && magia.tipoDano && (
          <>
            <p className="text-sm">
              Os dardos nunca erram: não há rolagem de ataque. No mesmo alvo, role tudo de uma
              vez; para dividir entre alvos, role um dardo de cada vez.
            </p>
            <Botao onClick={() => rolar({ titulo: `Dano: ${magia.nome}`, ...todos })}>
              Rolar dano dos {dardos} dardos ({formatarDados(todos)} {nomeDoDano(magia.tipoDano)})
            </Botao>
          </>
        )}
        {dano && magia.tipoDano && (
          <Botao
            onClick={() =>
              rolar({
                titulo: `${dardos ? "Um dardo" : "Dano"}: ${magia.nome}`,
                ...dano,
                // Só quem rola ataque tem acerto crítico.
                dano: temAtaque,
              })
            }
          >
            {dardos ? "Só um dardo" : "Rolar dano"} ({formatarDados(dano)}{" "}
            {nomeDoDano(magia.tipoDano)})
          </Botao>
        )}
        {curaTotal && (
          <Botao
            onClick={() =>
              rolar({
                titulo: `Cura: ${magia.nome}`,
                ...curaTotal,
                cura: true,
                notas: ["Some nos PV de quem recebeu: toque no PV e use Curar."],
              })
            }
          >
            Rolar cura ({formatarDados(curaTotal)})
          </Botao>
        )}
      </div>
    </Folha>
  );
}
