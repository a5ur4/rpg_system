/**
 * Quando cada habilidade entra no turno. Serve só para organizar a tela "O que posso fazer
 * agora"; a regra completa está na explicação de cada uma. Um teste confere que toda
 * característica das regras está aqui.
 */
export type Custo =
  | "acao"
  | "acao-bonus"
  | "reacao"
  /** Entra junto de outra coisa (um ataque, um teste, o turno). */
  | "junto"
  /** Sempre valendo, ou usada fora do combate. */
  | "passiva";

export const CUSTOS: Record<string, Custo> = {
  "barbaro-furia": "acao-bonus",
  "barbaro-defesa-sem-armadura": "passiva",
  "barbaro-maestria-em-arma": "passiva",
  "barbaro-sentido-de-perigo": "passiva",
  "barbaro-ataque-imprudente": "junto",
  "clerigo-conjuracao": "passiva",
  "clerigo-ordem-divina": "passiva",
  "clerigo-canalizar-divindade": "acao",
  "guerreiro-estilo-de-luta": "passiva",
  "guerreiro-retomar-o-folego": "acao-bonus",
  "guerreiro-maestria-em-arma": "passiva",
  "guerreiro-surto-de-acao": "junto",
  "guerreiro-mente-tatica": "junto",
  "ladino-especializacao-em-pericias": "passiva",
  "ladino-ataque-furtivo": "junto",
  "ladino-giria-de-ladrao": "passiva",
  "ladino-maestria-em-arma": "passiva",
  "ladino-acao-astuta": "acao-bonus",
  "mago-conjuracao": "passiva",
  "mago-adepto-de-rituais": "passiva",
  "mago-recuperacao-arcana": "passiva",
  "mago-estudioso": "passiva",
  "patrulheiro-conjuracao": "passiva",
  "patrulheiro-inimigo-favorito": "passiva",
  "patrulheiro-maestria-em-arma": "passiva",
  "patrulheiro-explorador-habil": "passiva",
  "patrulheiro-estilo-de-luta": "passiva",
  "anao-visao-no-escuro": "passiva",
  "anao-resiliencia": "passiva",
  "anao-robustez": "passiva",
  "anao-ligacao-com-pedra": "acao-bonus",
  "draconato-ancestralidade": "passiva",
  "draconato-sopro": "acao",
  "draconato-resistencia": "passiva",
  "draconato-visao-no-escuro": "passiva",
  "draconato-voo": "passiva",
  "elfo-visao-no-escuro": "passiva",
  "elfo-linhagem-elfica": "passiva",
  "elfo-ancestralidade-feerica": "passiva",
  "elfo-sentidos-agucados": "passiva",
  "elfo-transe": "passiva",
  "gnomo-visao-no-escuro": "passiva",
  "gnomo-esperteza": "passiva",
  "gnomo-linhagem-gnomica": "passiva",
  "golias-ancestralidade-gigante": "junto",
  "golias-forma-grande": "passiva",
  "golias-porte-poderoso": "passiva",
  "halfling-bravura": "passiva",
  "halfling-agilidade": "passiva",
  "halfling-sorte": "junto",
  "halfling-furtividade-natural": "passiva",
  "humano-engenhoso": "passiva",
  "humano-habilidoso": "passiva",
  "humano-versatil": "passiva",
  "orc-surto-de-adrenalina": "acao-bonus",
  "orc-visao-no-escuro": "passiva",
  "orc-resistencia-implacavel": "junto",
  "tiferino-visao-no-escuro": "passiva",
  "tiferino-legado-infero": "passiva",
  "tiferino-presenca-sobrenatural": "passiva",
};

/** Magias: o servidor informa o tempo de conjuração em texto. */
export function custoDaMagia(tempo: string): Custo | null {
  if (tempo.startsWith("Ação bônus")) return "acao-bonus";
  if (tempo.startsWith("Ação")) return "acao";
  if (tempo.startsWith("Reação")) return "reacao";
  return null;
}

const SEM_AGIR = ["incapacitado", "atordoado", "inconsciente", "paralisado", "petrificado"];
const SEM_ANDAR = ["agarrado", "contido", "inconsciente", "paralisado", "petrificado"];

export function impedeAgir(condicoes: string[]): string | null {
  return condicoes.find((c) => SEM_AGIR.includes(c)) ?? null;
}

export function impedeAndar(condicoes: string[]): string | null {
  return condicoes.find((c) => SEM_ANDAR.includes(c)) ?? null;
}
