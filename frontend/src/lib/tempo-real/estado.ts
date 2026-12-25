import type {
  EventoJogador,
  EventoMestre,
  EventoTelao,
  SessaoJogador,
  SessaoMestre,
  SessaoTelao,
} from "@/lib/api/tipos";

const HISTORICO = 100;

export type Sessao = SessaoMestre | SessaoJogador | SessaoTelao;
export type Evento = EventoMestre | EventoJogador | EventoTelao;

/** Aplica um evento do servidor à visão do papel (ver `docs/api.md`). */
export function aplicar<S extends Sessao>(sessao: S | null, evento: Evento): S | null {
  if (evento.tipo === "sessao.estado") return evento.dados as S;
  if (!sessao) return sessao;
  // Cada papel só recebe os eventos da própria visão: o formato confere com `S`.
  const atual = sessao as unknown as SessaoMestre & SessaoJogador;
  const mudar = (mudanca: object) => ({ ...sessao, ...mudanca }) as S;
  switch (evento.tipo) {
    case "combate.atualizado":
      return mudar(evento.dados);
    case "rolagem.registrada":
      return mudar({ rolagens: [...atual.rolagens, evento.dados].slice(-HISTORICO) });
    case "registro.adicionado":
      return mudar({ registro: [...atual.registro, evento.dados].slice(-HISTORICO) });
    case "sala.atualizada": {
      const sala = evento.dados.sala;
      // Só a visão do mestre traz o id da sala.
      return mudar(
        "salaAtualId" in atual
          ? { salaAtual: sala, salaAtualId: sala && "id" in sala ? sala.id : null }
          : { salaAtual: sala },
      );
    }
    case "telao.imagem":
      return mudar({ imagemTelao: evento.dados.imagem });
    case "desfazer.atualizado":
      return mudar({ desfazer: evento.dados.acoes });
    case "personagem.atualizado":
      // O mestre tem o grupo com as fichas inteiras; o jogador, só a dele.
      return "personagem" in atual
        ? mudar({ personagem: evento.dados })
        : mudar({ grupo: trocarOuAcrescentar(sessao.grupo as { id: string }[], evento.dados) });
    case "personagem.resumo":
      return mudar({ grupo: trocarOuAcrescentar(sessao.grupo as { id: string }[], evento.dados) });
    default:
      return sessao;
  }
}

function trocarOuAcrescentar<T extends { id: string }>(lista: T[], novo: T): T[] {
  return lista.some((p) => p.id === novo.id)
    ? lista.map((p) => (p.id === novo.id ? novo : p))
    : [...lista, novo];
}
