"""Regras do SRD 5.2.1 aplicadas durante o jogo. Funções puras: recebem o estado e devolvem outro.

Testes contra a morte: `sucessos == 3` é estável e `falhas == 3` é morto.
"""

from collections.abc import Collection

from app.schemas.base import TipoDano
from app.schemas.personagem import (
    AjusteCA,
    Derivados,
    EfeitoCA,
    EstadoSessao,
    TestesContraMorte,
)

INCONSCIENTE = "inconsciente"
CAIDO = "caido"
EXAUSTAO = "exaustao"
PETRIFICADO = "petrificado"
# Incapacitado e as condições que o incluem (SRD 5.2.1): quebram a concentração.
INCAPACITANTES = frozenset(
    {"incapacitado", "atordoado", "inconsciente", "paralisado", "petrificado"}
)
NIVEL_MORTAL_DE_EXAUSTAO = 6


class Recusa(ValueError):
    """Ação que as regras ou a mesa não permitem. A mensagem vai para quem pediu."""


def morto(estado: EstadoSessao) -> bool:
    return estado.testes_contra_morte.falhas >= 3


def incapacitado(estado: EstadoSessao) -> bool:
    return not INCAPACITANTES.isdisjoint(estado.condicoes)


def _vivo(estado: EstadoSessao) -> None:
    if morto(estado):
        raise Recusa("O personagem morreu.")


def mudar_condicao(condicoes: list[str], condicao: str, ativa: bool) -> list[str]:
    """Condições não se acumulam, menos Exaustão (um item por nível, até 6)."""
    if condicao == EXAUSTAO:
        if ativa:
            if condicoes.count(EXAUSTAO) >= NIVEL_MORTAL_DE_EXAUSTAO:
                raise Recusa("Já são 6 níveis de exaustão.")
            return [*condicoes, EXAUSTAO]
        nova = list(condicoes)
        if EXAUSTAO in nova:
            nova.remove(EXAUSTAO)
        return nova
    if ativa:
        return condicoes if condicao in condicoes else [*condicoes, condicao]
    return [c for c in condicoes if c != condicao]


def sem_efeitos(estado: EstadoSessao, *efeitos: EfeitoCA) -> list[AjusteCA]:
    """Os ajustes de CA que sobram sem esses efeitos."""
    return [a for a in estado.ajustes_ca if a.efeito not in efeitos]


def _com_testes(estado: EstadoSessao, sucessos: int, falhas: int) -> EstadoSessao:
    testes = TestesContraMorte(sucessos=sucessos, falhas=min(falhas, 3))
    return estado.model_copy(update={"testes_contra_morte": testes})


def _derrubar(estado: EstadoSessao) -> EstadoSessao:
    condicoes = mudar_condicao(estado.condicoes, INCONSCIENTE, True)
    condicoes = mudar_condicao(condicoes, CAIDO, True)
    estado = estado.model_copy(
        update={"pv_atual": 0, "condicoes": condicoes, "concentracao_magia_id": None}
    )
    return _com_testes(estado, 0, 0)


def _levantar(estado: EstadoSessao, pv: int) -> EstadoSessao:
    """De 0 PV para `pv`: acorda, mas continua caído até gastar o movimento."""
    condicoes = mudar_condicao(estado.condicoes, INCONSCIENTE, False)
    estado = estado.model_copy(update={"pv_atual": pv, "condicoes": condicoes})
    return _com_testes(estado, 0, 0)


def matar(estado: EstadoSessao) -> EstadoSessao:
    return _com_testes(_derrubar(estado), 0, 3)


def absorver(pv: int, temporario: int, dano: int) -> tuple[int, int]:
    """PV e PV temporários depois do dano; os temporários saem primeiro."""
    absorvido = min(temporario, dano)
    return max(0, pv - (dano - absorvido)), temporario - absorvido


def sofrer_dano(
    estado: EstadoSessao, pv_maximo: int, dano: int, critico: bool = False
) -> EstadoSessao:
    _vivo(estado)
    if dano <= 0:
        return estado
    absorvido = min(estado.pv_temporario, dano)
    resto = dano - absorvido
    estado = estado.model_copy(update={"pv_temporario": estado.pv_temporario - absorvido})
    if estado.pv_atual == 0:
        testes = estado.testes_contra_morte
        if resto >= pv_maximo:
            return _com_testes(estado, 0, 3)
        # Quem estava estável volta a rolar do zero.
        sucessos = 0 if testes.sucessos >= 3 else testes.sucessos
        return _com_testes(estado, sucessos, testes.falhas + (2 if critico else 1))
    if resto < estado.pv_atual:
        return estado.model_copy(update={"pv_atual": estado.pv_atual - resto})
    # Morte instantânea: o que sobra depois de 0 PV chega ao máximo.
    sobra = resto - estado.pv_atual
    estado = _derrubar(estado)
    return _com_testes(estado, 0, 3) if sobra >= pv_maximo else estado


def curar(estado: EstadoSessao, pv_maximo: int, valor: int) -> EstadoSessao:
    _vivo(estado)
    if valor <= 0:
        return estado
    pv = min(pv_maximo, estado.pv_atual + valor)
    if estado.pv_atual == 0:
        return _levantar(estado, pv)
    return estado.model_copy(update={"pv_atual": pv})


def definir_reducao(estado: EstadoSessao, pv_maximo: int, reducao: int) -> EstadoSessao:
    """Quanto o máximo de PV fica reduzido; `pv_maximo` é o da ficha.

    Os PV atuais não passam do novo máximo, e quem chega a máximo 0 morre (SRD 5.2.1,
    "Hit Point Maximum of 0").
    """
    reducao = min(pv_maximo, max(0, reducao))
    novo = estado.model_copy(
        update={
            "reducao_pv_maximo": reducao,
            "pv_atual": min(estado.pv_atual, pv_maximo - reducao),
        }
    )
    if reducao < pv_maximo:
        return novo
    return matar(novo)


def definir_pv(estado: EstadoSessao, pv_maximo: int, valor: int) -> EstadoSessao:
    """Correção do mestre: vale mesmo para quem morreu."""
    pv = min(pv_maximo, max(0, valor))
    if pv == 0:
        return estado if estado.pv_atual == 0 else _derrubar(estado)
    if estado.pv_atual == 0:
        return _levantar(estado, pv)
    return estado.model_copy(update={"pv_atual": pv})


def _a_zero(estado: EstadoSessao) -> None:
    _vivo(estado)
    if estado.pv_atual > 0:
        raise Recusa("O personagem não está com 0 PV.")


def penalidade_exaustao(condicoes: list[str]) -> int:
    """O que sai de todo teste de d20: 2 por nível (SRD p. 181)."""
    return 2 * condicoes.count(EXAUSTAO)


def salvaguarda_contra_morte(estado: EstadoSessao, d20: int) -> EstadoSessao:
    _a_zero(estado)
    testes = estado.testes_contra_morte
    if testes.sucessos >= 3:
        raise Recusa("O personagem está estável.")
    if d20 == 20:
        return _levantar(estado, 1)
    if d20 - penalidade_exaustao(estado.condicoes) >= 10:
        sucessos = testes.sucessos + 1
        return _com_testes(estado, sucessos, 0 if sucessos >= 3 else testes.falhas)
    return _com_testes(estado, testes.sucessos, testes.falhas + (2 if d20 == 1 else 1))


def estabilizar(estado: EstadoSessao) -> EstadoSessao:
    _a_zero(estado)
    return _com_testes(estado, 3, 0)


def _pode_descansar(estado: EstadoSessao) -> None:
    _vivo(estado)
    if estado.pv_atual == 0:
        raise Recusa("Para descansar é preciso ter pelo menos 1 PV.")


def descanso_curto(
    estado: EstadoSessao, derivados: Derivados, faces: int, nivel: int, resultados: list[int]
) -> EstadoSessao:
    """`resultados` são os Dados de Vida rolados, um por dado gasto."""
    _pode_descansar(estado)
    if len(resultados) > nivel - estado.dados_vida_gastos:
        raise Recusa("Não há tantos Dados de Vida para gastar.")
    if any(not 1 <= r <= faces for r in resultados):
        raise Recusa(f"Resultado fora do intervalo de um d{faces}.")
    constituicao = derivados.modificadores.constituicao
    cura = sum(max(1, r + constituicao) for r in resultados)
    gastos = dict(estado.usos_gastos)
    for uso in derivados.usos:
        if uso.id not in gastos:
            continue
        if uso.recupera == "descanso-curto":
            del gastos[uso.id]
        elif uso.recupera_no_descanso_curto:
            gastos[uso.id] = max(0, gastos[uso.id] - uso.recupera_no_descanso_curto)
            if not gastos[uso.id]:
                del gastos[uso.id]
    return estado.model_copy(
        update={
            "pv_atual": min(estado.pv_maximo(derivados), estado.pv_atual + cura),
            "dados_vida_gastos": estado.dados_vida_gastos + len(resultados),
            "usos_gastos": gastos,
            # Em uma hora, essas magias já acabaram (10 minutos e 1 rodada).
            "ajustes_ca": sem_efeitos(estado, EfeitoCA.ESCUDO_DA_FE, EfeitoCA.ESCUDO_ARCANO),
            # Nenhuma concentração dos níveis 1 e 2 passa de 1 hora.
            "concentracao_magia_id": None,
        }
    )


def descanso_longo(estado: EstadoSessao, derivados: Derivados, humano: bool) -> EstadoSessao:
    _pode_descansar(estado)
    estado = estado.model_copy(
        update={
            "pv_atual": derivados.pv_maximo,
            "reducao_pv_maximo": 0,
            # Só o ajuste livre é o mestre que tira.
            "ajustes_ca": [a for a in estado.ajustes_ca if a.efeito == EfeitoCA.LIVRE],
            "pv_temporario": 0,
            "dados_vida_gastos": 0,
            "usos_gastos": {},
            "espacos_magia_gastos": [],
            "condicoes": mudar_condicao(estado.condicoes, EXAUSTAO, False),
            "concentracao_magia_id": None,
            # Engenhoso: o humano ganha Inspiração Heroica ao fim do descanso longo.
            "inspiracao": estado.inspiracao or humano,
        }
    )
    return _com_testes(estado, 0, 0)


def dano_em_criatura(
    danos: list[tuple[int, TipoDano | None]],
    resistencias: Collection[TipoDano] = (),
    vulnerabilidades: Collection[TipoDano] = (),
    imunidades: Collection[TipoDano] = (),
    petrificado: bool = False,
) -> int:
    """Soma dos danos de um acerto: cada tipo passa por resistência e depois vulnerabilidade."""
    total = 0
    for valor, tipo in danos:
        if tipo in imunidades:
            continue
        if petrificado or tipo in resistencias:
            valor //= 2
        if tipo in vulnerabilidades:
            valor *= 2
        total += valor
    return total
