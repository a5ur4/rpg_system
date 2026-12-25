"use client";

import { useState, type FormEvent } from "react";
import type { ModoRolagem } from "@/lib/api/tipos";
import type { Motivo, Teste } from "@/lib/ficha/rolagens";
import { Termo } from "@/components/Explicacao";
import { Aviso, Botao, Folha, Segmentos } from "@/components/ui";
import { dado, resultadoValido, sinal } from "@/lib/ficha/formato";

export type Resultado = { resultados: number[]; total: number; virtual: boolean };

export type PedidoRolagem = {
  titulo: string;
  faces: number;
  /** 0 para dano fixo, sem dado. */
  quantidade: number;
  modificador: number;
  /** Dano: oferece dobrar os dados no acerto crítico. */
  dano?: boolean;
  cura?: boolean;
  /**
   * Teste de d20: a ficha sugere o modo pelas condições e desconta a Exaustão. Fora a
   * salvaguarda contra a morte, mostra o seletor de vantagem.
   */
  teste?: Teste;
  /** O que mais muda o modo (ex.: a armadura em Furtividade). */
  motivos?: Motivo[];
  /** Preenchidos pela ficha a partir das condições. */
  modoInicial?: ModoRolagem;
  falha?: string | null;
  notas?: string[];
  /**
   * Envio próprio (iniciativa, salvaguarda contra a morte). Sem ele, a rolagem vai para o
   * histórico da mesa. `resultados` nulo pede o dado virtual.
   */
  enviar?: (
    resultados: number[] | null,
    total: number | null,
    modo: ModoRolagem,
  ) => Promise<string | void>;
};

export function contar(resultados: number[], modo: ModoRolagem, modificador: number): number {
  if (modo === "vantagem") return Math.max(...resultados) + modificador;
  if (modo === "desvantagem") return Math.min(...resultados) + modificador;
  return resultados.reduce((soma, r) => soma + r, 0) + modificador;
}

type Props = {
  pedido: PedidoRolagem;
  virtualLiberado: boolean;
  /** Registra na mesa e devolve o que saiu. */
  registrar: (
    pedido: PedidoRolagem,
    modo: ModoRolagem,
    quantidade: number,
    resultados: number[] | null,
  ) => Promise<Resultado | string>;
  aoFechar: () => void;
};

export function FolhaDeRolagem({ pedido, virtualLiberado, registrar, aoFechar }: Props) {
  // Sem escolha do jogador, vale a sugestão, que acompanha as condições.
  const [escolhido, setModo] = useState<ModoRolagem | null>(null);
  const modo = escolhido ?? pedido.modoInicial ?? "normal";
  const semDado = pedido.quantidade === 0 || !!pedido.falha;
  const [critico, setCritico] = useState(false);
  const [digitados, setDigitados] = useState<string[]>([]);
  const [resposta, setResposta] = useState<Resultado | string | null>(null);
  const [erro, setErro] = useState("");
  const [enviando, setEnviando] = useState(false);

  const d20 = pedido.faces === 20 && pedido.quantidade === 1;
  const quantidade = Math.min(20, pedido.quantidade * (critico ? 2 : 1));
  const campos = modo === "normal" ? quantidade : 2;
  const valores = Array.from({ length: campos }, (_, i) =>
    resultadoValido(digitados[i] ?? "", pedido.faces),
  );
  const completos = valores.every((v) => v !== null);
  const total = completos ? contar(valores as number[], modo, pedido.modificador) : null;
  const usado =
    completos && d20
      ? contar(valores as number[], modo, 0)
      : null;

  async function enviar(resultados: number[] | null) {
    setErro("");
    setEnviando(true);
    try {
      setResposta(await registrar(pedido, modo, quantidade, resultados));
    } catch (e) {
      setErro(e instanceof Error ? e.message : "Não deu para registrar.");
    } finally {
      setEnviando(false);
    }
  }

  function registrarFisico(evento: FormEvent) {
    evento.preventDefault();
    if (completos) void enviar(valores as number[]);
    else setErro(`Digite o número que saiu no dado, de 1 a ${pedido.faces}.`);
  }

  return (
    <Folha titulo={pedido.titulo} aoFechar={aoFechar}>
      {pedido.falha ? (
        <Aviso tom="perigo">{pedido.falha} Avise o mestre.</Aviso>
      ) : pedido.quantidade === 0 ? (
        <p>
          Sem dado: {pedido.cura ? "a cura" : "o dano"} é <strong>{pedido.modificador}</strong>.
        </p>
      ) : (
        <p className="text-lg">
          Role{" "}
          <strong>
            {campos}d{pedido.faces}
          </strong>
          {modo === "vantagem" && " e fique com o maior"}
          {modo === "desvantagem" && " e fique com o menor"}
          {pedido.modificador !== 0 && (
            <>
              {modo === "normal" ? " e some " : "; some "}
              <strong>{sinal(pedido.modificador)}</strong>
            </>
          )}
          .
        </p>
      )}
      {pedido.notas?.map((nota) => (
        <Aviso key={nota}>{nota}</Aviso>
      ))}
      {pedido.teste && pedido.teste.tipo !== "morte" && !pedido.falha && (
        <>
          <Segmentos
            rotulo="Situação da rolagem"
            valor={modo}
            aoMudar={(novo) => {
              setModo(novo);
              setResposta(null);
              setErro("");
            }}
            opcoes={[
              { id: "normal", nome: "Normal" },
              { id: "vantagem", nome: "Vantagem" },
              { id: "desvantagem", nome: "Desvantagem" },
            ]}
          />
          <p className="flex gap-4 text-sm">
            <Termo id="termo:vantagem">O que é vantagem?</Termo>
          </p>
        </>
      )}
      {pedido.dano && pedido.quantidade > 0 && (
        <label className="flex min-h-11 items-center gap-2">
          <input
            type="checkbox"
            className="h-6 w-6"
            checked={critico}
            onChange={(e) => {
              setCritico(e.target.checked);
              setResposta(null);
              setErro("");
            }}
          />
          Acerto crítico (tirei 20 no ataque): dobrar os dados
        </label>
      )}

      {resposta === null && !semDado && (
        <form onSubmit={registrarFisico} noValidate className="flex flex-col gap-3">
          <div className="grid grid-cols-2 gap-2">
            {Array.from({ length: campos }, (_, i) => (
              <label key={i} className="flex flex-col gap-1 text-sm">
                {campos === 1 ? "O que saiu no dado" : `Dado ${i + 1}`}
                <input
                  className="campo text-center text-2xl!"
                  inputMode="numeric"
                  autoComplete="off"
                  value={digitados[i] ?? ""}
                  onChange={(e) => {
                    const copia = [...digitados];
                    copia[i] = e.target.value.replace(/\D/g, "").slice(0, 3);
                    setDigitados(copia);
                  }}
                />
              </label>
            ))}
          </div>
          <p role="status" className="text-center text-xl">
            {total === null ? (
              <span className="text-suave">O total aparece aqui.</span>
            ) : (
              <>
                Total: <strong className="text-3xl text-ouro">{total}</strong>
              </>
            )}
          </p>
          {usado === 20 && <Aviso tom="cura">20 no dado!</Aviso>}
          {usado === 1 && <Aviso tom="perigo">1 no dado.</Aviso>}
          <Botao type="submit" variante="primario" muda disabled={enviando}>
            Registrar na mesa
          </Botao>
          {virtualLiberado && (
            <Botao muda disabled={enviando} onClick={() => void enviar(null)}>
              🎲 Rolar dado virtual
            </Botao>
          )}
        </form>
      )}

      {erro && <Aviso tom="perigo">{erro}</Aviso>}
      {resposta !== null && (
        <Aviso tom="cura">
          {typeof resposta === "string" ? (
            resposta
          ) : (
            <>
              {resposta.virtual ? "Dado virtual" : "Registrado"}: {resposta.resultados.join(" e ")}.
              Total <strong className="text-2xl">{resposta.total}</strong>
              {d20 && contar(resposta.resultados, modo, 0) === 20 && " — 20 no dado!"}
              {d20 && contar(resposta.resultados, modo, 0) === 1 && " — 1 no dado."}
            </>
          )}
        </Aviso>
      )}
      {resposta !== null && (
        <Botao variante="primario" onClick={aoFechar}>
          Pronto
        </Botao>
      )}
    </Folha>
  );
}

/** O padrão: a rolagem entra no histórico que todos veem. */
export function novaRolagem(
  pedido: PedidoRolagem,
  modo: ModoRolagem,
  quantidade: number,
  resultados: number[] | null,
) {
  return {
    dado: dado(pedido.faces),
    quantidade: modo === "normal" ? quantidade : 1,
    modificador: pedido.modificador,
    modo,
    fonte: resultados ? ("fisico" as const) : ("virtual" as const),
    resultados,
    motivo: pedido.titulo,
    secreta: false,
  };
}
