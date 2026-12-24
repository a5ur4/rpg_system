"""Ações sobre a ficha durante o jogo (o jogador, só a própria)."""

from app.models import PersonagemDB
from app.realtime.mesa import SEM_PERMISSAO, Mesa, sortear
from app.schemas import acoes as a
from app.schemas.base import Dado
from app.schemas.personagem import Derivados, EspacoGasto, EstadoSessao, ItemInventario
from app.schemas.sessao import (
    FonteRolagem,
)
from app.servicos import regras_mesa as regras
from app.servicos.regras_mesa import Recusa
from app.servicos.visao import ler, ler_personagem, nome_visivel


def ficha_em_jogo(mesa: Mesa, personagem_id: str) -> tuple[PersonagemDB, EstadoSessao, Derivados]:
    linha = mesa.fichas.get(personagem_id)
    # A mesma resposta para ficha alheia e inexistente.
    if not mesa.mestre and (linha is None or linha.jogador_id != mesa.quem.jogador_id):
        raise Recusa(SEM_PERMISSAO)
    if linha is None:
        raise Recusa("Personagem não encontrado.")
    if linha.estado is None or linha.derivados is None:
        raise Recusa("A ficha ainda não foi finalizada.")
    estado, derivados = ler(EstadoSessao, linha.estado), ler(Derivados, linha.derivados)
    if estado is None or derivados is None or ler_personagem(linha) is None:
        raise Recusa("Essa ficha está ilegível. Fale com o mestre.")
    return linha, estado, derivados


def nome_de(linha: PersonagemDB) -> str:
    escolhas = linha.escolhas if isinstance(linha.escolhas, dict) else {}
    return nome_visivel(escolhas.get("nome"), "Personagem")


def _guardar(linha: PersonagemDB, estado: EstadoSessao) -> None:
    linha.estado = estado.model_dump(mode="json")


def _anunciar_queda(mesa: Mesa, linha: PersonagemDB, antes: EstadoSessao, depois: EstadoSessao):
    nome = nome_de(linha)
    if regras.morto(depois) and not regras.morto(antes):
        mesa.registrar(f"{nome} morreu.")
    elif depois.pv_atual == 0 and antes.pv_atual > 0:
        mesa.registrar(f"{nome} caiu com 0 PV.")


def ferir(mesa: Mesa, personagem_id: str, valor: int, critico: bool) -> str:
    linha, antes, derivados = ficha_em_jogo(mesa, personagem_id)
    depois = regras.sofrer_dano(antes, derivados.pv_maximo, valor, critico)
    _guardar(linha, depois)
    mesa.registrar(f"{nome_de(linha)} sofreu {valor} de dano.")
    _anunciar_queda(mesa, linha, antes, depois)
    return f"{valor} de dano em {nome_de(linha)}"


def curar_ficha(mesa: Mesa, personagem_id: str, valor: int) -> str:
    linha, antes, derivados = ficha_em_jogo(mesa, personagem_id)
    depois = regras.curar(antes, derivados.pv_maximo, valor)
    _guardar(linha, depois)
    if recuperou := depois.pv_atual - antes.pv_atual:
        mesa.registrar(f"{nome_de(linha)} recuperou {recuperou} PV.")
    return f"Cura de {valor} em {nome_de(linha)}"


def dar_pv_temporario(mesa: Mesa, personagem_id: str, valor: int) -> str:
    linha, estado, _ = ficha_em_jogo(mesa, personagem_id)
    _guardar(linha, estado.model_copy(update={"pv_temporario": valor}))
    mesa.registrar(f"{nome_de(linha)} está com {valor} PV temporários.")
    return f"PV temporários de {nome_de(linha)}: {valor}"


def nome_da_condicao(mesa: Mesa, condicao_id: str) -> str:
    nomes = {c.id: c.nome for c in mesa.acervo.regras.condicoes}
    if condicao_id not in nomes:
        raise Recusa("Não há essa condição.")
    return nomes[condicao_id]


def condicionar(mesa: Mesa, personagem_id: str, condicao_id: str, ativa: bool) -> str:
    linha, estado, _ = ficha_em_jogo(mesa, personagem_id)
    condicao = nome_da_condicao(mesa, condicao_id)
    novas = regras.mudar_condicao(estado.condicoes, condicao_id, ativa)
    if novas != estado.condicoes:
        _guardar(linha, estado.model_copy(update={"condicoes": novas}))
        mesa.registrar(f"{nome_de(linha)}: {condicao}{'' if ativa else ' acabou'}.")
    return f"{condicao} em {nome_de(linha)}"


async def dano_personagem(mesa: Mesa, d: a.DadosDanoPersonagem) -> str:
    return ferir(mesa, d.personagem_id, d.valor, d.critico)


async def cura_personagem(mesa: Mesa, d: a.DadosValorPersonagem) -> str:
    return curar_ficha(mesa, d.personagem_id, d.valor)


async def pv_temporario_personagem(mesa: Mesa, d: a.DadosValorPersonagem) -> str:
    return dar_pv_temporario(mesa, d.personagem_id, d.valor)


async def definir_pv(mesa: Mesa, d: a.DadosValorPersonagem) -> str:
    linha, antes, derivados = ficha_em_jogo(mesa, d.personagem_id)
    depois = regras.definir_pv(antes, derivados.pv_maximo, d.valor)
    _guardar(linha, depois)
    mesa.registrar(f"PV de {nome_de(linha)} acertados para {depois.pv_atual}.", publico=False)
    return f"Acertar os PV de {nome_de(linha)}"


async def espaco_de_magia(mesa: Mesa, d: a.DadosEspacoMagia) -> str:
    linha, estado, derivados = ficha_em_jogo(mesa, d.personagem_id)
    total = next((e.total for e in derivados.espacos_magia if e.circulo == d.circulo), 0)
    gastos = {e.circulo: e.gastos for e in estado.espacos_magia_gastos}
    novo = gastos.get(d.circulo, 0) + d.quantidade
    if not 0 <= novo <= total:
        raise Recusa("Não há espaços de magia desse círculo para isso.")
    gastos[d.circulo] = novo
    lista = [EspacoGasto(circulo=c, gastos=g) for c, g in sorted(gastos.items()) if g]
    _guardar(linha, estado.model_copy(update={"espacos_magia_gastos": lista}))
    mesa.registrar(f"{nome_de(linha)}: espaço de magia de {d.circulo}º círculo.", publico=False)
    return f"Espaço de magia de {nome_de(linha)}"


async def uso_de_habilidade(mesa: Mesa, d: a.DadosUso) -> str:
    linha, estado, derivados = ficha_em_jogo(mesa, d.personagem_id)
    uso = next((u for u in derivados.usos if u.id == d.uso_id), None)
    if uso is None:
        raise Recusa("O personagem não tem essa habilidade.")
    novo = estado.usos_gastos.get(uso.id, 0) + d.quantidade
    if not 0 <= novo <= uso.maximo:
        raise Recusa(f"Não há usos de {uso.nome} para isso.")
    gastos = {k: v for k, v in estado.usos_gastos.items() if k != uso.id}
    if novo:
        gastos[uso.id] = novo
    _guardar(linha, estado.model_copy(update={"usos_gastos": gastos}))
    mesa.registrar(f"{nome_de(linha)}: {uso.nome}.", publico=False)
    return f"{uso.nome} de {nome_de(linha)}"


async def item_do_inventario(mesa: Mesa, d: a.DadosItem) -> str:
    linha, estado, _ = ficha_em_jogo(mesa, d.personagem_id)
    catalogo = mesa.acervo.catalogo
    conhecidos = catalogo.itens.keys() | catalogo.armas.keys() | catalogo.armaduras.keys()
    if d.item_id and d.item_id not in conhecidos:
        raise Recusa("Não há esse item nas regras.")
    inventario = list(estado.inventario)
    chave = (d.item_id, d.nome)
    onde = next((i for i, x in enumerate(inventario) if (x.item_id, x.nome) == chave), None)
    if onde is None:
        if d.quantidade <= 0:
            raise Recusa("O item não está no inventário.")
        inventario.append(
            ItemInventario(
                item_id=d.item_id,
                nome=d.nome,
                quantidade=d.quantidade,
                equipado=bool(d.equipado),
            )
        )
    else:
        item = inventario[onde]
        quantidade = item.quantidade + d.quantidade
        if quantidade < 0:
            raise Recusa(f"Não há tantos: {item.nome}.")
        if quantidade == 0 and d.quantidade:
            del inventario[onde]
        else:
            equipado = item.equipado if d.equipado is None else d.equipado
            inventario[onde] = item.model_copy(
                update={"quantidade": quantidade, "equipado": equipado}
            )
    _guardar(linha, estado.model_copy(update={"inventario": inventario}))
    mesa.registrar(f"Inventário de {nome_de(linha)}: {d.nome}.", publico=False)
    return f"{d.nome} de {nome_de(linha)}"


async def ouro(mesa: Mesa, d: a.DadosOuro) -> str:
    linha, estado, _ = ficha_em_jogo(mesa, d.personagem_id)
    novo = estado.pecas_de_ouro + d.quantidade
    if novo < 0:
        raise Recusa("Não há ouro para isso.")
    _guardar(linha, estado.model_copy(update={"pecas_de_ouro": novo}))
    mesa.registrar(f"{nome_de(linha)}: {d.quantidade:+} PO.", publico=False)
    return f"Ouro de {nome_de(linha)}"


async def condicao_personagem(mesa: Mesa, d: a.DadosCondicao) -> str:
    return condicionar(mesa, d.personagem_id, d.condicao_id, d.ativa)


async def inspiracao(mesa: Mesa, d: a.DadosInspiracao) -> str:
    linha, estado, _ = ficha_em_jogo(mesa, d.personagem_id)
    if estado.inspiracao != d.inspiracao:
        _guardar(linha, estado.model_copy(update={"inspiracao": d.inspiracao}))
        verbo = "ganhou" if d.inspiracao else "usou"
        mesa.registrar(f"{nome_de(linha)} {verbo} Inspiração Heroica.")
    return f"Inspiração de {nome_de(linha)}"


async def concentracao(mesa: Mesa, d: a.DadosConcentracao) -> str:
    linha, estado, _ = ficha_em_jogo(mesa, d.personagem_id)
    if d.magia_id and d.magia_id not in mesa.acervo.catalogo.magias:
        raise Recusa("Não há essa magia.")
    _guardar(linha, estado.model_copy(update={"concentracao_magia_id": d.magia_id}))
    mesa.registrar(f"Concentração de {nome_de(linha)} mudou.", publico=False)
    return f"Concentração de {nome_de(linha)}"


async def teste_contra_morte(mesa: Mesa, d: a.DadosTesteMorte) -> str:
    linha, antes, _ = ficha_em_jogo(mesa, d.personagem_id)
    if d.resultado is None:
        mesa.exigir_dados_virtuais(linha.id)
        resultado, fonte = sortear(Dado.D20)[0], FonteRolagem.VIRTUAL
    else:
        resultado, fonte = d.resultado, FonteRolagem.FISICO
    depois = regras.salvaguarda_contra_morte(antes, resultado)
    _guardar(linha, depois)
    nome = nome_de(linha)
    mesa.rolagem(
        Dado.D20,
        [resultado],
        autor_id=linha.id,
        autor_nome=nome,
        fonte=fonte,
        motivo="Salvaguarda contra a morte",
    )
    if regras.morto(depois):
        mesa.registrar(f"{nome} morreu.")
    elif depois.pv_atual:
        mesa.registrar(f"{nome} voltou a si com 1 PV.")
    elif depois.testes_contra_morte.sucessos >= 3:
        mesa.registrar(f"{nome} está estável.")
    return f"Salvaguarda contra a morte de {nome}"


async def estabilizar(mesa: Mesa, d: a.AlvoPersonagem) -> str:
    linha, estado, _ = ficha_em_jogo(mesa, d.personagem_id)
    _guardar(linha, regras.estabilizar(estado))
    mesa.registrar(f"{nome_de(linha)} está estável.")
    return f"Estabilizar {nome_de(linha)}"


async def descanso(mesa: Mesa, d: a.DadosDescanso) -> str:
    linha, estado, derivados = ficha_em_jogo(mesa, d.personagem_id)
    nome = nome_de(linha)
    if d.tipo == a.TipoDescanso.LONGO:
        if d.resultados or d.virtuais:
            raise Recusa("O descanso longo não usa Dados de Vida.")
        humano = linha.escolhas.get("especieId") == "humano"
        _guardar(linha, regras.descanso_longo(estado, derivados, humano))
        mesa.registrar(f"{nome} fez um descanso longo.")
        return f"Descanso longo de {nome}"
    faces = mesa.acervo.catalogo.classes[linha.escolhas["classeId"]].dado_de_vida
    sorteados = []
    if d.virtuais:
        mesa.exigir_dados_virtuais(linha.id)
        sorteados = sortear(faces, d.virtuais)
    novo = regras.descanso_curto(
        estado, derivados, faces.faces, linha.escolhas.get("nivel", 2), [*d.resultados, *sorteados]
    )
    _guardar(linha, novo)
    for resultados, fonte in (
        (d.resultados, FonteRolagem.FISICO),
        (sorteados, FonteRolagem.VIRTUAL),
    ):
        if resultados:
            mesa.rolagem(
                faces,
                resultados,
                autor_id=linha.id,
                autor_nome=nome,
                fonte=fonte,
                motivo="Dados de Vida",
            )
    mesa.registrar(f"{nome} fez um descanso curto.")
    return f"Descanso curto de {nome}"
