"""Ações do mestre: sessão, sala, telão, dados virtuais e revelações."""

from datetime import UTC, datetime

from app.models import ImagemDB, SessaoDB
from app.realtime.mesa import Mesa
from app.schemas import acoes as a
from app.schemas.api import TipoAlvo
from app.schemas.sessao import (
    ModoTelao,
    SituacaoSessao,
)
from app.servicos.acervo import aventura_em_vigor, criaturas
from app.servicos.regras_mesa import Recusa
from app.servicos.visao import imagens_reveladas, tempo_das_salas


def _acumular(sala: SessaoDB) -> None:
    """Soma o tempo corrido ao total e à sala atual, se o cronômetro está contando."""
    if sala.contando_desde is None:
        return
    agora = datetime.now(UTC)
    passou = max(0.0, (agora - sala.contando_desde).total_seconds())
    sala.segundos += passou
    if atual := sala.sala_atual_id:
        tempos = tempo_das_salas(sala)
        sala.tempo_salas = {**tempos, atual: tempos.get(atual, 0) + passou}
    sala.contando_desde = agora


async def iniciar_sessao(mesa: Mesa, _: a.Vazio) -> str:
    if mesa.sala.situacao == SituacaoSessao.EM_ANDAMENTO:
        raise Recusa("A sessão já está em andamento.")
    mesa.sala.situacao = SituacaoSessao.EM_ANDAMENTO
    mesa.sala.contando_desde = datetime.now(UTC)
    mesa.registrar("A sessão começou.")
    return "Iniciar a sessão"


async def pausar_sessao(mesa: Mesa, _: a.Vazio) -> str:
    if mesa.sala.situacao != SituacaoSessao.EM_ANDAMENTO:
        raise Recusa("A sessão não está em andamento.")
    _acumular(mesa.sala)
    mesa.sala.contando_desde = None
    mesa.sala.situacao = SituacaoSessao.PAUSADA
    mesa.registrar("Sessão pausada.")
    return "Pausar a sessão"


async def encerrar_sessao(mesa: Mesa, _: a.Vazio) -> str:
    if mesa.sala.situacao == SituacaoSessao.ENCERRADA:
        raise Recusa("A sessão já foi encerrada.")
    _acumular(mesa.sala)
    mesa.sala.contando_desde = None
    mesa.sala.situacao = SituacaoSessao.ENCERRADA
    mesa.registrar("A sessão foi encerrada.")
    return "Encerrar a sessão"


async def mudar_sala(mesa: Mesa, dados: a.DadosMudarSala) -> str:
    if dados.sala_id is not None and dados.sala_id not in mesa.acervo.salas:
        raise Recusa("Não há essa sala na aventura.")
    _acumular(mesa.sala)
    mesa.sala.sala_atual_id = dados.sala_id
    if dados.sala_id is None:
        return "Sair da sala"
    nome = next(s.publico.nome for s in mesa.acervo.aventura.salas if s.id == dados.sala_id)
    # Só o mestre: o nome de uma sala visitada por engano não precisa ficar à vista.
    mesa.registrar(f"Sala atual: {nome}.", publico=False)
    return f"Mudar para a sala {nome}"


async def mudar_telao(mesa: Mesa, dados: a.DadosMudarTelao) -> str:
    imagem_id = None
    if dados.modo in (ModoTelao.CENARIO, ModoTelao.IMAGEM, ModoTelao.MAPA):
        imagem_id = dados.imagem_id
        if imagem_id is None and dados.modo == ModoTelao.CENARIO:
            aventura = await aventura_em_vigor(mesa.db, mesa.acervo)
            salas = aventura.salas if aventura else []
            cenario = next(
                (s.publico.cenario_imagem_id for s in salas if s.id == mesa.sala.sala_atual_id),
                None,
            )
            # Sem a imagem enviada, o telão mostra o cenário só com o texto.
            imagem_id = cenario if cenario and await mesa.db.get(ImagemDB, cenario) else None
        elif imagem_id is None:
            raise Recusa("Escolha a imagem que o telão vai mostrar.")
        elif await mesa.db.get(ImagemDB, imagem_id) is None:
            raise Recusa("Envie a imagem antes de mostrá-la.")
    mesa.sala.modo_telao = dados.modo
    mesa.sala.imagem_telao_id = imagem_id
    return f"Telão: {dados.modo.value}"


async def liberar_dados(mesa: Mesa, dados: a.DadosLiberarDados) -> str:
    atuais = mesa.sala.dados_virtuais or {}
    if dados.personagem_id is None:
        if dados.liberado is None:
            raise Recusa("Diga se os dados virtuais ficam ligados ou desligados.")
        mesa.sala.dados_virtuais = {"todos": dados.liberado, "porJogador": {}}
        return f"Dados virtuais para todos: {'ligados' if dados.liberado else 'desligados'}"
    if dados.personagem_id not in mesa.fichas:
        raise Recusa("Personagem não encontrado.")
    por_jogador = dict(atuais.get("porJogador", {}))
    if dados.liberado is None:
        por_jogador.pop(dados.personagem_id, None)
    else:
        por_jogador[dados.personagem_id] = dados.liberado
    mesa.sala.dados_virtuais = {"todos": atuais.get("todos", False), "porJogador": por_jogador}
    return "Dados virtuais de um jogador"


async def revelar_pista(mesa: Mesa, dados: a.DadosRevelarPista) -> str:
    if dados.pista_id not in mesa.acervo.pistas:
        raise Recusa("Não há essa pista na aventura.")
    atuais = mesa.sala.pistas_reveladas
    revelada = any(p["pistaId"] == dados.pista_id for p in atuais)
    if dados.revelada and not revelada:
        novo = {"id": mesa.novo_id("p"), "pistaId": dados.pista_id}
        mesa.sala.pistas_reveladas = [*atuais, novo]
        mesa.registrar("O grupo descobriu uma pista.")
    elif not dados.revelada:
        mesa.sala.pistas_reveladas = [p for p in atuais if p["pistaId"] != dados.pista_id]
    return "Revelar uma pista" if dados.revelada else "Esconder uma pista"


async def revelar_npc(mesa: Mesa, dados: a.DadosRevelarNpc) -> str:
    npc = (await criaturas(mesa.db, mesa.acervo, TipoAlvo.NPC)).get(dados.npc_id)
    if npc is None:
        raise Recusa("Não há esse NPC.")
    atuais = mesa.sala.npcs_revelados
    revelado = any(n["npcId"] == dados.npc_id for n in atuais)
    if dados.revelado and not revelado:
        mesa.sala.npcs_revelados = [*atuais, {"id": mesa.novo_id("n"), "npcId": dados.npc_id}]
        mesa.registrar(f"O grupo conheceu {npc.publico.nome}.")
    elif not dados.revelado:
        mesa.sala.npcs_revelados = [n for n in atuais if n["npcId"] != dados.npc_id]
    return f"{'Revelar' if dados.revelado else 'Esconder'} {npc.publico.nome}"


async def revelar_imagem(mesa: Mesa, dados: a.DadosRevelarImagem) -> str:
    imagem = await mesa.db.get(ImagemDB, dados.imagem_id)
    if imagem is None:
        raise Recusa("Imagem não encontrada.")
    atuais = imagens_reveladas(mesa.sala)
    outras = [i for i in atuais if i != dados.imagem_id]
    if dados.revelada:
        if dados.imagem_id not in atuais:
            mesa.sala.imagens_reveladas = [*outras, dados.imagem_id]
    else:
        mesa.sala.imagens_reveladas = outras
    return f"{'Revelar' if dados.revelada else 'Esconder'} a imagem {imagem.titulo}"
