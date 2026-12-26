"""Ações sobre a ficha durante o jogo (o jogador, só a própria)."""

from app.models import PersonagemDB
from app.realtime.mesa import SEM_PERMISSAO, Mesa, sortear
from app.schemas import acoes as a
from app.schemas.base import Dado
from app.schemas.personagem import (
    AjusteCA,
    Derivados,
    EfeitoCA,
    EspacoGasto,
    EstadoSessao,
    ItemInventario,
)
from app.schemas.regras import CategoriaArmadura
from app.schemas.sessao import (
    FonteRolagem,
)
from app.servicos import regras_mesa as regras
from app.servicos.regras_mesa import Recusa
from app.servicos.visao import ler, ler_personagem, nome_visivel

ARMADURA_ARCANA_BASE = 13
BONUS_DE_CA = {EfeitoCA.ESCUDO_DA_FE: 2, EfeitoCA.ESCUDO_ARCANO: 5}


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


def ferir(
    mesa: Mesa, personagem_id: str, valor: int, critico: bool, reduz_maximo: bool = False
) -> str:
    if reduz_maximo and not mesa.mestre:
        raise Recusa(SEM_PERMISSAO)
    linha, antes, derivados = ficha_em_jogo(mesa, personagem_id)
    depois = regras.sofrer_dano(antes, antes.pv_maximo(derivados), valor, critico)
    nome = nome_de(linha)
    mesa.registrar(f"{nome} sofreu {valor} de dano.")
    if reduz_maximo:
        # "Dano sofrido" inclui o que os PV temporários absorveram (ver docs/api.md).
        depois = regras.definir_reducao(
            depois, derivados.pv_maximo, depois.reducao_pv_maximo + valor
        )
        if perdeu := depois.reducao_pv_maximo - antes.reducao_pv_maximo:
            mesa.registrar(f"O máximo de PV de {nome} diminuiu em {perdeu}.")
    _guardar(linha, depois)
    _anunciar_queda(mesa, linha, antes, depois)
    return f"{valor} de dano em {nome}"


def curar_ficha(mesa: Mesa, personagem_id: str, valor: int) -> str:
    linha, antes, derivados = ficha_em_jogo(mesa, personagem_id)
    depois = regras.curar(antes, antes.pv_maximo(derivados), valor)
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
    acordando = condicao_id == regras.INCONSCIENTE and not ativa
    if acordando and estado.pv_atual == 0 and not mesa.mestre:
        raise Recusa(
            "Com 0 PV você continua inconsciente: só uma cura, um 20 no teste contra a morte "
            "ou o mestre acordam."
        )
    novas = regras.mudar_condicao(estado.condicoes, condicao_id, ativa)
    if novas != estado.condicoes:
        nome = nome_de(linha)
        mesa.registrar(f"{nome}: {condicao}{'' if ativa else ' acabou'}.")
        depois = estado.model_copy(update={"condicoes": novas})
        if depois.concentracao_magia_id and regras.incapacitado(depois):
            # O Escudo da Fé no alvo sai em seguida, por `encerrar_efeitos`.
            depois = depois.model_copy(update={"concentracao_magia_id": None})
            mesa.registrar(f"{nome} perdeu a concentração.", publico=False)
        exaustao = novas.count(regras.EXAUSTAO) if condicao_id == regras.EXAUSTAO else 0
        if ativa and exaustao >= regras.NIVEL_MORTAL_DE_EXAUSTAO and not regras.morto(depois):
            depois = regras.matar(depois)
            mesa.registrar(f"{nome} chegou ao nível {exaustao} de Exaustão.", publico=False)
        _guardar(linha, depois)
        _anunciar_queda(mesa, linha, estado, depois)
    return f"{condicao} em {nome_de(linha)}"


async def dano_personagem(mesa: Mesa, d: a.DadosDanoPersonagem) -> str:
    return ferir(mesa, d.personagem_id, d.valor, d.critico, d.reduz_maximo)


async def cura_personagem(mesa: Mesa, d: a.DadosValorPersonagem) -> str:
    return curar_ficha(mesa, d.personagem_id, d.valor)


async def pv_temporario_personagem(mesa: Mesa, d: a.DadosValorPersonagem) -> str:
    return dar_pv_temporario(mesa, d.personagem_id, d.valor)


async def definir_pv(mesa: Mesa, d: a.DadosValorPersonagem) -> str:
    linha, antes, derivados = ficha_em_jogo(mesa, d.personagem_id)
    maximo = antes.pv_maximo(derivados)
    if d.valor and not maximo:
        raise Recusa("O máximo de PV está em 0: restaure-o antes.")
    depois = regras.definir_pv(antes, maximo, d.valor)
    _guardar(linha, depois)
    mesa.registrar(f"PV de {nome_de(linha)} acertados para {depois.pv_atual}.", publico=False)
    return f"Acertar os PV de {nome_de(linha)}"


async def definir_reducao_maximo(mesa: Mesa, d: a.DadosValorPersonagem) -> str:
    linha, antes, derivados = ficha_em_jogo(mesa, d.personagem_id)
    depois = regras.definir_reducao(antes, derivados.pv_maximo, d.valor)
    nome = nome_de(linha)
    if depois != antes:
        _guardar(linha, depois)
        mesa.registrar(f"Máximo de PV de {nome}: {depois.pv_maximo(derivados)}.", publico=False)
        _anunciar_queda(mesa, linha, antes, depois)
    return f"Máximo de PV de {nome}"


def _escudo_de(mesa: Mesa, estado: EstadoSessao, derivados: Derivados) -> int:
    """O que o escudo equipado soma na CA (só com treino)."""
    if "Escudos" not in derivados.proficiencias.armaduras:
        return 0
    armaduras = mesa.acervo.catalogo.armaduras
    return max(
        (
            armaduras[i.item_id].ca
            for i in estado.inventario
            if i.equipado
            and i.item_id in armaduras
            and armaduras[i.item_id].categoria == CategoriaArmadura.ESCUDO
        ),
        default=0,
    )


def _veste_armadura(mesa: Mesa, estado: EstadoSessao) -> bool:
    armaduras = mesa.acervo.catalogo.armaduras
    return any(
        i.equipado
        and i.item_id in armaduras
        and armaduras[i.item_id].categoria != CategoriaArmadura.ESCUDO
        for i in estado.inventario
    )


def _reler(linha: PersonagemDB) -> EstadoSessao:
    """O estado de uma ficha que esta ação já leu, e talvez já tenha regravado."""
    estado = ler(EstadoSessao, linha.estado)
    assert estado is not None
    return estado


def _concentrar(mesa: Mesa, personagem_id: str, magia_id: str | None) -> None:
    linha = mesa.fichas[personagem_id]
    estado = _reler(linha)
    _guardar(linha, estado.model_copy(update={"concentracao_magia_id": magia_id}))


def _outros_com_escudo_da_fe(
    mesa: Mesa, conjurador_id: str, alvo_id: str
) -> list[tuple[PersonagemDB, EstadoSessao]]:
    """Quem, além do alvo, está com o Escudo da Fé desse conjurador."""
    achados = []
    for id_, linha in mesa.fichas.items():
        estado = ler(EstadoSessao, linha.estado) if id_ != alvo_id and linha.estado else None
        if estado and any(_escudo_da_fe_de(x, conjurador_id) for x in estado.ajustes_ca):
            achados.append((linha, estado))
    return achados


def _escudo_da_fe_de(ajuste: AjusteCA, conjurador_id: str) -> bool:
    return (ajuste.efeito, ajuste.conjurador_id) == (EfeitoCA.ESCUDO_DA_FE, conjurador_id)


def _novo_ajuste(
    mesa: Mesa, d: a.DadosAjusteCA, estado: EstadoSessao, derivados: Derivados
) -> AjusteCA:
    """Confere quem conjurou e monta o ajuste a ligar."""
    if d.efeito == EfeitoCA.LIVRE:
        # `DadosAjusteCA` exige os dois para ligar um ajuste livre.
        assert d.nome is not None and d.valor is not None
        return AjusteCA(efeito=d.efeito, nome=d.nome, origem=d.origem or "Mestre", bonus=d.valor)
    conjurador_id = d.conjurador_id or d.personagem_id
    conjurador = mesa.fichas.get(conjurador_id)
    situacao = ler(EstadoSessao, conjurador.estado) if conjurador and conjurador.estado else None
    if conjurador is None or situacao is None:
        raise Recusa("Não achei quem conjurou a magia.")
    ajuste = AjusteCA(
        efeito=d.efeito,
        nome=mesa.acervo.catalogo.magias[d.efeito.value].nome,
        origem=nome_de(conjurador),
        conjurador_id=conjurador_id,
        bonus=BONUS_DE_CA.get(d.efeito, 0),
    )
    if d.efeito == EfeitoCA.ESCUDO_ARCANO and conjurador_id != d.personagem_id:
        raise Recusa("Escudo Arcano só protege quem conjura.")
    if d.efeito == EfeitoCA.ARMADURA_ARCANA:
        if _veste_armadura(mesa, estado):
            raise Recusa("Armadura Arcana não vale em quem veste armadura.")
        ajuste.base = ARMADURA_ARCANA_BASE + _escudo_de(mesa, estado, derivados)
    if d.efeito == EfeitoCA.ESCUDO_DA_FE:
        if regras.morto(situacao) or situacao.pv_atual == 0 or regras.incapacitado(situacao):
            raise Recusa(f"{ajuste.origem} não pode se concentrar agora.")
        outros = _outros_com_escudo_da_fe(mesa, conjurador_id, d.personagem_id)
        if mesa.mestre or conjurador.jogador_id == mesa.quem.jogador_id:
            # A concentração é uma só: conjurar de novo tira do alvo anterior.
            for linha, antes in outros:
                ficam = [x for x in antes.ajustes_ca if not _escudo_da_fe_de(x, conjurador_id)]
                _guardar(linha, antes.model_copy(update={"ajustes_ca": ficam}))
            _concentrar(mesa, conjurador_id, d.efeito.value)
        elif situacao.concentracao_magia_id != d.efeito.value:
            raise Recusa(f"{ajuste.origem} precisa marcar a concentração em {ajuste.nome}.")
        elif outros:
            raise Recusa(f"{ajuste.nome} de {ajuste.origem} já está em outro personagem.")
    return ajuste


async def ajuste_de_ca(mesa: Mesa, d: a.DadosAjusteCA) -> str:
    linha, estado, derivados = ficha_em_jogo(mesa, d.personagem_id)
    if d.efeito == EfeitoCA.LIVRE and not mesa.mestre:
        raise Recusa(SEM_PERMISSAO)

    def e_o_mesmo(x: AjusteCA) -> bool:
        return x.efeito == d.efeito and (d.efeito != EfeitoCA.LIVRE or x.nome == d.nome)

    atual = next((x for x in estado.ajustes_ca if e_o_mesmo(x)), None)
    ficam = [x for x in estado.ajustes_ca if not e_o_mesmo(x)]
    if d.ativo:
        novo = _novo_ajuste(mesa, d, estado, derivados)
        ficam.append(novo)
        nome = novo.nome
    elif atual is None:
        return "Ajuste de CA"
    else:
        nome = atual.nome
    # Relido: conjurar em si mesmo acabou de mudar a concentração desta ficha.
    estado = _reler(linha)
    _guardar(linha, estado.model_copy(update={"ajustes_ca": ficam}))
    conjurador = None
    if atual and atual.conjurador_id and not d.ativo:
        conjurador = mesa.fichas.get(atual.conjurador_id)
    if (
        d.efeito == EfeitoCA.ESCUDO_DA_FE
        and conjurador
        and (mesa.mestre or conjurador.jogador_id == mesa.quem.jogador_id)
    ):
        situacao = ler(EstadoSessao, conjurador.estado)
        if situacao and situacao.concentracao_magia_id == d.efeito.value:
            _concentrar(mesa, conjurador.id, None)
    quem = nome_de(linha)
    mesa.registrar(f"{quem}: {nome}{'' if d.ativo else ' acabou'}.")
    return f"{nome} em {quem}"


def encerrar_efeitos(mesa: Mesa) -> None:
    """Depois de cada ação: tira o que ela fez acabar.

    Escudo da Fé sem a concentração de quem conjurou, e Armadura Arcana em quem vestiu
    armadura. No mesmo passo do desfazer.
    """
    for linha in mesa.fichas.values():
        estado = ler(EstadoSessao, linha.estado) if linha.estado else None
        if estado is None or not estado.ajustes_ca:
            continue
        ficam = []
        for x in estado.ajustes_ca:
            acabou = x.efeito == EfeitoCA.ARMADURA_ARCANA and _veste_armadura(mesa, estado)
            if x.efeito == EfeitoCA.ESCUDO_DA_FE:
                conjurador = mesa.fichas.get(x.conjurador_id) if x.conjurador_id else None
                situacao = ler(EstadoSessao, conjurador.estado) if conjurador else None
                # Ficha ilegível não encerra nada: o mestre é avisado e decide.
                acabou = conjurador is None or (
                    situacao is not None and situacao.concentracao_magia_id != x.efeito.value
                )
            if acabou:
                mesa.registrar(f"{nome_de(linha)}: {x.nome} acabou.")
            else:
                ficam.append(x)
        if len(ficam) != len(estado.ajustes_ca):
            _guardar(linha, estado.model_copy(update={"ajustes_ca": ficam}))


def encerrar_escudo_arcano(mesa: Mesa, personagem_id: str) -> None:
    """Começou o turno de quem o conjurou (ou não haverá mais turno)."""
    linha = mesa.fichas.get(personagem_id)
    estado = ler(EstadoSessao, linha.estado) if linha and linha.estado else None
    if linha is None or estado is None:
        return
    ficam = regras.sem_efeitos(estado, EfeitoCA.ESCUDO_ARCANO)
    if len(ficam) != len(estado.ajustes_ca):
        _guardar(linha, estado.model_copy(update={"ajustes_ca": ficam}))
        mesa.registrar(f"{nome_de(linha)}: Escudo Arcano acabou.")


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
    if d.magia_id and regras.incapacitado(estado):
        raise Recusa(f"{nome_de(linha)} está incapacitado e não pode se concentrar.")
    if d.magia_id:
        # É um novo lançamento, mesmo que da mesma magia: o efeito anterior acaba.
        for outra, antes in _outros_com_escudo_da_fe(mesa, d.personagem_id, alvo_id=""):
            ficam = [x for x in antes.ajustes_ca if not _escudo_da_fe_de(x, d.personagem_id)]
            _guardar(outra, antes.model_copy(update={"ajustes_ca": ficam}))
            mesa.registrar(f"{nome_de(outra)}: Escudo da Fé acabou.")
        estado = _reler(linha)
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
        modificador=-regras.penalidade_exaustao(antes.condicoes),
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
