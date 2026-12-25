"use client";

import { useState } from "react";
import { Termo, useCatalogo } from "@/components/Explicacao";
import { Aviso, Botao, Cartao, Etiqueta } from "@/components/ui";
import type { AtaqueDaFicha } from "@/lib/ficha/sessao";
import { espacos, usos } from "@/lib/ficha/sessao";
import { formatarDados, lerDados, nomeDoDano, sinal } from "@/lib/ficha/formato";
import {
  empunhar,
  ehEscudo,
  escudoNaCa,
  guardarParaOEscudo,
  maosDemais,
} from "@/lib/ficha/maos";
import type { ItemInventario } from "@/lib/api/tipos";
import { useFicha } from "./contexto";

/** Pega ou guarda um item, respeitando as mãos. */
export function useEquipar() {
  const catalogo = useCatalogo();
  const { personagem, estado, acao, avisar } = useFicha();
  const mudar = (item: ItemInventario, equipado: boolean) =>
    acao("personagem.item", {
      personagemId: personagem.id,
      nome: item.nome,
      itemId: item.itemId,
      quantidade: 0,
      equipado,
    });
  return async (item: ItemInventario, equipado: boolean) => {
    if (!equipado) return mudar(item, false);
    if (ehEscudo(catalogo, item.itemId)) {
      for (const arma of guardarParaOEscudo(catalogo, estado.inventario)) {
        if (!(await mudar(arma, false))) return;
      }
      if (!(await mudar(item, true))) return;
      if (!escudoNaCa(personagem.escolhas.equipados, item.itemId!)) {
        avisar("A CA da ficha foi calculada sem o escudo: peça ao mestre o ajuste de +2.");
      }
      return;
    }
    const troca = empunhar(catalogo, estado.inventario, item);
    if (troca.erro !== undefined) return avisar(troca.erro);
    for (const outro of troca.guardar) {
      if (!(await mudar(outro, false))) return;
    }
    await mudar(item, true);
  };
}

export function CartaoDeAtaque({ ataque, armaId, item }: AtaqueDaFicha) {
  const { rolar, estado } = useFicha();
  const catalogo = useCatalogo();
  const equipar = useEquipar();
  const dano = lerDados(ataque.dano);
  const umaPorVez = maosDemais(catalogo, estado.inventario);
  return (
    <li className="rounded-lg border border-borda p-2">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <Termo id={`arma:${armaId}`} className="font-bold">
          {ataque.nome}
        </Termo>
        {!item || !item.quantidade ? (
          <Etiqueta>✕ Não está na mochila</Etiqueta>
        ) : item.equipado ? (
          <Etiqueta tom="ouro">{umaPorVez ? "⇄ À mão: uma por vez" : "✋ Na mão"}</Etiqueta>
        ) : (
          <Etiqueta>🎒 Guardada</Etiqueta>
        )}
      </div>
      <p>
        Ataque <strong>{sinal(ataque.bonus)}</strong> · dano <strong>{ataque.dano}</strong>{" "}
        {nomeDoDano(ataque.tipoDano)}
      </p>
      {ataque.observacao && <p className="text-sm text-suave">{ataque.observacao}</p>}
      <div className="mt-2 flex flex-wrap gap-2">
        <Botao
          className="flex-1"
          aria-label={`Atacar com ${ataque.nome}`}
          onClick={() =>
            rolar({
              titulo: `Ataque: ${ataque.nome}`,
              faces: 20,
              quantidade: 1,
              modificador: ataque.bonus,
              teste: { tipo: "ataque" },
            })
          }
        >
          Atacar
        </Botao>
        {dano && (
          <Botao
            className="flex-1"
            aria-label={`Dano de ${ataque.nome}`}
            onClick={() => rolar({ titulo: `Dano: ${ataque.nome}`, ...dano, dano: true })}
          >
            Dano {formatarDados(dano)}
          </Botao>
        )}
        {item && !!item.quantidade && (
          <Botao muda className="flex-1" onClick={() => equipar(item, !item.equipado)}>
            {item.equipado ? "Guardar" : "Pegar"}
          </Botao>
        )}
      </div>
    </li>
  );
}

export function EspacosDeMagia() {
  const { derivados, estado, personagem, acao } = useFicha();
  const lista = espacos(derivados, estado);
  if (!lista.length) return null;
  return (
    <>
      {lista.map((e) => (
        <div key={e.circulo} className="flex flex-wrap items-center justify-between gap-2">
          <div>
            <Termo id="termo:espaco-magia">Espaços de {e.circulo}º círculo</Termo>
            <p data-testid="espacos" aria-live="polite">
              <span aria-hidden className="text-xl text-arcano">
                {"●".repeat(e.livres)}
                {"○".repeat(e.total - e.livres)}
              </span>{" "}
              <strong>
                {e.livres} de {e.total}
              </strong>
            </p>
          </div>
          <div className="flex gap-2">
            <Botao
              muda
              aria-label="Gastar um espaço de magia"
              disabled={!e.livres}
              onClick={() =>
                acao("personagem.espaco-magia", {
                  personagemId: personagem.id,
                  circulo: e.circulo,
                  quantidade: 1,
                })
              }
            >
              Gastar
            </Botao>
            <Botao
              muda
              aria-label="Devolver um espaço de magia"
              disabled={e.livres === e.total}
              onClick={() =>
                acao("personagem.espaco-magia", {
                  personagemId: personagem.id,
                  circulo: e.circulo,
                  quantidade: -1,
                })
              }
            >
              Devolver
            </Botao>
          </div>
        </div>
      ))}
    </>
  );
}

export function ContadorDeUsos({ id }: { id: string }) {
  const { derivados, estado, personagem, acao } = useFicha();
  const uso = usos(derivados, estado).find((u) => u.id === id);
  if (!uso) return null;
  const mudar = (quantidade: number) =>
    acao("personagem.uso", { personagemId: personagem.id, usoId: id, quantidade });
  return (
    <div className="flex flex-wrap items-center justify-between gap-2">
      <p>
        <strong>
          {uso.livres} de {uso.maximo}
        </strong>{" "}
        <span className="text-sm text-suave">
          {uso.recuperaNoDescansoCurto
            ? `(recupera ${uso.recuperaNoDescansoCurto} no descanso curto)`
            : `(recupera no ${uso.recupera === "descanso-curto" ? "descanso curto" : "descanso longo"})`}
        </span>
      </p>
      <div className="flex gap-2">
        <Botao muda aria-label={`Usar ${uso.nome}`} disabled={!uso.livres} onClick={() => mudar(1)}>
          Usar
        </Botao>
        <Botao
          muda
          aria-label={`Devolver ${uso.nome}`}
          disabled={uso.livres === uso.maximo}
          onClick={() => mudar(-1)}
        >
          Devolver
        </Botao>
      </div>
      {/* O uso só é contado aqui; o espaço volta pelos espaços de magia. */}
      {id === "mago-recuperacao-arcana" && (
        <p className="w-full text-sm">
          “Usar” só marca o uso. Depois, em Ficha → Magias, toque em “Devolver” para recuperar o
          espaço de 1º círculo.
        </p>
      )}
    </div>
  );
}

export function TestesContraMorte() {
  const { estado, personagem, rolar, enviar, acao, obter } = useFicha();
  const [confirmando, setConfirmando] = useState(false);
  const { sucessos, falhas } = estado.testesContraMorte;
  const morto = falhas >= 3;
  const estavel = sucessos >= 3;

  function testar() {
    rolar({
      titulo: "Salvaguarda contra a morte",
      faces: 20,
      quantidade: 1,
      modificador: 0,
      teste: { tipo: "morte" },
      notas: ["Sem bônus: só o d20. Depois de registrar, só o mestre consegue desfazer."],
      enviar: async (resultados) => {
        await enviar("personagem.teste-morte", {
          personagemId: personagem.id,
          resultado: resultados?.[0] ?? null,
        });
        const depois = obter()?.personagem?.estado;
        if (!depois) return "Registrado.";
        if (depois.testesContraMorte.falhas >= 3) return "Três falhas. O personagem morreu.";
        if (depois.pvAtual > 0) return "20 no dado! Você volta a si com 1 PV.";
        if (depois.testesContraMorte.sucessos >= 3) return "Três sucessos: você está estável.";
        return `Registrado: ${depois.testesContraMorte.sucessos} sucesso(s) e ${depois.testesContraMorte.falhas} falha(s).`;
      },
    });
  }

  return (
    <Cartao titulo={morto ? "Morte" : "Você está com 0 PV"} className="border-perigo">
      {morto ? (
        <p>Três falhas: o personagem morreu. Fale com o mestre.</p>
      ) : (
        <>
          <p>
            Você está inconsciente.{" "}
            {estavel
              ? "Está estável: não precisa mais rolar."
              : "No começo de cada turno seu, role um d20 sem bônus: 10 ou mais é sucesso."}
          </p>
          <p>Qualquer cura levanta você.</p>
          <div className="my-2 flex flex-wrap gap-2">
            <Etiqueta tom="cura">
              ✓ Sucessos: {"●".repeat(sucessos)}
              {"○".repeat(3 - sucessos)} {sucessos} de 3
            </Etiqueta>
            <Etiqueta tom="perigo">
              ✕ Falhas: {"●".repeat(falhas)}
              {"○".repeat(3 - falhas)} {falhas} de 3
            </Etiqueta>
          </div>
          {!estavel && (
            <Botao variante="primario" className="w-full" onClick={testar}>
              Fazer a salvaguarda contra a morte
            </Botao>
          )}
          {!estavel && !confirmando && (
            <Botao className="mt-2 w-full" onClick={() => setConfirmando(true)}>
              Um aliado me estabilizou
            </Botao>
          )}
          {confirmando && !estavel && (
            <Aviso>
              <p className="mb-2">
                Precisa de um teste de Medicina CD 10 ou de um kit de curandeiro. Confirmar?
              </p>
              <Botao
                muda
                variante="primario"
                onClick={() => acao("personagem.estabilizar", { personagemId: personagem.id })}
              >
                Sim, estou estável
              </Botao>
            </Aviso>
          )}
          <p className="mt-2">
            <Termo id="termo:testes-morte">Como funciona?</Termo>
          </p>
        </>
      )}
    </Cartao>
  );
}
