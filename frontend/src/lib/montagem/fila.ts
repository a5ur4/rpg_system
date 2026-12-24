/**
 * Uma gravação por vez, sempre a versão mais nova. Sem resposta (rede caída), tenta de novo
 * sozinha; recusada pelo servidor, desiste, conta o motivo e não se dá por salva até que uma
 * versão nova entre.
 */
export const NOVA_TENTATIVA_MS = 3_000;

export type Gravacao = "salvo" | "salvando" | "sem-conexao" | "erro";

export class FilaDeGravacao<T> {
  private pendente: T | null = null;
  private emVoo: Promise<boolean> | null = null;
  private espera: ReturnType<typeof setTimeout> | undefined;
  private recusada = false;

  constructor(
    private readonly enviar: (valor: T) => Promise<unknown>,
    private readonly avisar: (estado: Gravacao, motivo: string) => void,
    /** Chamada quando o servidor já tem tudo. */
    private readonly emDia: () => void,
  ) {}

  /** Guarda a versão nova e grava depois de `atraso` sem outra mudança. */
  agendar(valor: T, atraso: number): void {
    this.pendente = valor;
    clearTimeout(this.espera);
    this.espera = setTimeout(() => void this.gravar(), atraso);
  }

  /** Grava o que estiver pendente. Verdadeiro quando o servidor tem tudo. */
  gravar(): Promise<boolean> {
    clearTimeout(this.espera);
    if (this.emVoo) return this.emVoo;
    if (this.pendente === null) return Promise.resolve(!this.recusada);
    this.emVoo = this.esvaziar().finally(() => {
      this.emVoo = null;
    });
    return this.emVoo;
  }

  private async esvaziar(): Promise<boolean> {
    while (this.pendente !== null) {
      const atual = this.pendente;
      this.pendente = null;
      this.avisar("salvando", "");
      try {
        await this.enviar(atual);
      } catch (erro) {
        const { status, message } = erro as { status?: number; message: string };
        if (status) {
          this.recusada = true;
          this.avisar("erro", message);
          // Há uma mais nova esperando: ela ainda tem a chance dela.
          if (this.pendente !== null) continue;
        } else {
          this.pendente ??= atual;
          this.avisar("sem-conexao", "");
          this.espera = setTimeout(() => void this.gravar(), NOVA_TENTATIVA_MS);
        }
        return false;
      }
    }
    this.recusada = false;
    this.avisar("salvo", "");
    this.emDia();
    return true;
  }
}
