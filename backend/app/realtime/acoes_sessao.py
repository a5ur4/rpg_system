"""Ações do mestre: sessão, sala, telão, dados virtuais e revelações."""

from datetime import UTC, datetime

from app.models import ImagemDB, SessaoDB
from app.realtime.mesa import Mesa
from app.schemas import acoes as a
from app.schemas.api import TipoAlvo
from app.schemas.imagem import TipoImagem
from app.schemas.sessao import (
    Alvo,
    ModoTelao,
    SituacaoSessao,
    TipoDestaque,
)
from app.servicos.acervo import aventura_em_vigor, criaturas
from app.servicos.regras_mesa import Recusa
from app.servicos.remocao import fechar_cartao_da_imagem
from app.servicos.visao import (
    alvo_gravado,
    areas_do_mapa,
    descrever_alvo,
    imagens_reveladas,
    tempo_das_salas,
)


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


async def _ir_para_a_primeira_sala(mesa: Mesa) -> None:
    """O jogo começa do começo: a sala aberta na preparação (relendo o roteiro) não vale."""
    aventura = await aventura_em_vigor(mesa.db, mesa.acervo)
    if not aventura or not aventura.salas:
        return
    mesa.sala.sala_atual_id = aventura.salas[0].id
    if mesa.sala.modo_telao == ModoTelao.CENARIO:
        await mostrar_cenario_sem_comando(mesa)


async def iniciar_sessao(mesa: Mesa, _: a.Vazio) -> str:
    if mesa.sala.situacao == SituacaoSessao.EM_ANDAMENTO:
        raise Recusa("A sessão já está em andamento.")
    comecando = mesa.sala.situacao == SituacaoSessao.PREPARACAO
    mesa.sala.situacao = SituacaoSessao.EM_ANDAMENTO
    if comecando:
        await _ir_para_a_primeira_sala(mesa)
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


async def cenario_da_sala(mesa: Mesa) -> str | None:
    """A imagem de cenário da sala atual, se o mestre já a enviou."""
    aventura = await aventura_em_vigor(mesa.db, mesa.acervo)
    salas = aventura.salas if aventura else []
    cenario = next(
        (s.publico.cenario_imagem_id for s in salas if s.id == mesa.sala.sala_atual_id), None
    )
    # Sem a imagem enviada, o telão mostra o cenário só com o texto.
    return cenario if cenario and await mesa.db.get(ImagemDB, cenario) else None


async def mostrar_cenario_sem_comando(mesa: Mesa) -> None:
    """Põe no telão o cenário da sala atual quando ninguém mandou mostrá-lo (troca de sala,
    fim do combate). Todo caminho automático passa por aqui: em preparação, nenhuma imagem de
    sala sai sozinha, porque a escolhida pode ser a do final."""
    if mesa.sala.situacao == SituacaoSessao.PREPARACAO:
        mesa.sala.modo_telao = ModoTelao.ESPERA
        mesa.sala.imagem_telao_id = None
    else:
        mesa.sala.modo_telao = ModoTelao.CENARIO
        mesa.sala.imagem_telao_id = await cenario_da_sala(mesa)


async def mudar_sala(mesa: Mesa, dados: a.DadosMudarSala) -> str:
    if dados.sala_id is not None and dados.sala_id not in mesa.acervo.salas:
        raise Recusa("Não há essa sala na aventura.")
    _acumular(mesa.sala)
    mesa.sala.sala_atual_id = dados.sala_id
    # O telão escreve o nome da sala sobre o cenário: a imagem tem de ser da mesma sala.
    if mesa.sala.modo_telao == ModoTelao.CENARIO:
        await mostrar_cenario_sem_comando(mesa)
    if dados.sala_id is None:
        return "Sair da sala"
    assert mesa.acervo.aventura is not None  # `sala_id` está em `acervo.salas`
    nome = next(s.publico.nome for s in mesa.acervo.aventura.salas if s.id == dados.sala_id)
    # Só o mestre: o nome de uma sala visitada por engano não precisa ficar à vista.
    mesa.registrar(f"Sala atual: {nome}.", publico=False)
    return f"Mudar para a sala {nome}"


async def _descrever(mesa: Mesa, alvo: Alvo) -> tuple[str, str, str | None]:
    """Nome, texto e imagem do que o mestre mandou mostrar."""
    descricao = await descrever_alvo(mesa.db, mesa.acervo, alvo)
    if descricao is None:
        raise Recusa("Isso não existe mais: não dá para mostrar.")
    return descricao


def _cartao(mesa: Mesa, alvo: Alvo) -> dict:
    """O que fica gravado. A `chave` vai para as telas no lugar do id, que conta a história."""
    return {**alvo.model_dump(mode="json"), "chave": mesa.novo_id("h")}


async def mudar_telao(mesa: Mesa, dados: a.DadosMudarTelao) -> str:
    imagem_id = None
    if dados.alvo is not None:
        if dados.modo != ModoTelao.IMAGEM or dados.imagem_id is not None:
            raise Recusa("Um cartão vai no modo imagem, sem `imagemId`.")
        nome, _, _ = await _descrever(mesa, dados.alvo)
        mesa.sala.modo_telao = dados.modo
        mesa.sala.imagem_telao_id = None
        mesa.sala.destaque_telao = _cartao(mesa, dados.alvo)
        return f"Telão: {nome}"
    if dados.modo in (ModoTelao.CENARIO, ModoTelao.IMAGEM, ModoTelao.MAPA):
        imagem_id = dados.imagem_id
        if imagem_id is None and dados.modo == ModoTelao.CENARIO:
            imagem_id = await cenario_da_sala(mesa)
        elif imagem_id is None and dados.modo == ModoTelao.IMAGEM:
            raise Recusa("Escolha a imagem que o telão vai mostrar.")
        elif imagem_id is not None and await mesa.db.get(ImagemDB, imagem_id) is None:
            raise Recusa("Envie a imagem antes de mostrá-la.")
    mesa.sala.modo_telao = dados.modo
    mesa.sala.imagem_telao_id = imagem_id
    mesa.sala.destaque_telao = None
    return f"Telão: {dados.modo.value}"


async def mostrar_celulares(mesa: Mesa, dados: a.DadosMostrarCelulares) -> str:
    alvo = dados.alvo
    if alvo is None:
        mesa.sala.destaque_celulares = None
        return "Fechar o cartão dos celulares"
    nome, _, imagem_id = await _descrever(mesa, alvo)
    if alvo.tipo == TipoDestaque.PISTA:
        await revelar_pista(mesa, a.DadosRevelarPista(pista_id=alvo.id))
    elif alvo.tipo == TipoDestaque.NPC:
        await revelar_npc(mesa, a.DadosRevelarNpc(npc_id=alvo.id))
    else:
        # A imagem (se houver) entra na galeria dos jogadores.
        if imagem_id and await mesa.db.get(ImagemDB, imagem_id):
            await revelar_imagem(mesa, a.DadosRevelarImagem(imagem_id=imagem_id))
    mesa.sala.destaque_celulares = _cartao(mesa, alvo)
    return f"Mostrar nos celulares: {nome}"


async def mudar_mapa(mesa: Mesa, dados: a.DadosMapa) -> str:
    imagem = await mesa.db.get(ImagemDB, dados.imagem_id)
    if imagem is None or imagem.tipo != TipoImagem.MAPA:
        raise Recusa("Escolha uma imagem do tipo mapa.")
    atuais = {
        k: [x.model_dump(mode="json") for x in v] for k, v in areas_do_mapa(mesa.sala).items()
    }
    mesa.sala.areas_mapa = {
        **atuais,
        dados.imagem_id: [x.model_dump(mode="json") for x in dados.areas],
    }
    return "Mapa: áreas reveladas"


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


def _fechar_cartao(mesa: Mesa, tipo: TipoDestaque, id_: str) -> None:
    """O que o mestre esconde sai dos celulares de vez: revelar de novo não o reabre."""
    if alvo_gravado(mesa.sala.destaque_celulares) == Alvo(tipo=tipo, id=id_):
        mesa.sala.destaque_celulares = None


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
        _fechar_cartao(mesa, TipoDestaque.PISTA, dados.pista_id)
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
        _fechar_cartao(mesa, TipoDestaque.NPC, dados.npc_id)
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
        await fechar_cartao_da_imagem(mesa.db, mesa.acervo, mesa.sala, dados.imagem_id)
    return f"{'Revelar' if dados.revelada else 'Esconder'} a imagem {imagem.titulo}"
