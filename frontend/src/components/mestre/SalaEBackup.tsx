"use client";

import { useCallback, useEffect, useState } from "react";
import { renderSVG } from "uqr";
import { Aviso, Botao, Cartao, Confirmacao } from "@/components/ui";
import { ErroApi, pedir, SEM_REDE, urlDaApi } from "@/lib/api/cliente";
import type { AcessoExterno, JogadorDeCasa, LinkTelao, ResumoBackup } from "@/lib/api/tipos";
import { BotaoDeAcao, Erro, useAcao, useMestre } from "./contexto";

export function SalaEBackup({
  enviandoImagens,
  restaurando,
  aoRestaurar,
}: {
  enviandoImagens: boolean;
  restaurando: boolean;
  aoRestaurar: (restaurando: boolean) => void;
}) {
  // Depois de restaurar, o link do telão gerado antes não abre mais: some da tela.
  const [restauracoes, setRestauracoes] = useState(0);
  return (
    <div className="flex flex-col gap-3">
      <Entrada />
      <Telao key={restauracoes} />
      <FichasDeCasa />
      <Impressos />
      <Backup
        enviandoImagens={enviandoImagens}
        restaurando={restaurando}
        aoRestaurar={aoRestaurar}
        aoConcluir={() => setRestauracoes((n) => n + 1)}
      />
      <Zerar />
    </div>
  );
}

/** Depois do ensaio: a mesa volta ao começo sem perder o que foi preparado. */
function Zerar() {
  const { api } = useMestre();
  const [confirmando, setConfirmando] = useState(false);
  const [feito, setFeito] = useState(false);
  const { erro, ocupado, rodar } = useAcao();
  return (
    <Cartao titulo="Começar do zero">
      <p className="mb-2 text-sm text-suave">
        Depois de um ensaio: a mesa volta ao começo. Jogadores, PINs, fichas, retratos e imagens
        ficam.
      </p>
      <Botao
        variante="perigo"
        disabled={ocupado}
        onClick={() => {
          setFeito(false);
          setConfirmando(true);
        }}
      >
        Zerar a sessão
      </Botao>
      <Erro texto={erro} />
      {feito && <p role="status">Sessão zerada: pronta para começar.</p>}
      {confirmando && (
        <Confirmacao
          titulo="Zerar a sessão?"
          confirmar="Zerar"
          perigo
          aoFechar={() => setConfirmando(false)}
          aoConfirmar={() =>
            void rodar(async () => {
              await api("/api/mestre/zerar", { metodo: "POST" });
              setFeito(true);
            })
          }
        >
          <p className="mb-2">
            Saem a sala atual, o combate, o que foi revelado, o mapa, o cronômetro, o registro, as
            rolagens e o desfazer. Os personagens voltam a ter PV e magias cheios, com os itens e o
            ouro do começo. <strong>Não dá para desfazer.</strong>
          </p>
          <p>Na dúvida, baixe antes um backup, em “Exportar tudo (ZIP)”.</p>
        </Confirmacao>
      )}
    </Cartao>
  );
}

const IMPRESSOS = [
  ["guia", "Guia do mestre"],
  ["controle", "Controle de combate"],
  ["mapa?versao=mestre", "Mapa do mestre"],
  ["mapa?versao=jogadores", "Mapa dos jogadores"],
  ["recortes", "Recortes para a mesa"],
  ["cartoes", "Cartões de monstros e NPCs"],
  ["ficha", "Ficha em branco"],
  ["resumo", "Resumo de regras"],
  ["guia-do-jogador", "Guia do jogador"],
];

/** Cada um abre numa aba, pronto para imprimir. Todos de uma vez: `scripts/imprimir.sh`. */
function Impressos() {
  return (
    <Cartao titulo="Material para imprimir">
      <p className="mb-2 text-sm text-suave">
        Opcional: com impressora, imprima antes do jogo como reserva. Sem impressora, o app basta, e
        estes documentos também abrem aqui no notebook. As fichas prontas saem pelo botão “Ficha” de
        cada jogador, em O grupo.
      </p>
      <ul className="flex flex-wrap gap-2">
        {IMPRESSOS.map(([caminho, nome]) => (
          <li key={caminho}>
            <a
              href={`/imprimir/${caminho}`}
              target="_blank"
              rel="noreferrer"
              className="inline-flex min-h-11 items-center rounded-lg border border-borda px-3"
            >
              {nome} ↗
            </a>
          </li>
        ))}
      </ul>
    </Cartao>
  );
}

function Entrada() {
  const { entrada: sala } = useMestre();
  if (!sala) return <Cartao titulo="Código da sala">Carregando…</Cartao>;
  const local = /\/\/(localhost|127\.)/.test(sala.urlJogadores);
  return (
    <Cartao titulo="Código da sala">
      <div className="flex flex-wrap items-center gap-4">
        <div
          role="img"
          aria-label="QR code para os jogadores"
          className="h-44 w-44 rounded-lg bg-white p-1 [&>svg]:h-full [&>svg]:w-full"
          dangerouslySetInnerHTML={{ __html: renderSVG(sala.urlJogadores, { border: 2 }) }}
        />
        <div className="min-w-0 flex-1">
          <p className="font-titulo text-5xl tracking-widest text-ouro" data-testid="codigo-sala">
            {sala.codigo}
          </p>
          <p className="break-all">{sala.urlJogadores}</p>
          {local && (
            <Aviso tom="perigo">
              O endereço aponta para este computador só. Defina ENDERECO_LAN (ver
              docs/instalacao.md) para os celulares entrarem.
            </Aviso>
          )}
        </div>
      </div>
    </Cartao>
  );
}

function Telao() {
  const { api } = useMestre();
  const [link, setLink] = useState<LinkTelao | null>(null);
  const [copiado, setCopiado] = useState(false);
  const { erro, ocupado, rodar } = useAcao();
  return (
    <Cartao titulo="Telão">
      <p className="mb-2 text-sm text-suave">
        Abra o link no navegador da TV (ou numa janela levada para a TV) e toque em “Tela cheia”.
        Um link novo desliga os telões abertos com o anterior.
      </p>
      <Botao
        disabled={ocupado}
        onClick={() =>
          rodar(async () => {
            setLink(await api<LinkTelao>("/api/mestre/telao-link", { metodo: "POST" }));
            setCopiado(false);
          })
        }
      >
        Gerar link do telão
      </Botao>
      <Erro texto={erro} />
      {link && (
        <div className="mt-2 flex flex-col gap-1">
          <p className="break-all" data-testid="link-telao">
            {link.url}
          </p>
          <div className="flex gap-2">
            <a
              href={link.url}
              target="_blank"
              rel="noreferrer"
              className="inline-flex min-h-11 items-center rounded-lg border border-ouro px-4 text-ouro"
            >
              Abrir neste computador ↗
            </a>
            {typeof navigator !== "undefined" && navigator.clipboard && (
              <Botao
                onClick={() => void navigator.clipboard.writeText(link.url).then(() => setCopiado(true))}
              >
                {copiado ? "✓ Copiado" : "Copiar"}
              </Botao>
            )}
          </div>
        </div>
      )}
    </Cartao>
  );
}

const MOTIVOS: Record<string, string> = {
  "mesa-comecou": "porque a sessão começou",
  mestre: "por você, aqui no painel",
  desligado: "pelo script",
};

const quando = (data: string) =>
  new Date(data).toLocaleString("pt-BR", {
    day: "2-digit",
    month: "2-digit",
    hour: "2-digit",
    minute: "2-digit",
  });

const FALTA = { "sem-ficha": "ainda sem ficha", rascunho: "ficha em rascunho", pronta: "" };

/** Primeiro quem falta: é a quem o mestre precisa cobrar. */
function QuemTerminou({ jogadores }: { jogadores: JogadorDeCasa[] }) {
  const faltam = jogadores.filter((j) => j.ficha !== "pronta");
  const prontos = jogadores.filter((j) => j.ficha === "pronta");
  const linha = (j: JogadorDeCasa) => (
    <li key={j.nome} className="break-words">
      <strong>{j.nome}</strong>
      {FALTA[j.ficha] && `: ${FALTA[j.ficha]}`}
      {j.heroi && ` (${j.heroi})`}
      <span className="text-suave">
        {" · "}
        {j.ultimaEntrada ? `entrou pelo link ${quando(j.ultimaEntrada)}` : "não entrou pelo link"}
      </span>
    </li>
  );
  return (
    <>
      {faltam.length ? (
        <div className="rounded-lg border border-ouro p-2" data-testid="falta-terminar">
          <p className="font-bold text-ouro">⚠ Falta terminar ({faltam.length})</p>
          <ul className="text-sm">{faltam.map(linha)}</ul>
        </div>
      ) : (
        <p className="font-bold">✓ Todos terminaram a ficha.</p>
      )}
      {!!prontos.length && (
        <div data-testid="ficha-pronta">
          <p className="font-bold">✓ Ficha pronta ({prontos.length})</p>
          <ul className="text-sm">{prontos.map(linha)}</ul>
        </div>
      )}
    </>
  );
}

/** O link temporário para os jogadores montarem a ficha de casa. Liga-se pelo terminal. */
function FichasDeCasa() {
  const { token, sessao } = useMestre();
  const [acesso, setAcesso] = useState<AcessoExterno | null>(null);
  const buscar = useCallback(
    () => pedir<AcessoExterno>("/api/mestre/externo", { token }).then(setAcesso, () => {}),
    [token],
  );
  // O link muda fora daqui (terminal, validade, começo da sessão): conferir de tempos em tempos.
  useEffect(() => {
    void buscar();
    const relogio = setInterval(buscar, 10_000);
    return () => clearInterval(relogio);
  }, [buscar, sessao.situacao]);

  return (
    <Cartao titulo="Fichas de casa">
      <div className="flex flex-col gap-2" data-testid="fichas-de-casa">
        {!acesso ? (
          <p>Carregando…</p>
        ) : acesso.ligado && acesso.expiraEm ? (
          <>
            <p>
              <strong>🌐 Link externo ligado</strong> até {quando(acesso.expiraEm)}.
            </p>
            <p className="break-all text-sm text-suave">{acesso.endereco}</p>
            <BotaoDeAcao
              variante="perigo"
              fazer={async () => {
                await pedir("/api/mestre/externo", { metodo: "DELETE", token });
                await buscar();
              }}
            >
              Encerrar o link agora
            </BotaoDeAcao>
          </>
        ) : (
          <>
            <p>
              <strong>Link externo desligado.</strong>
              {acesso.encerrado && ` Encerrado ${MOTIVOS[acesso.encerrado] ?? ""}.`}
            </p>
            {acesso.expiraEm && (
              <p className="text-sm text-suave">
                Para tirar o endereço da internet:{" "}
                <code>scripts/acesso-externo.sh desligar</code>
              </p>
            )}
            <p className="text-sm text-suave">
              Para ligar, no terminal deste computador: <code>scripts/acesso-externo.sh ligar</code>
            </p>
          </>
        )}
        {!!acesso?.jogadores.length && <QuemTerminou jogadores={acesso.jogadores} />}
      </div>
    </Cartao>
  );
}

/** O arquivo sai pelo `fetch`: um link comum não levaria o token. */
async function baixar(token: string): Promise<{ semArquivo: string[] }> {
  let resposta: Response;
  try {
    resposta = await fetch(urlDaApi("/api/mestre/backup"), {
      headers: { Authorization: `Bearer ${token}` },
    });
  } catch {
    throw new ErroApi(0, SEM_REDE);
  }
  if (!resposta.ok) {
    const corpo = (await resposta.json().catch(() => null)) as { detail?: string } | null;
    throw new ErroApi(resposta.status, corpo?.detail ?? "Não deu para exportar.");
  }
  const arquivo = await resposta.blob();
  const nome =
    /filename="?([^";]+)/.exec(resposta.headers.get("Content-Disposition") ?? "")?.[1] ??
    "cripta-backup.zip";
  const link = document.createElement("a");
  link.href = URL.createObjectURL(arquivo);
  link.download = nome;
  link.click();
  setTimeout(() => URL.revokeObjectURL(link.href), 10_000);
  const faltam = resposta.headers.get("X-Imagens-Sem-Arquivo");
  return { semArquivo: faltam ? faltam.split(",") : [] };
}

function Backup({
  enviandoImagens,
  restaurando,
  aoRestaurar,
  aoConcluir,
}: {
  enviandoImagens: boolean;
  restaurando: boolean;
  aoRestaurar: (restaurando: boolean) => void;
  aoConcluir: () => void;
}) {
  const { token, recarregar } = useMestre();
  const [arquivo, setArquivo] = useState<File | null>(null);
  const [confirmando, setConfirmando] = useState(false);
  const [resumo, setResumo] = useState<ResumoBackup | null>(null);
  const [feito, setFeito] = useState("");
  const exportar = useAcao();
  const importar = useAcao();

  const exportacao = () =>
    exportar.rodar(async () => {
      const { semArquivo } = await baixar(token);
      setFeito(
        semArquivo.length
          ? `Backup baixado, mas faltam os arquivos de: ${semArquivo.join(", ")}.`
          : "Backup baixado.",
      );
    });

  async function restaurar() {
    aoRestaurar(true);
    setResumo(null);
    await importar.rodar(async () => {
      const resposta = await fetch(urlDaApi("/api/mestre/backup"), {
        method: "POST",
        headers: { Authorization: `Bearer ${token}`, "Content-Type": "application/zip" },
        body: arquivo,
        credentials: "include",
      }).catch(() => {
        throw new ErroApi(0, SEM_REDE);
      });
      const corpo = (await resposta.json().catch(() => null)) as
        | (ResumoBackup & { detail?: string })
        | null;
      if (!resposta.ok || !corpo) {
        throw new ErroApi(resposta.status, corpo?.detail ?? "Não deu para restaurar.");
      }
      setResumo(corpo);
      setArquivo(null);
      aoConcluir();
      await recarregar();
    });
    aoRestaurar(false);
  }

  return (
    <Cartao titulo="Backup">
      <div className="flex flex-col gap-2">
        <Botao disabled={exportar.ocupado || restaurando} onClick={exportacao}>
          ⬇ Exportar tudo (ZIP)
        </Botao>
        {feito && <p role="status">{feito}</p>}
        <Erro texto={exportar.erro} />
        <label className="flex flex-col gap-1 font-bold">
          Restaurar de um arquivo
          <input
            type="file"
            accept=".zip,application/zip"
            className="campo font-normal"
            disabled={restaurando}
            onChange={(e) => setArquivo(e.target.files?.[0] ?? null)}
          />
        </label>
        {enviandoImagens && <Aviso>Há imagens sendo enviadas. Espere terminar.</Aviso>}
        <Botao
          variante="perigo"
          disabled={!arquivo || restaurando || enviandoImagens}
          onClick={() => setConfirmando(true)}
        >
          {restaurando ? "Restaurando… não feche esta página" : "Restaurar"}
        </Botao>
        <Erro texto={importar.erro} />
        {resumo && (
          <Aviso tom="cura">
            <p>
              Backup restaurado: {resumo.registros} registros e {resumo.arquivos} arquivos.
            </p>
            <p>
              Agora os jogadores entram de novo, com o mesmo nome e PIN, e o telão precisa abrir o
              link outra vez (gere um novo acima).
            </p>
            {resumo.imagensSemArquivo.length > 0 && (
              <>
                <p>Ficaram sem arquivo; envie de novo em Imagens, com “Trocar arquivo”:</p>
                <ul className="list-disc pl-5">
                  {resumo.imagensSemArquivo.map((i) => (
                    <li key={i.id}>{i.titulo}</li>
                  ))}
                </ul>
              </>
            )}
          </Aviso>
        )}
      </div>
      {confirmando && (
        <Confirmacao
          titulo="Substituir tudo pelo backup?"
          confirmar="Substituir tudo"
          perigo
          aoFechar={() => setConfirmando(false)}
          aoConfirmar={() => void restaurar()}
        >
          <p className="mb-2">
            A restauração <strong>substitui tudo</strong>: fichas, jogadores, imagens e a sessão.
            Jogadores e telão vão precisar entrar de novo.
          </p>
          <Botao disabled={exportar.ocupado} onClick={exportacao}>
            Baixar antes um backup do estado atual
          </Botao>
          {feito && <p role="status">{feito}</p>}
          <Erro texto={exportar.erro} />
        </Confirmacao>
      )}
    </Cartao>
  );
}
