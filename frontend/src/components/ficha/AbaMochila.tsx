"use client";

import { useState } from "react";
import { Termo, useCatalogo } from "@/components/Explicacao";
import { Botao, Cartao, Confirmacao, Etiqueta } from "@/components/ui";
import type { ItemInventario } from "@/lib/api/tipos";
import { nomeDeItem } from "@/lib/ficha/catalogo";
import { lerDados } from "@/lib/ficha/formato";
import { escudoNaCa, maosDemais } from "@/lib/ficha/maos";
import { useFicha } from "./contexto";
import { useEquipar } from "./partes";

export function AbaMochila() {
  const catalogo = useCatalogo();
  const { personagem, estado, acao, rolar, avisar } = useFicha();
  const equipar = useEquipar();
  const [removendo, setRemovendo] = useState<ItemInventario | null>(null);
  const [novo, setNovo] = useState("");
  const [moedas, setMoedas] = useState("");

  const mudar = (item: { nome: string; itemId: string | null }, quantidade: number) =>
    acao("personagem.item", {
      personagemId: personagem.id,
      nome: item.nome,
      itemId: item.itemId,
      quantidade,
      equipado: null,
    });

  const tipoDe = (id: string | null) =>
    !id
      ? null
      : catalogo.armas.has(id)
        ? "arma"
        : catalogo.armaduras.has(id)
          ? "armadura"
          : "item";

  async function beber(item: ItemInventario) {
    const cura = lerDados(catalogo.itens.get(item.itemId!)!.cura!);
    if (!(await mudar(item, -1)) || !cura) return;
    rolar({
      titulo: `Cura: ${item.nome}`,
      ...cura,
      cura: true,
      notas: ["Some o resultado nos PV de quem bebeu: toque no PV e use Curar."],
    });
  }

  async function adicionar() {
    const nome = novo.trim();
    if (!nome) return avisar("Escreva o nome do item.");
    const conhecido = [...catalogo.armas.values(), ...catalogo.armaduras.values(), ...catalogo.itens.values()].find(
      (x) => x.nome.toLowerCase() === nome.toLowerCase(),
    );
    const existente = estado.inventario.find((i) => i.nome.toLowerCase() === nome.toLowerCase());
    const alvo = existente ?? {
      nome: conhecido ? nomeDeItem(catalogo, conhecido.id) : nome,
      itemId: conhecido?.id ?? null,
    };
    if (await mudar(alvo, 1)) setNovo("");
  }

  async function ouro(sinalDaConta: 1 | -1) {
    const valor = Number(moedas);
    if (!valor) return avisar("Digite quantas moedas.");
    // O limite de uma anotação no servidor.
    if (valor > 9999) return avisar("Anote no máximo 9999 moedas por vez.");
    const ok = await acao("personagem.ouro", {
      personagemId: personagem.id,
      quantidade: sinalDaConta * valor,
    });
    if (ok) setMoedas("");
  }

  return (
    <div className="flex flex-col gap-3">
      <Cartao titulo="Mochila">
        <ul className="flex flex-col gap-2">
          {estado.inventario.map((item) => {
            const tipo = tipoDe(item.itemId);
            const ehArma = tipo === "arma";
            const escudo = item.itemId
              ? catalogo.armaduras.get(item.itemId)?.categoria === "escudo"
              : false;
            const pocao = item.itemId ? catalogo.itens.get(item.itemId)?.cura : null;
            return (
              <li key={`${item.itemId}-${item.nome}`} className="rounded-lg border border-borda p-2">
                <div className="flex flex-wrap items-center justify-between gap-2">
                  {tipo ? (
                    <Termo id={`${tipo}:${item.itemId}`} className="font-bold">
                      {item.nome}
                    </Termo>
                  ) : (
                    <strong>{item.nome}</strong>
                  )}
                  <span>× {item.quantidade}</span>
                  {item.equipado && (
                    <Etiqueta tom="ouro">
                      {!ehArma
                        ? "✓ Em uso"
                        : maosDemais(catalogo, estado.inventario)
                          ? "⇄ À mão: uma por vez"
                          : "✋ Na mão"}
                    </Etiqueta>
                  )}
                </div>
                <div className="mt-1 flex flex-wrap gap-2">
                  <Botao
                    muda
                    aria-label={`Menos um: ${item.nome}`}
                    onClick={() => (item.quantidade <= 1 ? setRemovendo(item) : mudar(item, -1))}
                  >
                    −1
                  </Botao>
                  <Botao muda aria-label={`Mais um: ${item.nome}`} onClick={() => mudar(item, 1)}>
                    +1
                  </Botao>
                  {(ehArma || (escudo && !item.equipado)) && (
                    <Botao muda className="flex-1" onClick={() => equipar(item, !item.equipado)}>
                      {item.equipado ? "Guardar" : "Pegar"}
                    </Botao>
                  )}
                  {pocao && (
                    <Botao muda variante="cura" className="flex-1" onClick={() => beber(item)}>
                      Beber
                    </Botao>
                  )}
                </div>
                {tipo === "armadura" && item.equipado && (
                  <p className="text-sm text-suave">
                    {escudo && !escudoNaCa(personagem.escolhas.equipados, item.itemId!)
                      ? "Não conta na CA da ficha: peça ao mestre o ajuste de +2."
                      : "Já conta na sua CA. Para tirar, fale com o mestre."}
                  </p>
                )}
              </li>
            );
          })}
        </ul>
        <div className="mt-3 flex gap-2">
          <input
            className="campo"
            aria-label="Nome do item novo"
            placeholder="Achou algo? Nome do item"
            value={novo}
            maxLength={80}
            onChange={(e) => setNovo(e.target.value)}
          />
          <Botao muda onClick={adicionar}>
            Adicionar item
          </Botao>
        </div>
      </Cartao>
      <Cartao titulo={<Termo id="termo:po">Ouro</Termo>}>
        <p className="mb-2 text-2xl">
          <strong>{estado.pecasDeOuro}</strong> PO
        </p>
        <div className="flex gap-2">
          <input
            className="campo"
            aria-label="Quantas peças de ouro"
            inputMode="numeric"
            value={moedas}
            onChange={(e) => setMoedas(e.target.value.replace(/\D/g, "").slice(0, 6))}
          />
          <Botao muda onClick={() => ouro(1)}>
            Ganhei
          </Botao>
          <Botao muda onClick={() => ouro(-1)}>
            Gastei
          </Botao>
        </div>
      </Cartao>
      {removendo && (
        <Confirmacao
          titulo="Tirar da mochila?"
          confirmar="Tirar"
          perigo
          muda
          aoFechar={() => setRemovendo(null)}
          aoConfirmar={() => void mudar(removendo, -removendo.quantidade)}
        >
          <p>
            É o último: <strong>{removendo.nome}</strong> sai da mochila.
          </p>
        </Confirmacao>
      )}
    </div>
  );
}
