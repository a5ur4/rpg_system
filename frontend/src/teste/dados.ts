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
  /** Uma ficha finalizada por classe, com magias de espécie e de talento de outro atributo. */
  conjuradores: Record<string, Personagem>;
  /** As mesmas fichas paradas em cada passo da montagem ("classe/passo"). */
  rascunhos: Record<string, Personagem>;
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
