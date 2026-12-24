/** O que `tests/dados_do_site.py` (no backend) entrega aos testes. */
import type {
  EscolhasPersonagem,
  Personagem,
  Previa,
  Regras,
  SessaoJogador,
} from "@/lib/api/tipos";

export type DadosDeTeste = {
  regras: Regras;
  prontos: Personagem[];
  /** A mesa vista pela jogadora que joga com a Íris. */
  sessao: SessaoJogador;
  mago: { escolhas: EscolhasPersonagem; semMagias: Previa; completo: Previa };
  /** Guerreiro humano com Habilidoso e uma ferramenta já marcada. */
  habilidoso: { escolhas: EscolhasPersonagem; previa: Previa };
};

declare module "vitest" {
  export interface ProvidedContext {
    dados: DadosDeTeste;
  }
}
