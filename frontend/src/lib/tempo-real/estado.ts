import type { EventoJogador, SessaoJogador } from "@/lib/api/tipos";

const HISTORICO = 100;

/** Aplica um evento do servidor à visão do jogador (ver `docs/api.md`). */
export function aplicar(
  sessao: SessaoJogador | null,
  evento: EventoJogador,
): SessaoJogador | null {
  if (evento.tipo === "sessao.estado") return evento.dados;
  if (!sessao) return sessao;
  switch (evento.tipo) {
    case "combate.atualizado":
      return { ...sessao, ...evento.dados };
    case "rolagem.registrada":
      return { ...sessao, rolagens: [...sessao.rolagens, evento.dados].slice(-HISTORICO) };
    case "registro.adicionado":
      return { ...sessao, registro: [...sessao.registro, evento.dados].slice(-HISTORICO) };
    case "sala.atualizada":
      return { ...sessao, salaAtual: evento.dados.sala };
    case "telao.imagem":
      return { ...sessao, imagemTelao: evento.dados.imagem };
    case "personagem.atualizado":
      return { ...sessao, personagem: evento.dados };
    case "personagem.resumo": {
      const novo = evento.dados;
      const existe = sessao.grupo.some((p) => p.id === novo.id);
      const grupo = existe
        ? sessao.grupo.map((p) => (p.id === novo.id ? novo : p))
        : [...sessao.grupo, novo];
      return { ...sessao, grupo };
    }
    default:
      return sessao;
  }
}
