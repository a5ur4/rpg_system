/**
 * O WebSocket da mesa: entra, mantém viva, percebe quando morreu e volta sozinho.
 *
 * Só o fechamento 4401 (token que não vale mais) encerra. Qualquer outro, do reinício do
 * servidor (1012) à troca de rede do celular (1006), reconecta com espera crescente.
 */

export const SEM_ACESSO = 4401;
/** O acesso pelo link externo acabou (a mesa começou, ou o convite deixou de valer). */
export const FORA_ENCERRADO = 4403;
export const PING_MS = 10_000;
export const SILENCIO_MS = 22_000;
/** Depois de o celular acordar, a resposta ao ping precisa chegar neste prazo. */
export const PROVA_MS = 4_000;
export const ESPERAS_MS = [500, 1_000, 2_000, 4_000, 8_000];

export type Situacao = "conectando" | "conectado" | "reconectando" | "encerrado";

export type Mensagem = { tipo: string; dados: unknown; seq: number };

type Conferida = { ref: string; aplicada: boolean | null; mensagem: string | null };

type Pendente = {
  resolver: (entrega?: Entrega) => void;
  recusar: (erro: Error) => void;
  /** O servidor que recebeu (ou ia receber) a ação. */
  instancia: string;
  /** A conexão caiu antes da resposta: perguntar quando voltar. */
  emDuvida: boolean;
};

export type OpcoesConexao = {
  url: string;
  token: string;
  aoReceber: (mensagem: Mensagem) => void;
  aoMudarSituacao: (situacao: Situacao) => void;
  aoPerderAcesso: () => void;
  aoFimDoAcessoDeFora?: () => void;
  criarSocket?: (url: string) => WebSocket;
};

export const SEM_CONEXAO = "Sem conexão: nada foi enviado. Espere o aviso sumir.";
export const CAIU_NO_MEIO = "A conexão caiu. Confira se a mudança entrou antes de repetir.";
export const NAO_VALEU = "A conexão caiu e a mudança não entrou. Pode repetir.";

/** `aposQueda`: a resposta se perdeu e, ao voltar, o servidor disse que a ação entrou. */
export type Entrega = { aposQueda: true } | void;

export class Conexao {
  private socket: WebSocket | null = null;
  private situacao: Situacao = "conectando";
  private tentativas = 0;
  private ref = 0;
  // O servidor lembra dos `ref`: não podem se repetir nem depois de recarregar a página.
  private readonly prefixo = Math.random().toString(36).slice(2, 10);
  private instancia = "";
  private pendentes = new Map<string, Pendente>();
  private espera: ReturnType<typeof setTimeout> | undefined;
  private ping: ReturnType<typeof setInterval> | undefined;
  private silencio: ReturnType<typeof setTimeout> | undefined;

  constructor(private readonly opcoes: OpcoesConexao) {}

  iniciar(): void {
    this.abrir();
  }

  encerrar(): void {
    this.largar();
    for (const pendente of this.pendentes.values()) pendente.recusar(new Error(CAIU_NO_MEIO));
    this.pendentes.clear();
    clearTimeout(this.espera);
    this.mudar("encerrado");
  }

  enviar(tipo: string, dados: unknown): Promise<Entrega> {
    const socket = this.socket;
    if (this.situacao !== "conectado" || !socket || socket.readyState !== 1) {
      return Promise.reject(new Error(SEM_CONEXAO));
    }
    const ref = `${this.prefixo}-${++this.ref}`;
    return new Promise((resolver, recusar) => {
      const { instancia } = this;
      this.pendentes.set(ref, { resolver, recusar, instancia, emDuvida: false });
      socket.send(JSON.stringify({ tipo, dados, ref }));
    });
  }

  /** A rede voltou ou o aparelho acordou. */
  conferir(): void {
    if (this.situacao === "encerrado") return;
    if (this.situacao !== "conectado") {
      this.tentativas = 0;
      clearTimeout(this.espera);
      this.largar();
      this.abrir();
      return;
    }
    // Parece aberta, mas pode ter morrido enquanto o celular dormia.
    this.mandar("sistema.ping");
    this.vigiar(PROVA_MS);
  }

  /** O navegador avisou que ficou sem rede. */
  semRede(): void {
    if (this.situacao !== "encerrado") this.cair();
  }

  private abrir(): void {
    const socket = (this.opcoes.criarSocket ?? ((url) => new WebSocket(url)))(this.opcoes.url);
    this.socket = socket;
    socket.onopen = () => {
      this.mandar("sistema.autenticar", { token: this.opcoes.token });
    };
    socket.onmessage = ({ data }) => this.receber(String(data));
    socket.onclose = ({ code }) => {
      if (code === SEM_ACESSO) {
        this.encerrar();
        this.opcoes.aoPerderAcesso();
        return;
      }
      if (code === FORA_ENCERRADO) {
        this.encerrar();
        this.opcoes.aoFimDoAcessoDeFora?.();
        return;
      }
      this.cair();
    };
    // Uma tentativa que nem abre nem falha também precisa de prazo.
    this.vigiar(SILENCIO_MS);
  }

  private receber(texto: string): void {
    const mensagem = JSON.parse(texto) as Mensagem;
    this.vigiar(SILENCIO_MS);
    const { tipo, dados } = mensagem;
    if (tipo === "acao.confirmada" || tipo === "sistema.erro") {
      const { ref, mensagem: motivo } = dados as { ref: string | null; mensagem?: string };
      const pendente = ref ? this.pendentes.get(ref) : undefined;
      if (pendente && ref) {
        this.pendentes.delete(ref);
        if (tipo === "acao.confirmada") pendente.resolver();
        else pendente.recusar(new Error(motivo));
      }
    }
    if (tipo === "sistema.conectado") {
      this.instancia = (dados as { instancia: string }).instancia;
    }
    if (tipo === "acao.conferida") this.conferida(dados as Conferida);
    if (tipo === "sessao.estado") {
      for (const [ref, { instancia, emDuvida }] of this.pendentes) {
        if (emDuvida) this.mandar("sistema.conferir", { ref, instancia });
      }
      this.tentativas = 0;
      this.mudar("conectado");
      clearInterval(this.ping);
      this.ping = setInterval(() => this.mandar("sistema.ping"), PING_MS);
    }
    this.opcoes.aoReceber(mensagem);
  }

  private conferida({ ref, aplicada, mensagem }: Conferida): void {
    const pendente = this.pendentes.get(ref);
    if (!pendente) return;
    this.pendentes.delete(ref);
    if (aplicada) pendente.resolver({ aposQueda: true });
    else if (aplicada === false) pendente.recusar(new Error(mensagem ?? NAO_VALEU));
    else pendente.recusar(new Error(CAIU_NO_MEIO));
  }

  private mandar(tipo: string, dados: unknown = {}): void {
    if (this.socket?.readyState === 1) this.socket.send(JSON.stringify({ tipo, dados }));
  }

  private vigiar(prazo: number): void {
    clearTimeout(this.silencio);
    this.silencio = setTimeout(() => this.cair(), prazo);
  }

  /** Abandona o socket atual sem esperar por ele: sem rede, o fechamento pode demorar. */
  private largar(): void {
    clearInterval(this.ping);
    clearTimeout(this.silencio);
    const socket = this.socket;
    this.socket = null;
    if (socket) {
      socket.onmessage = null;
      socket.onclose = null;
      // Fechar antes de abrir faz o navegador acusar erro.
      if (socket.readyState === 0) socket.onopen = () => socket.close();
      else socket.close();
    }
    for (const pendente of this.pendentes.values()) pendente.emDuvida = true;
  }

  private cair(): void {
    this.largar();
    this.mudar("reconectando");
    clearTimeout(this.espera);
    const prazo = ESPERAS_MS[Math.min(this.tentativas, ESPERAS_MS.length - 1)];
    this.tentativas += 1;
    this.espera = setTimeout(() => this.abrir(), prazo);
  }

  private mudar(situacao: Situacao): void {
    if (situacao === this.situacao) return;
    this.situacao = situacao;
    this.opcoes.aoMudarSituacao(situacao);
  }
}
