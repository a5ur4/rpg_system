"use client";

import { useEffect, useMemo, useRef, useState, type ReactNode } from "react";
import { renderSVG } from "uqr";
import { urlDaImagem, urlDoRetrato } from "@/lib/api/cliente";
import type {
  CombatentePublico,
  Destaque,
  ImagemPublica,
  PersonagemResumo,
  SalaDeJogo,
  SessaoTelao,
} from "@/lib/api/tipos";
import { ESTADOS } from "@/lib/combate";
import { cx } from "@/components/ui";

/** O telão é desenhado em 1920×1080 e reduzido (ou ampliado) para caber onde estiver. */
const LARGURA = 1920;
const ALTURA = 1080;

/**
 * Tudo o que o telão mostra, a partir da visão pública. Serve à tela do telão e à prévia do
 * painel, que por isso mostram exatamente a mesma coisa.
 */
export function Cena({
  sessao,
  entrada,
  condicoes,
}: {
  sessao: SessaoTelao;
  entrada: SalaDeJogo | null;
  /** Id da condição -> nome. Sem isso, vai o id. */
  condicoes?: Map<string, { nome: string }>;
}) {
  const caixa = useRef<HTMLDivElement>(null);
  const [escala, setEscala] = useState(0);
  useEffect(() => {
    const elemento = caixa.current;
    if (!elemento) return;
    const medir = () =>
      setEscala(Math.min(elemento.clientWidth / LARGURA, elemento.clientHeight / ALTURA) || 1);
    medir();
    if (typeof ResizeObserver === "undefined") return;
    const observador = new ResizeObserver(medir);
    observador.observe(elemento);
    return () => observador.disconnect();
  }, []);

  const { modo, imagemTelao, destaque } = sessao;
  // Muda a cada troca do que se vê, para a transição suave.
  const chave = [modo, imagemTelao?.url, destaque?.id, modo === "cenario" && sessao.salaAtual?.nome]
    .filter(Boolean)
    .join("|");

  return (
    <div ref={caixa} className="relative h-full w-full overflow-hidden bg-fundo">
      <div
        className="absolute top-1/2 left-1/2 overflow-hidden"
        style={{
          width: LARGURA,
          height: ALTURA,
          transform: `translate(-50%, -50%) scale(${escala})`,
          visibility: escala ? "visible" : "hidden",
        }}
      >
        <div
          key={chave}
          data-testid="cena"
          data-modo={modo}
          className="surge h-full w-full bg-[radial-gradient(ellipse_at_top,#3a2b16_0%,var(--color-fundo)_70%)]"
        >
          {modo === "espera" && <Espera sessao={sessao} entrada={entrada} />}
          {modo === "cenario" && (
            <Quadro
              imagem={imagemTelao}
              nome={sessao.salaAtual?.nome ?? "A Cripta do Último Juramento"}
              rotulo={sessao.salaAtual ? "Vocês estão em" : ""}
            />
          )}
          {modo === "imagem" &&
            (destaque ? (
              <Cartao destaque={destaque} />
            ) : (
              <Quadro imagem={imagemTelao} nome={imagemTelao?.titulo ?? ""} />
            ))}
          {modo === "mapa" && (
            <Quadro imagem={imagemTelao} nome={imagemTelao?.titulo ?? "Mapa"} mapa />
          )}
          {modo === "combate" && <Combate sessao={sessao} condicoes={condicoes} />}
        </div>
        {sessao.situacao === "pausada" && (
          <p className="absolute top-10 right-10 rounded-2xl border-4 border-ouro bg-fundo px-10 py-4 font-titulo text-6xl text-ouro">
            ⏸ Pausa
          </p>
        )}
      </div>
    </div>
  );
}

/** Imagem da API inteira (sem cortar o assunto) sobre ela mesma desfocada. */
function Figura({ imagem, className }: { imagem: ImagemPublica; className?: string }) {
  const url = urlDaImagem(imagem.url);
  return (
    <div className={cx("relative overflow-hidden", className)}>
      {/* eslint-disable-next-line @next/next/no-img-element */}
      <img
        src={url}
        alt=""
        aria-hidden
        className="absolute inset-0 h-full w-full scale-110 object-cover opacity-30 blur-2xl"
      />
      {/* eslint-disable-next-line @next/next/no-img-element */}
      <img src={url} alt={imagem.titulo} className="relative h-full w-full object-contain" />
    </div>
  );
}

function Enfeite() {
  return (
    <p aria-hidden className="text-5xl tracking-[1.5em] text-ouro">
      ⚜ ✦ ⚜
    </p>
  );
}

/** Imagem em tela cheia com o nome embaixo; sem imagem, um cartaz com o nome. */
function Quadro({
  imagem,
  nome,
  rotulo,
  mapa,
}: {
  imagem: ImagemPublica | null;
  nome: string;
  rotulo?: string;
  mapa?: boolean;
}) {
  if (!imagem) {
    return (
      <div className="m-16 flex h-[952px] flex-col items-center justify-center gap-12 rounded-3xl border-8 border-double border-ouro p-16 text-center">
        <Enfeite />
        {rotulo && <p className="text-5xl text-suave">{rotulo}</p>}
        <h1 className="text-[120px]! leading-tight">{nome}</h1>
        {mapa && <p className="text-4xl text-suave">O mapa ainda não foi desenhado.</p>}
        <Enfeite />
      </div>
    );
  }
  return (
    <div className="relative h-full w-full">
      <Figura imagem={imagem} className="h-full w-full" />
      {nome && (
        <div className="absolute inset-x-0 bottom-0 bg-gradient-to-t from-black/90 to-transparent px-16 pt-32 pb-10 text-center">
          {rotulo && <p className="text-4xl text-suave">{rotulo}</p>}
          <h1 className="text-7xl!">{nome}</h1>
        </div>
      )}
    </div>
  );
}

/** Monstro, NPC, personagem, pista, sala ou imagem avulsa, com ou sem arquivo. */
function Cartao({ destaque }: { destaque: Destaque }) {
  const { tipo, nome, texto, imagem } = destaque;
  if (tipo === "cenario" || tipo === "imagem") return <Quadro imagem={imagem} nome={nome} />;
  if (tipo === "pista") {
    return (
      <div className="m-16 flex h-[952px] flex-col items-center justify-center gap-12 rounded-3xl border-8 border-double border-ouro p-24 text-center">
        <p className="font-titulo text-6xl text-ouro">📜 Uma pista</p>
        <p className={cx("leading-snug", texto.length > 220 ? "text-5xl" : "text-6xl")}>{texto}</p>
        <Enfeite />
      </div>
    );
  }
  return (
    <div className="flex h-full w-full items-stretch gap-16 p-16">
      {imagem ? (
        <Figura imagem={imagem} className="w-[860px] shrink-0 rounded-3xl border-4 border-ouro" />
      ) : (
        <div
          aria-hidden
          className="flex w-[760px] shrink-0 flex-col items-center justify-center gap-10 rounded-3xl border-8 border-double border-ouro bg-superficie"
        >
          <span className="flex h-[420px] w-[420px] items-center justify-center rounded-full border-8 border-ouro font-titulo text-[220px] text-ouro">
            {nome.charAt(0).toUpperCase()}
          </span>
          <Enfeite />
        </div>
      )}
      <div className="flex min-w-0 flex-1 flex-col justify-center gap-10">
        <h1 className="text-[96px]! leading-tight">{nome}</h1>
        {texto && <p className="text-5xl leading-snug">{texto}</p>}
      </div>
    </div>
  );
}

/** `inteiro`: o retrato todo, sem o corte redondo (no combate, o rosto tem de aparecer). */
function Medalha({
  url,
  nome,
  tamanho,
  inteiro,
}: {
  url: string | null;
  nome: string;
  tamanho: number;
  inteiro?: boolean;
}) {
  const estilo = { width: tamanho, height: tamanho };
  const classe = "shrink-0 rounded-full border-4 border-ouro";
  if (url) {
    return (
      // eslint-disable-next-line @next/next/no-img-element
      <img
        src={url}
        alt=""
        className={cx(
          "shrink-0 border-4 border-ouro",
          inteiro ? "rounded-2xl bg-fundo object-contain" : "rounded-full object-cover object-top",
        )}
        style={estilo}
      />
    );
  }
  return (
    <span
      aria-hidden
      className={cx(classe, "flex items-center justify-center bg-realce font-titulo")}
      style={{ ...estilo, fontSize: tamanho * 0.45 }}
    >
      {nome.trim().charAt(0).toUpperCase() || "?"}
    </span>
  );
}

function Espera({ sessao, entrada }: { sessao: SessaoTelao; entrada: SalaDeJogo | null }) {
  const qr = useMemo(
    () => (entrada ? renderSVG(entrada.urlJogadores, { border: 2 }) : ""),
    [entrada],
  );
  return (
    <div className="flex h-full flex-col gap-10 p-16">
      <div className="flex min-h-0 flex-1 items-center gap-20">
        <div className="flex min-w-0 flex-1 flex-col gap-8">
          <h1 className="text-[88px]! leading-tight">A Cripta do Último Juramento</h1>
          {entrada ? (
            <>
              <p className="text-5xl">Entre pelo celular, no mesmo Wi-Fi:</p>
              <p className="text-4xl break-all text-suave" data-testid="endereco">
                {entrada.urlJogadores.split("?")[0]}
              </p>
              <p className="text-5xl">
                Código{" "}
                <strong
                  data-testid="codigo"
                  className="font-titulo text-[110px] tracking-widest text-ouro"
                >
                  {entrada.codigo}
                </strong>
              </p>
            </>
          ) : (
            <p className="text-5xl text-suave">Preparando a mesa…</p>
          )}
        </div>
        {qr && (
          <div
            role="img"
            aria-label="QR code para entrar pelo celular"
            className="h-[620px] w-[620px] shrink-0 rounded-3xl bg-white p-6 [&>svg]:h-full [&>svg]:w-full"
            // SVG gerado aqui mesmo, a partir do endereço que o servidor mandou.
            dangerouslySetInnerHTML={{ __html: qr }}
          />
        )}
      </div>
      <Herois grupo={sessao.grupo} />
    </div>
  );
}

function Herois({ grupo }: { grupo: PersonagemResumo[] }) {
  if (!grupo.length) return null;
  return (
    <ul className="flex flex-wrap justify-center gap-12">
      {grupo.slice(0, 6).map((p) => (
        <li key={p.id} className="flex items-center gap-5">
          <Medalha
            url={p.retratoImagemId ? urlDoRetrato(p.retratoImagemId) : null}
            nome={p.nome}
            tamanho={120}
          />
          <p className="text-4xl">
            <strong>{p.nome || "Sem nome"}</strong>
            {p.jogador && <span className="block text-3xl text-suave">{p.jogador}</span>}
          </p>
        </li>
      ))}
    </ul>
  );
}

const TOM_DO_ESTADO = {
  ileso: "border-cura bg-cura-fundo",
  ferido: "border-ouro bg-ouro-fundo",
  "muito-ferido": "border-perigo bg-perigo-fundo",
  derrotado: "border-borda bg-realce",
};

function Combate({
  sessao,
  condicoes,
}: {
  sessao: SessaoTelao;
  condicoes?: Map<string, { nome: string }>;
}) {
  const { iniciativa, turnoCombatenteId, rodada, grupo } = sessao;
  if (!rodada) return <Quadro imagem={null} nome="Sem combate agora" />;
  const vez = iniciativa.find((c) => c.id === turnoCombatenteId);
  // Cabem todos na tela: com muitos, mais colunas e linhas mais baixas. O nome nunca é
  // cortado: quebra em linhas, e a letra diminui quando há pouco espaço.
  const colunas = iniciativa.length > 16 ? 3 : iniciativa.length > 7 ? 2 : 1;
  const apertado = colunas === 3;
  const porColuna = Math.ceil(iniciativa.length / colunas) || 1;
  const linha = Math.min(132, Math.floor((870 - (porColuna - 1) * 12) / porColuna));
  const letra = (nome: string) => {
    if (apertado) return nome.length > 20 ? 22 : 26;
    const base = linha >= 118 ? 36 : linha >= 100 ? 30 : 26;
    return nome.length > 40 ? 24 : nome.length > 28 ? Math.min(base, 30) : base;
  };
  const retrato = (c: CombatentePublico, miniatura = true) =>
    c.imagemId ? urlDoRetrato(c.imagemId, miniatura) : null;
  const nomesDe = (c: CombatentePublico) => {
    const pv = grupo.find((p) => p.id === c.personagemId);
    const caido = pv?.pvAtual === 0 ? ["0 PV"] : [];
    const nomes = [...new Set(c.condicoes)].map((id) => condicoes?.get(id)?.nome ?? id);
    return [...caido, ...nomes];
  };

  return (
    <div className="flex h-full gap-12 p-12">
      <div className={cx("flex min-w-0 flex-col gap-6", apertado ? "flex-[4]" : "flex-[5]")}>
        <h1 className="text-7xl!">Combate · Rodada {rodada}</h1>
        <ol
          className="grid grid-flow-col content-start gap-3"
          style={{
            gridTemplateRows: `repeat(${porColuna}, ${linha}px)`,
            gridTemplateColumns: `repeat(${colunas}, minmax(0, 1fr))`,
          }}
        >
          {iniciativa.map((c) => {
            const daVez = c.id === turnoCombatenteId;
            const nomes = nomesDe(c);
            return (
              <li
                key={c.id}
                aria-current={daVez || undefined}
                className={cx(
                  "flex items-center overflow-hidden rounded-2xl border-4",
                  apertado ? "gap-2 px-2" : "gap-4 px-4",
                  daVez ? "border-ouro bg-ouro-fundo" : "border-borda bg-superficie",
                  c.estado === "derrotado" && "opacity-50",
                )}
              >
                <span
                  className={cx(
                    "shrink-0 text-center font-titulo whitespace-nowrap text-ouro",
                    apertado ? "w-14 text-4xl" : "w-[4.5rem] text-5xl",
                  )}
                >
                  {c.aguardandoIniciativa ? "…" : c.iniciativa}
                </span>
                <Medalha
                  url={retrato(c)}
                  nome={c.nome}
                  tamanho={Math.min(apertado ? 56 : 96, linha - 16)}
                  inteiro
                />
                <span className="flex min-w-0 flex-1 flex-col gap-1">
                  <strong
                    className="block leading-[1.1] break-words"
                    style={{ fontSize: letra(c.nome) }}
                  >
                    {c.nome}
                  </strong>
                  {(c.estado || nomes.length > 0) && (
                    <span
                      className={cx(
                        "flex min-w-0 items-center gap-3 leading-tight",
                        apertado ? "text-[20px]" : "text-[24px]",
                      )}
                    >
                      {c.estado && (
                        <span
                          className={cx(
                            "shrink-0 rounded-lg border-2 px-2 font-bold",
                            TOM_DO_ESTADO[c.estado],
                          )}
                        >
                          {ESTADOS[c.estado]}
                        </span>
                      )}
                      {nomes.length > 0 && (
                        <span
                          className="min-w-0 flex-1 text-perigo"
                          // Muitas condições: letra menor, para caberem todas na linha.
                          style={nomes.join().length > 45 ? { fontSize: 18 } : undefined}
                        >
                          ⚠ {nomes.join(", ")}
                        </span>
                      )}
                    </span>
                  )}
                </span>
              </li>
            );
          })}
        </ol>
      </div>
      <div className="flex min-w-0 flex-[2] flex-col items-center justify-center gap-8 text-center">
        {vez ? (
          <>
            <p className="text-5xl text-suave">É a vez de</p>
            <Medalha url={retrato(vez, false)} nome={vez.nome} tamanho={460} inteiro />
            <p
              className="max-w-full font-titulo text-6xl leading-tight break-words text-ouro"
              data-testid="vez"
            >
              {vez.nome}
            </p>
            {vez.estado && <p className="text-4xl">{ESTADOS[vez.estado]}</p>}
          </>
        ) : (
          <p className="text-5xl text-suave">
            {iniciativa.some((c) => c.aguardandoIniciativa)
              ? "Aguardando a iniciativa…"
              : rodada === 1 && !turnoCombatenteId
                ? "Preparem-se!"
                : ""}
          </p>
        )}
      </div>
    </div>
  );
}

export function Moldura({ children }: { children: ReactNode }) {
  return (
    <div className="aspect-video w-full overflow-hidden rounded-lg border border-ouro">
      {children}
    </div>
  );
}
