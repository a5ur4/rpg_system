"use client";

import { Termo, useCatalogo } from "@/components/Explicacao";
import { Aviso, Cartao, Segmentos } from "@/components/ui";
import type { Atributo, MetodoAtributos, Previa } from "@/lib/api/tipos";
import { ATRIBUTOS, sinal } from "@/lib/ficha/formato";
import { SEM_BONUS } from "@/lib/montagem/passos";
import type { PropsDoPasso } from "./Passos";

export function PassoAtributos({ escolhas, mudar, previa }: PropsDoPasso) {
  const catalogo = useCatalogo();
  const { conjuntoPadrao, compraPontos, rolagem } = catalogo.regras.atributos;
  const metodo = escolhas.metodoAtributos ?? "conjunto-padrao";
  const base = escolhas.atributosBase;
  const custos = compraPontos.custos;
  const valoresDeCompra = Object.keys(custos).map(Number).sort((a, b) => a - b);
  const gastos = ATRIBUTOS.reduce((soma, a) => soma + (custos[String(base[a.id])] ?? 0), 0);
  const classe = catalogo.classes.get(escolhas.classeId ?? "");
  const antecedente = catalogo.antecedentes.get(escolhas.antecedenteId ?? "");

  function trocarMetodo(novo: MetodoAtributos) {
    const inicial = novo === "compra-pontos" ? valoresDeCompra[0] : null;
    mudar({
      ...escolhas,
      metodoAtributos: novo,
      atributosBase: Object.fromEntries(
        ATRIBUTOS.map((a) => [a.id, inicial]),
      ) as unknown as typeof base,
    });
  }

  function definir(atributo: Atributo, valor: number | null) {
    const novo = { ...base, [atributo]: valor };
    if (metodo === "conjunto-padrao" && valor !== null) {
      // Valor já usado em outro atributo: os dois trocam.
      const dono = ATRIBUTOS.find((a) => a.id !== atributo && base[a.id] === valor);
      if (dono) novo[dono.id] = base[atributo];
    }
    mudar({ ...escolhas, metodoAtributos: metodo, atributosBase: novo });
  }

  return (
    <>
      <p>
        Os <Termo id="termo:atributo">atributos</Termo> dizem no que você é bom. O{" "}
        <Termo id="termo:modificador">modificador</Termo> é o que você soma nos dados.
      </p>
      {classe && (
        <Aviso>
          Para {classe.nome}, o mais importante é{" "}
          <strong>
            {classe.atributosPrimarios
              .map((id) => ATRIBUTOS.find((a) => a.id === id)!.nome)
              .join(" e ")}
          </strong>
          .
        </Aviso>
      )}
      <Segmentos
        rotulo="Como definir os atributos"
        valor={metodo}
        aoMudar={trocarMetodo}
        opcoes={[
          { id: "conjunto-padrao", nome: "Conjunto padrão ★" },
          { id: "compra-pontos", nome: "Comprar pontos" },
          { id: "rolagem", nome: "Dados físicos" },
        ]}
      />
      {metodo === "conjunto-padrao" && (
        <p className="text-sm text-suave">
          Recomendado. Distribua {conjuntoPadrao.join(", ")}: cada número uma vez.
        </p>
      )}
      {metodo === "compra-pontos" && (
        <p role="status">
          Pontos: <strong>{compraPontos.pontos - gastos}</strong> de {compraPontos.pontos} para
          gastar. Números maiores custam mais.
        </p>
      )}
      {metodo === "rolagem" && (
        <p className="text-sm text-suave">
          Para cada atributo, role {rolagem.quantidade}
          {rolagem.dado}, descarte o menor e some os outros. Digite os seis totais.
        </p>
      )}

      <Cartao>
        <ul className="flex flex-col gap-3">
          {ATRIBUTOS.map((a) => {
            const final = previa?.derivados?.atributos[a.id];
            const mod = previa?.derivados?.modificadores[a.id];
            return (
              <li key={a.id} className="flex items-center gap-2">
                <div className="min-w-0 flex-1">
                  <Termo id={`atributo:${a.id}`} className="font-bold">
                    {a.nome}
                  </Termo>
                  <p className="text-sm text-suave">{a.para}</p>
                  {final !== undefined && mod !== undefined && (
                    <p className="text-sm">
                      Final: <strong>{final}</strong> ({sinal(mod)})
                    </p>
                  )}
                </div>
                {metodo === "rolagem" ? (
                  <input
                    className="campo w-20!"
                    aria-label={a.nome}
                    inputMode="numeric"
                    value={base[a.id] ?? ""}
                    onChange={(e) => {
                      const n = Number(e.target.value.replace(/\D/g, "").slice(0, 2));
                      definir(a.id, n || null);
                    }}
                    onBlur={() => {
                      // Fora de 3 a 18 não existe com 4d6: o servidor nem aceita.
                      const v = base[a.id];
                      if (v !== null && (v < 3 || v > 18)) definir(a.id, null);
                    }}
                  />
                ) : (
                  <select
                    className="campo w-24!"
                    aria-label={a.nome}
                    value={base[a.id] ?? ""}
                    onChange={(e) => definir(a.id, Number(e.target.value) || null)}
                  >
                    <option value="">—</option>
                    {(metodo === "compra-pontos" ? valoresDeCompra : conjuntoPadrao).map((v) => (
                      <option key={v} value={v}>
                        {v}
                        {metodo === "compra-pontos" ? ` (${custos[String(v)]} pt)` : ""}
                      </option>
                    ))}
                  </select>
                )}
              </li>
            );
          })}
        </ul>
      </Cartao>

      {antecedente ? (
        <Bonus escolhas={escolhas} mudar={mudar} permitidos={antecedente.atributos} />
      ) : (
        <Aviso>Escolha o antecedente para distribuir os bônus.</Aviso>
      )}
    </>
  );
}

function Bonus({
  escolhas,
  mudar,
  permitidos,
}: Pick<PropsDoPasso, "escolhas" | "mudar"> & { permitidos: Atributo[] }) {
  const bonus = escolhas.bonusAntecedente;
  const dois = permitidos.find((a) => bonus[a] === 2) ?? "";
  const um = permitidos.find((a) => bonus[a] === 1) ?? "";
  const osTres = permitidos.every((a) => bonus[a] === 1);
  const definir = (novo: Partial<typeof bonus>) =>
    mudar({ ...escolhas, bonusAntecedente: { ...SEM_BONUS, ...novo } });
  const nome = (id: Atributo) => ATRIBUTOS.find((a) => a.id === id)!.nome;

  const seletor = (rotulo: string, valor: string, aoMudar: (id: Atributo) => void) => (
    <label className="flex flex-col gap-1">
      {rotulo}
      <select
        className="campo"
        value={valor}
        onChange={(e) => aoMudar(e.target.value as Atributo)}
      >
        <option value="">—</option>
        {permitidos.map((a) => (
          <option key={a} value={a}>
            {nome(a)}
          </option>
        ))}
      </select>
    </label>
  );

  return (
    <Cartao titulo="Bônus do antecedente">
      <div className="flex flex-col gap-2">
        <Segmentos
          rotulo="Como dividir o bônus"
          valor={osTres ? "tres" : "dois"}
          aoMudar={(modo) =>
            definir(
              modo === "tres" ? Object.fromEntries(permitidos.map((a) => [a, 1])) : {},
            )
          }
          opcoes={[
            { id: "dois", nome: "+2 e +1" },
            { id: "tres", nome: "+1 nos três" },
          ]}
        />
        {osTres ? (
          <p>+1 em {permitidos.map(nome).join(", ")}.</p>
        ) : (
          <>
            {seletor("Recebe +2", dois, (id) =>
              definir({ ...(um && um !== id ? { [um]: 1 } : {}), [id]: 2 }),
            )}
            {seletor("Recebe +1", um, (id) =>
              definir({ ...(dois && dois !== id ? { [dois]: 2 } : {}), [id]: 1 }),
            )}
          </>
        )}
      </div>
    </Cartao>
  );
}

export function ResumoDaPrevia({ previa }: { previa: Previa }) {
  const d = previa.derivados;
  if (!d) return <p className="text-suave">Os números aparecem quando o básico estiver pronto.</p>;
  return (
    <div className="flex flex-col gap-2">
      <p className="flex flex-wrap gap-x-4 text-lg">
        <Termo id="termo:pv">PV {d.pvMaximo}</Termo>
        <Termo id="termo:ca">CA {d.ca}</Termo>
        <Termo id="termo:iniciativa">Iniciativa {sinal(d.iniciativa)}</Termo>
      </p>
      <ul className="grid grid-cols-3 gap-1">
        {ATRIBUTOS.map((a) => (
          <li key={a.id} className="rounded-lg border border-borda text-center">
            <Termo id={`atributo:${a.id}`} className="justify-center text-sm">
              {a.sigla}
            </Termo>
            <p>
              <strong>{d.atributos[a.id]}</strong> ({sinal(d.modificadores[a.id])})
            </p>
          </li>
        ))}
      </ul>
      {d.ataques.length > 0 && (
        <ul>
          {d.ataques.map((a) => (
            <li key={a.nome}>
              {a.nome}: ataque {sinal(a.bonus)}, dano {a.dano}
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}
