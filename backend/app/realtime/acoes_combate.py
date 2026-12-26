"""Combate: participantes, iniciativa, turnos, dano e condições."""

import re

from app.realtime.acoes_personagem import (
    condicionar,
    curar_ficha,
    dar_pv_temporario,
    encerrar_escudo_arcano,
    ferir,
    ficha_em_jogo,
    nome_da_condicao,
    nome_de,
)
from app.realtime.acoes_sessao import mostrar_cenario_sem_comando
from app.realtime.mesa import SEM_PERMISSAO, Mesa, sortear
from app.schemas import acoes as a
from app.schemas.api import TipoAlvo
from app.schemas.base import Dado
from app.schemas.personagem import EstadoSessao
from app.schemas.sessao import (
    CombatenteMestre,
    FonteRolagem,
    ModoRolagem,
    ModoTelao,
    TipoCombatente,
)
from app.servicos import regras_mesa as regras
from app.servicos.acervo import criaturas
from app.servicos.regras_mesa import Recusa
from app.servicos.visao import (
    combatentes,
    estado_publico,
    ilegiveis,
    ler,
    ler_personagem,
    personagens,
    pior_estado,
)


async def _lista(mesa: Mesa) -> list[CombatenteMestre]:
    return combatentes(mesa.sala, await personagens(mesa.db))


def _em_combate(mesa: Mesa) -> None:
    if not mesa.sala.rodada:
        raise Recusa("Não há combate em andamento.")


def _gravar_combate(mesa: Mesa, lista: list[CombatenteMestre]) -> None:
    """Quem tira mais age primeiro; no empate, fica a ordem em que já estavam."""
    lista = sorted(lista, key=lambda c: (c.aguardando_iniciativa, -c.iniciativa))
    # `model_copy` não valida: um valor inválido vira rollback aqui, e não fica no banco.
    validos = [CombatenteMestre.model_validate(c.model_dump()) for c in lista]
    # O que já estava ilegível continua gravado, para o desfazer e o aviso ao mestre.
    mesa.sala.iniciativa = [c.model_dump(mode="json") for c in validos] + ilegiveis(
        mesa.sala.iniciativa
    )


def _achar(lista: list[CombatenteMestre], combatente_id: str) -> CombatenteMestre:
    for c in lista:
        if c.id == combatente_id:
            return c
    raise Recusa("Esse combatente não está no combate.")


def _trocar(mesa: Mesa, lista: list[CombatenteMestre], novo: CombatenteMestre) -> None:
    _gravar_combate(mesa, [novo if c.id == novo.id else c for c in lista])


async def _estatisticas(mesa: Mesa, c: CombatenteMestre):
    tipo = TipoAlvo.MONSTRO if c.tipo == TipoCombatente.MONSTRO else TipoAlvo.NPC
    criatura = (await criaturas(mesa.db, mesa.acervo, tipo)).get(c.referencia_id)
    return criatura.mestre.estatisticas if criatura else None


def bonus_de_iniciativa(criatura) -> int:
    # ponytail: o contrato não tem o campo; as notas trazem "Iniciativa +N" quando difere
    # do modificador de Destreza (ex.: wight). Vira campo se o mestre precisar editar.
    if achou := re.search(r"Iniciativa ([+-]\d+)", criatura.mestre.notas):
        return int(achou.group(1))
    estatisticas = criatura.mestre.estatisticas
    return (estatisticas.atributos.destreza - 10) // 2


def _nomes_das_copias(lista: list[CombatenteMestre], base: str, quantidade: int) -> list[str]:
    usados = {c.nome for c in lista}
    mesmos = base in usados or any(re.fullmatch(rf"{re.escape(base)} \d+", n) for n in usados)
    if quantidade == 1 and not mesmos:
        return [base]
    livres = (f"{base} {n}" for n in range(1, 1000) if f"{base} {n}" not in usados)
    return [next(livres) for _ in range(quantidade)]


async def _criar_criaturas(
    mesa: Mesa,
    lista: list[CombatenteMestre],
    tipo: TipoAlvo,
    referencia_id: str,
    quantidade: int,
    *,
    nome: str | None = None,
    iniciativa: int | None = None,
    oculto: bool = False,
    pv_temporario: int = 0,
) -> list[str]:
    criatura = (await criaturas(mesa.db, mesa.acervo, tipo)).get(referencia_id)
    if criatura is None:
        raise Recusa("Criatura não encontrada.")
    estatisticas = criatura.mestre.estatisticas
    if estatisticas is None:
        raise Recusa(f"{criatura.publico.nome} não tem estatísticas de combate.")
    if len(lista) + quantidade > 60:
        raise Recusa("São combatentes demais.")
    nomes = _nomes_das_copias(lista, nome or criatura.publico.nome, quantidade)
    if iniciativa is None:
        # Criaturas iguais rolam uma vez só. Secreta: o total revela o bônus.
        bonus = bonus_de_iniciativa(criatura)
        iniciativa = mesa.rolagem(
            Dado.D20,
            sortear(Dado.D20),
            autor_id=None,
            autor_nome="Mestre",
            fonte=FonteRolagem.VIRTUAL,
            motivo=f"Iniciativa: {nomes[0]}",
            modificador=bonus,
            secreta=True,
        ).total
    for um_nome in nomes:
        lista.append(
            CombatenteMestre(
                id=mesa.novo_id("c"),
                tipo=TipoCombatente(tipo.value),
                referencia_id=referencia_id,
                nome=um_nome,
                iniciativa=iniciativa,
                imagem_id=criatura.publico.imagem_id,
                pv_atual=estatisticas.pv,
                pv_maximo=estatisticas.pv,
                pv_temporario=pv_temporario,
                ca=estatisticas.ca,
                oculto=oculto,
            )
        )
    return nomes


def _criar_personagem(
    mesa: Mesa,
    lista: list[CombatenteMestre],
    personagem_id: str,
    iniciativa: int | None = None,
    oculto: bool = False,
) -> str:
    linha, estado, derivados = ficha_em_jogo(mesa, personagem_id)
    if any(c.tipo == TipoCombatente.PERSONAGEM and c.referencia_id == personagem_id for c in lista):
        raise Recusa(f"{nome_de(linha)} já está no combate.")
    lista.append(
        CombatenteMestre(
            id=mesa.novo_id("c"),
            tipo=TipoCombatente.PERSONAGEM,
            referencia_id=personagem_id,
            nome=nome_de(linha),
            iniciativa=iniciativa or 0,
            aguardando_iniciativa=iniciativa is None,
            imagem_id=linha.retrato_imagem_id,
            pv_atual=estado.pv_atual,
            pv_maximo=estado.pv_maximo(derivados),
            pv_temporario=estado.pv_temporario,
            ca=estado.ca(derivados),
            condicoes=estado.condicoes,
            oculto=oculto,
        )
    )
    return nome_de(linha)


async def iniciar_combate(mesa: Mesa, d: a.DadosIniciarCombate) -> str:
    if mesa.sala.rodada:
        raise Recusa("Já há um combate: encerre-o ou adicione combatentes a ele.")
    monstros = list(d.monstros)
    if d.encontro_id:
        salas = mesa.acervo.aventura.salas if mesa.acervo.aventura else []
        encontro = next(
            (e for s in salas for e in s.mestre.encontros if e.id == d.encontro_id), None
        )
        if encontro is None:
            raise Recusa("Não há esse encontro na aventura.")
        monstros += [
            a.MonstrosDoCombate(monstro_id=m.monstro_id, quantidade=m.quantidade)
            for m in encontro.monstros
        ]
    ids = d.personagem_ids
    if ids is None:
        ids = [
            linha.id
            for linha in sorted(mesa.fichas.values(), key=nome_de)
            if linha.finalizado and linha.estado and linha.derivados and ler_personagem(linha)
        ]
    # Sobras ilegíveis de um combate anterior não entram no novo.
    mesa.sala.iniciativa = []
    lista: list[CombatenteMestre] = []
    for personagem_id in ids:
        _criar_personagem(mesa, lista, personagem_id)
    for m in monstros:
        await _criar_criaturas(
            mesa, lista, TipoAlvo.MONSTRO, m.monstro_id, m.quantidade, oculto=m.oculto
        )
    _gravar_combate(mesa, lista)
    mesa.sala.rodada = 1
    mesa.sala.turno_combatente_id = None
    # O telão acompanha: a lista pública do combate não mostra nada escondido.
    mesa.sala.modo_telao = ModoTelao.COMBATE
    mesa.sala.imagem_telao_id = None
    mesa.sala.destaque_telao = None
    mesa.registrar("O combate começou. Rolem iniciativa!")
    return "Iniciar o combate"


async def adicionar_combatente(mesa: Mesa, d: a.DadosAdicionarCombatente) -> str:
    _em_combate(mesa)
    lista = await _lista(mesa)
    if d.personagem_id:
        nome = _criar_personagem(mesa, lista, d.personagem_id, d.iniciativa, d.oculto)
        nomes = [nome]
    else:
        tipo = TipoAlvo.MONSTRO if d.monstro_id else TipoAlvo.NPC
        referencia_id = d.monstro_id or d.npc_id
        assert referencia_id is not None  # `DadosAdicionarCombatente` exige um dos três
        nomes = await _criar_criaturas(
            mesa,
            lista,
            tipo,
            referencia_id,
            d.quantidade,
            nome=d.nome,
            iniciativa=d.iniciativa,
            oculto=d.oculto,
            pv_temporario=d.pv_temporario,
        )
    _gravar_combate(mesa, lista)
    mesa.registrar(f"Entraram no combate: {', '.join(nomes)}.", publico=not d.oculto)
    return f"Adicionar {', '.join(nomes)}"


async def definir_iniciativa(mesa: Mesa, d: a.DadosIniciativa) -> str:
    _em_combate(mesa)
    lista = await _lista(mesa)
    if not mesa.mestre:
        proprio = next((c for c in lista if c.id == d.combatente_id), None)
        linha = mesa.fichas.get(proprio.referencia_id) if proprio else None
        if not (
            proprio
            and proprio.tipo == TipoCombatente.PERSONAGEM
            and linha
            and linha.jogador_id == mesa.quem.jogador_id
        ):
            raise Recusa(SEM_PERMISSAO)
    c = _achar(lista, d.combatente_id)
    if not mesa.mestre and not c.aguardando_iniciativa:
        raise Recusa("Você já informou a iniciativa. Para corrigir, fale com o mestre.")
    valor = d.valor
    if valor is None:
        penalidade = 0
        personagem = c.tipo == TipoCombatente.PERSONAGEM
        if personagem:
            linha, estado, derivados = ficha_em_jogo(mesa, c.referencia_id)
            mesa.exigir_dados_virtuais(linha.id)
            penalidade = regras.penalidade_exaustao(estado.condicoes)
            bonus = derivados.iniciativa
        else:
            tipo = TipoAlvo.MONSTRO if c.tipo == TipoCombatente.MONSTRO else TipoAlvo.NPC
            criatura = (await criaturas(mesa.db, mesa.acervo, tipo)).get(c.referencia_id)
            bonus = (
                bonus_de_iniciativa(criatura) if criatura and criatura.mestre.estatisticas else 0
            )
        valor = mesa.rolagem(
            Dado.D20,
            sortear(Dado.D20, 1 if d.modo == ModoRolagem.NORMAL else 2),
            quantidade=1,
            modo=d.modo,
            autor_id=c.referencia_id if personagem else None,
            autor_nome=c.nome if personagem else "Mestre",
            fonte=FonteRolagem.VIRTUAL,
            motivo="Iniciativa" if personagem else f"Iniciativa: {c.nome}",
            modificador=bonus - penalidade,
            secreta=not personagem,
        ).total
    _trocar(mesa, lista, c.model_copy(update={"iniciativa": valor, "aguardando_iniciativa": False}))
    return f"Iniciativa de {c.nome}: {valor}"


async def desempatar(mesa: Mesa, d: a.DadosDesempate) -> str:
    _em_combate(mesa)
    lista = await _lista(mesa)
    por_id = {c.id: c for c in lista}
    if sorted(d.ids) != sorted(por_id):
        raise Recusa("Mande todos os combatentes, cada um uma vez.")
    nova = [por_id[i] for i in d.ids]
    chaves = [(c.aguardando_iniciativa, -c.iniciativa) for c in nova]
    if chaves != sorted(chaves):
        raise Recusa("Só quem empatou pode trocar de lugar.")
    _gravar_combate(mesa, nova)
    return "Desempatar a iniciativa"


def _age(mesa: Mesa, c: CombatenteMestre) -> bool:
    """Criatura derrotada e personagem morto perdem a vez; personagem caído não."""
    if c.tipo != TipoCombatente.PERSONAGEM:
        return c.pv_atual > 0
    linha = mesa.fichas.get(c.referencia_id)
    estado = ler(EstadoSessao, linha.estado) if linha else None
    return estado is None or not regras.morto(estado)


def _avancar(mesa: Mesa, lista: list[CombatenteMestre], fora: str | None = None) -> None:
    """Passa a vez ao próximo que age (menos `fora`), contando as rodadas."""
    ids = [c.id for c in lista]
    atual = mesa.sala.turno_combatente_id
    inicio = ids.index(atual) + 1 if atual in ids else 0
    for passo in range(len(lista)):
        indice = inicio + passo
        c = lista[indice % len(lista)]
        if c.id == fora or not _age(mesa, c):
            continue
        if indice >= len(lista):
            mesa.sala.rodada += 1
            mesa.registrar(f"Rodada {mesa.sala.rodada}.")
        mesa.sala.turno_combatente_id = c.id
        if c.tipo == TipoCombatente.PERSONAGEM:
            encerrar_escudo_arcano(mesa, c.referencia_id)
        return
    raise Recusa("Ninguém no combate pode agir.")


async def proximo_turno(mesa: Mesa, _: a.Vazio) -> str:
    _em_combate(mesa)
    _avancar(mesa, await _lista(mesa))
    return "Passar o turno"


async def dano_combatente(mesa: Mesa, d: a.DadosDanoCombatente) -> str:
    _em_combate(mesa)
    lista = await _lista(mesa)
    c = _achar(lista, d.combatente_id)
    if c.tipo == TipoCombatente.PERSONAGEM:
        valor = sum(x.valor for x in d.danos)
        return ferir(mesa, c.referencia_id, valor, d.critico, d.reduz_maximo)
    if d.reduz_maximo:
        raise Recusa("Só o máximo de PV de um personagem pode ser reduzido.")
    estatisticas = await _estatisticas(mesa, c)
    total = regras.dano_em_criatura(
        [(x.valor, x.tipo_dano) for x in d.danos],
        resistencias=estatisticas.resistencias if estatisticas else [],
        vulnerabilidades=estatisticas.vulnerabilidades if estatisticas else [],
        imunidades=estatisticas.imunidades if estatisticas else [],
        petrificado=regras.PETRIFICADO in c.condicoes,
    )
    pv, temporario = regras.absorver(c.pv_atual, c.pv_temporario, total)
    _trocar(mesa, lista, c.model_copy(update={"pv_atual": pv, "pv_temporario": temporario}))
    mesa.registrar(
        f"{c.nome} sofreu {total} de dano ({pv}/{c.pv_maximo} PV, {temporario} temporários).",
        publico=False,
    )
    if not c.oculto:
        derrotado = pv == 0 and c.pv_atual > 0
        mesa.registrar(f"{c.nome} foi {'derrotado' if derrotado else 'atingido'}.")
    return f"{total} de dano em {c.nome}"


async def cura_combatente(mesa: Mesa, d: a.DadosValorCombatente) -> str:
    _em_combate(mesa)
    lista = await _lista(mesa)
    c = _achar(lista, d.combatente_id)
    if c.tipo == TipoCombatente.PERSONAGEM:
        return curar_ficha(mesa, c.referencia_id, d.valor)
    pv = min(c.pv_maximo, c.pv_atual + d.valor)
    mudancas: dict[str, int | None] = {"pv_atual": pv}
    if pv > c.pv_atual:
        # Recuperou PV de verdade: o estado nas telas pode voltar a melhorar.
        mudancas["melhor_estado_publico"] = None
    _trocar(mesa, lista, c.model_copy(update=mudancas))
    mesa.registrar(f"{c.nome} recuperou PV ({pv}/{c.pv_maximo}).", publico=False)
    return f"Cura de {d.valor} em {c.nome}"


async def pv_temporario_combatente(mesa: Mesa, d: a.DadosValorCombatente) -> str:
    _em_combate(mesa)
    lista = await _lista(mesa)
    c = _achar(lista, d.combatente_id)
    if c.tipo == TipoCombatente.PERSONAGEM:
        return dar_pv_temporario(mesa, c.referencia_id, d.valor)
    _trocar(mesa, lista, c.model_copy(update={"pv_temporario": d.valor}))
    mesa.registrar(f"{c.nome} está com {d.valor} PV temporários.", publico=False)
    return f"PV temporários de {c.nome}: {d.valor}"


async def condicao_combatente(mesa: Mesa, d: a.DadosCondicaoCombatente) -> str:
    _em_combate(mesa)
    lista = await _lista(mesa)
    c = _achar(lista, d.combatente_id)
    if c.tipo == TipoCombatente.PERSONAGEM:
        return condicionar(mesa, c.referencia_id, d.condicao_id, d.ativa)
    condicao = nome_da_condicao(mesa, d.condicao_id)
    estatisticas = await _estatisticas(mesa, c)
    if d.ativa and estatisticas and d.condicao_id in estatisticas.imunidades_condicao:
        raise Recusa(f"{c.nome} é imune a {condicao}.")
    novas = regras.mudar_condicao(c.condicoes, d.condicao_id, d.ativa)
    if novas != c.condicoes:
        _trocar(mesa, lista, c.model_copy(update={"condicoes": novas}))
        mesa.registrar(f"{c.nome}: {condicao}{'' if d.ativa else ' acabou'}.", publico=not c.oculto)
    return f"{condicao} em {c.nome}"


async def editar_combatente(mesa: Mesa, d: a.DadosEditarCombatente) -> str:
    _em_combate(mesa)
    lista = await _lista(mesa)
    c = _achar(lista, d.combatente_id)
    mudancas = {k: v for k, v in (("nome", d.nome), ("oculto", d.oculto)) if v is not None}
    _trocar(mesa, lista, c.model_copy(update=mudancas))
    if c.oculto and d.oculto is False:
        mesa.registrar(f"{d.nome or c.nome} apareceu.")
    return f"Editar {c.nome}"


async def trocar_bloco(mesa: Mesa, d: a.DadosTrocarBloco) -> str:
    """O monstro passa a usar outro bloco, sem sair do lugar na luta."""
    _em_combate(mesa)
    lista = await _lista(mesa)
    c = _achar(lista, d.combatente_id)
    if c.tipo != TipoCombatente.MONSTRO:
        raise Recusa("Só o bloco de um monstro pode ser trocado.")
    monstro = (await criaturas(mesa.db, mesa.acervo, TipoAlvo.MONSTRO)).get(d.monstro_id)
    if monstro is None:
        raise Recusa("Criatura não encontrada.")
    bloco = monstro.mestre.estatisticas
    visto = estado_publico(c)
    mudancas = {
        "referencia_id": monstro.id,
        "pv_atual": min(c.pv_atual, bloco.pv),
        "pv_maximo": bloco.pv,
        "ca": bloco.ca,
        "melhor_estado_publico": None,
    }
    novo = c.model_copy(update=mudancas)
    # Jogador e telão nunca veem o estado melhorar só porque o bloco mudou.
    if pior_estado(visto, estado_publico(novo)) != estado_publico(novo):
        novo = novo.model_copy(update={"melhor_estado_publico": visto})
    if d.mudar_nome:
        outros = [x for x in lista if x.id != c.id]
        [nome] = _nomes_das_copias(outros, monstro.publico.nome, 1)
        novo = novo.model_copy(update={"nome": nome})
    if d.mudar_imagem:
        novo = novo.model_copy(update={"imagem_id": monstro.publico.imagem_id})
    _trocar(mesa, lista, novo)
    mesa.registrar(
        f"{c.nome} trocou de bloco: {c.referencia_id} → {monstro.id} "
        f"({novo.pv_atual}/{novo.pv_maximo} PV).",
        publico=False,
    )
    return f"Trocar o bloco de {c.nome}"


async def remover_combatente(mesa: Mesa, d: a.AlvoCombatente) -> str:
    _em_combate(mesa)
    lista = await _lista(mesa)
    c = _achar(lista, d.combatente_id)
    restantes = [x for x in lista if x.id != c.id]
    if mesa.sala.turno_combatente_id == c.id:
        # A vez passa para o próximo antes de ele sair.
        if any(_age(mesa, x) for x in restantes):
            _avancar(mesa, lista, fora=c.id)
        else:
            mesa.sala.turno_combatente_id = None
    _gravar_combate(mesa, restantes)
    if c.tipo == TipoCombatente.PERSONAGEM:
        encerrar_escudo_arcano(mesa, c.referencia_id)
    mesa.registrar(f"{c.nome} saiu do combate.", publico=not c.oculto)
    return f"Remover {c.nome}"


async def encerrar_combate(mesa: Mesa, _: a.Vazio) -> str:
    # É a saída de um combate estragado: vale também com sobras e sem rodada.
    if not mesa.sala.iniciativa:
        _em_combate(mesa)
    for personagem_id in mesa.fichas:
        encerrar_escudo_arcano(mesa, personagem_id)
    mesa.sala.iniciativa = []
    mesa.sala.rodada = 0
    mesa.sala.turno_combatente_id = None
    # O telão volta ao cenário da sala, se ainda estava na lista do combate.
    if mesa.sala.modo_telao == ModoTelao.COMBATE:
        await mostrar_cenario_sem_comando(mesa)
    mesa.registrar("O combate acabou.")
    return "Encerrar o combate"
