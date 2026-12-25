"""Quem pode fazer cada ação, e `executar`: tudo dentro de `escrita(db)`.

O token e o papel são relidos a cada ação. Quem transmite é a própria trava
(ver `app.db.escrita`).
"""

from sqlalchemy import select

from app.db.escrita import escrita
from app.models import AcessoDB, JogadorDB, PersonagemDB
from app.realtime.acoes_combate import (
    adicionar_combatente,
    condicao_combatente,
    cura_combatente,
    dano_combatente,
    definir_iniciativa,
    desempatar,
    editar_combatente,
    encerrar_combate,
    iniciar_combate,
    proximo_turno,
    pv_temporario_combatente,
    remover_combatente,
    trocar_bloco,
)
from app.realtime.acoes_personagem import (
    ajuste_de_ca,
    concentracao,
    condicao_personagem,
    cura_personagem,
    dano_personagem,
    definir_pv,
    definir_reducao_maximo,
    descanso,
    encerrar_efeitos,
    espaco_de_magia,
    estabilizar,
    inspiracao,
    item_do_inventario,
    nome_de,
    ouro,
    pv_temporario_personagem,
    teste_contra_morte,
    uso_de_habilidade,
)
from app.realtime.acoes_sessao import (
    encerrar_sessao,
    iniciar_sessao,
    liberar_dados,
    mostrar_celulares,
    mudar_mapa,
    mudar_sala,
    mudar_telao,
    pausar_sessao,
    revelar_imagem,
    revelar_npc,
    revelar_pista,
)
from app.realtime.mesa import (
    SEM_PERMISSAO,
    Mesa,
    RecusaGravando,
    SemAcesso,
    desfazer,
    empilhar,
    foto_da_mesa,
    sortear,
)
from app.schemas import acoes as a
from app.schemas.api import Identidade, Papel
from app.schemas.sessao import (
    FonteRolagem,
    ModoRolagem,
)
from app.servicos.acervo import Acervo
from app.servicos.regras_mesa import Recusa
from app.servicos.visao import sala_de_jogo


async def rolar(mesa: Mesa, d) -> None:
    """Rolagem avulsa: fica no histórico, não entra no desfazer."""
    autor_id, autor_nome = None, "Mestre"
    if not mesa.mestre:
        linha = next(
            (x for x in mesa.fichas.values() if x.jogador_id == mesa.quem.jogador_id), None
        )
        if linha is None:
            raise Recusa("Crie o seu personagem antes de rolar dados.")
        if d.secreta:
            raise Recusa("Só o mestre faz rolagem secreta.")
        autor_id, autor_nome = linha.id, nome_de(linha)
    resultados = d.resultados
    if d.fonte == FonteRolagem.VIRTUAL:
        mesa.exigir_dados_virtuais(autor_id)
        vezes = d.quantidade if d.modo == ModoRolagem.NORMAL else 2
        resultados = sortear(d.dado, vezes)
    mesa.rolagem(
        d.dado,
        resultados,
        autor_id=autor_id,
        autor_nome=autor_nome,
        fonte=d.fonte,
        motivo=d.motivo,
        quantidade=d.quantidade,
        modificador=d.modificador,
        modo=d.modo,
        secreta=d.secreta,
    )


SO_MESTRE = (Papel.MESTRE,)
MESTRE_E_JOGADOR = (Papel.MESTRE, Papel.JOGADOR)
# Ação -> (quem pode, o que faz). O jogador ainda é limitado à própria ficha.
ACOES = {
    a.SessaoIniciar: (SO_MESTRE, iniciar_sessao),
    a.SessaoPausar: (SO_MESTRE, pausar_sessao),
    a.SessaoEncerrar: (SO_MESTRE, encerrar_sessao),
    a.MudarSala: (SO_MESTRE, mudar_sala),
    a.MudarTelao: (SO_MESTRE, mudar_telao),
    a.MostrarCelulares: (SO_MESTRE, mostrar_celulares),
    a.MudarMapa: (SO_MESTRE, mudar_mapa),
    a.LiberarDados: (SO_MESTRE, liberar_dados),
    a.Desfazer: (SO_MESTRE, desfazer),
    a.RevelarPista: (SO_MESTRE, revelar_pista),
    a.RevelarNpc: (SO_MESTRE, revelar_npc),
    a.RevelarImagem: (SO_MESTRE, revelar_imagem),
    a.DanoPersonagem: (MESTRE_E_JOGADOR, dano_personagem),
    a.CuraPersonagem: (MESTRE_E_JOGADOR, cura_personagem),
    a.PvTemporarioPersonagem: (MESTRE_E_JOGADOR, pv_temporario_personagem),
    a.DefinirPv: (SO_MESTRE, definir_pv),
    a.DefinirReducaoMaximo: (SO_MESTRE, definir_reducao_maximo),
    a.AjusteCAPersonagem: (MESTRE_E_JOGADOR, ajuste_de_ca),
    a.EspacoMagiaPersonagem: (MESTRE_E_JOGADOR, espaco_de_magia),
    a.UsoPersonagem: (MESTRE_E_JOGADOR, uso_de_habilidade),
    a.ItemPersonagem: (MESTRE_E_JOGADOR, item_do_inventario),
    a.OuroPersonagem: (MESTRE_E_JOGADOR, ouro),
    a.CondicaoPersonagem: (MESTRE_E_JOGADOR, condicao_personagem),
    a.InspiracaoPersonagem: (MESTRE_E_JOGADOR, inspiracao),
    a.ConcentracaoPersonagem: (MESTRE_E_JOGADOR, concentracao),
    a.TesteMorte: (MESTRE_E_JOGADOR, teste_contra_morte),
    a.Estabilizar: (MESTRE_E_JOGADOR, estabilizar),
    a.Descanso: (MESTRE_E_JOGADOR, descanso),
    a.IniciarCombate: (SO_MESTRE, iniciar_combate),
    a.AdicionarCombatente: (SO_MESTRE, adicionar_combatente),
    a.DefinirIniciativa: (MESTRE_E_JOGADOR, definir_iniciativa),
    a.Desempatar: (SO_MESTRE, desempatar),
    a.ProximoTurno: (SO_MESTRE, proximo_turno),
    a.DanoCombatente: (SO_MESTRE, dano_combatente),
    a.CuraCombatente: (SO_MESTRE, cura_combatente),
    a.PvTemporarioCombatente: (SO_MESTRE, pv_temporario_combatente),
    a.CondicaoCombatente: (SO_MESTRE, condicao_combatente),
    a.EditarCombatente: (SO_MESTRE, editar_combatente),
    a.TrocarBloco: (SO_MESTRE, trocar_bloco),
    a.RemoverCombatente: (SO_MESTRE, remover_combatente),
    a.EncerrarCombate: (SO_MESTRE, encerrar_combate),
    a.Rolar: (MESTRE_E_JOGADOR, rolar),
}


async def executar(sessoes, acervo: Acervo, token_hash: str, acao) -> None:
    """Aplica uma ação e grava. Levanta `Recusa` sem mudar nada (salvo `RecusaGravando`)."""
    papeis, fazer = ACOES[type(acao)]
    recusa = None
    async with sessoes() as db:
        async with escrita(db):
            # O token e o papel são conferidos a cada ação, não só na entrada.
            acesso = await db.get(AcessoDB, token_hash)
            if acesso is None:
                raise SemAcesso("Entre de novo.")
            if acesso.papel not in papeis:
                raise Recusa(SEM_PERMISSAO)
            jogador = await db.get(JogadorDB, acesso.jogador_id) if acesso.jogador_id else None
            quem = Identidade(
                papel=acesso.papel,
                jogador_id=acesso.jogador_id,
                nome=jogador.nome if jogador else None,
            )
            sala = await sala_de_jogo(db)
            fichas = {linha.id: linha for linha in await db.scalars(select(PersonagemDB))}
            mesa = Mesa(db=db, acervo=acervo, quem=quem, sala=sala, fichas=fichas)
            antes = foto_da_mesa(mesa)
            try:
                descricao = await fazer(mesa, acao.dados)
            except RecusaGravando as erro:
                recusa = erro
            else:
                if descricao:
                    encerrar_efeitos(mesa)
                    empilhar(mesa, descricao, antes, getattr(acao.dados, "lote", None))
            await db.commit()
    if recusa:
        raise recusa
