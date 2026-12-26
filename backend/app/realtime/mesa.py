"""O que toda ação tem à mão (`Mesa`), o registro, as rolagens e o desfazer."""

import copy
import secrets
from dataclasses import dataclass, field
from datetime import UTC, datetime

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import EventoDB, PersonagemDB, SessaoDB
from app.schemas import acoes as a
from app.schemas.api import Identidade, Papel
from app.schemas.base import Dado
from app.schemas.personagem import EstadoSessao
from app.schemas.sessao import (
    FonteRolagem,
    ModoRolagem,
    ModoTelao,
    RegistroEvento,
    Rolagem,
    SituacaoSessao,
    Visibilidade,
)
from app.servicos.acervo import Acervo
from app.servicos.regras_mesa import Recusa
from app.servicos.visao import (
    ID_SESSAO,
    dados_virtuais_liberados,
    ilegiveis,
    imagens_reveladas,
    ler,
    ler_acao,
    pilha_do_desfazer,
    tempo_das_salas,
)

LIMITE_DESFAZER = 20
# O que "desfazer" restaura na sessão; as fichas entram pelo `estado` de cada uma.
CAMPOS_DA_SESSAO = (
    "situacao",
    "sala_atual_id",
    "modo_telao",
    "imagem_telao_id",
    "destaque_telao",
    "destaque_celulares",
    "areas_mapa",
    "imagens_reveladas",
    "pistas_reveladas",
    "npcs_revelados",
    "dados_virtuais",
    "iniciativa",
    "rodada",
    "turno_combatente_id",
    "segundos",
    "contando_desde",
    "tempo_salas",
)
SEM_PERMISSAO = "Você não tem permissão para isso."


class SemAcesso(Recusa):
    """O token deixou de valer."""


class RecusaGravando(Recusa):
    """Recusa, mas o que já foi mudado (limpeza da pilha) precisa ser gravado."""


@dataclass
class Mesa:
    """O que uma ação lê e muda, já dentro da trava."""

    db: AsyncSession
    acervo: Acervo
    quem: Identidade
    sala: SessaoDB
    fichas: dict[str, PersonagemDB]
    registro: list[str] = field(default_factory=list)

    @property
    def mestre(self) -> bool:
        return self.quem.papel == Papel.MESTRE

    @property
    def autor(self) -> str:
        return "Mestre" if self.mestre else (self.quem.nome or "Jogador")

    def novo_id(self, prefixo: str) -> str:
        """Ids em sequência, que não dizem nada sobre o conteúdo e não se repetem."""
        self.sala.proximo_id += 1
        return f"{prefixo}-{self.sala.proximo_id}"

    def registrar(self, texto: str, publico: bool = True) -> None:
        visibilidade = Visibilidade.PUBLICO if publico else Visibilidade.MESTRE
        item = RegistroEvento(
            id=self.novo_id("r"),
            texto=texto,
            criado_em=datetime.now(UTC),
            visibilidade=visibilidade,
        )
        self.registro.append(item.id)
        self.db.add(
            EventoDB(
                sessao_id=ID_SESSAO,
                tipo="registro",
                visibilidade=visibilidade.value,
                dados=item.model_dump(mode="json"),
            )
        )

    def rolagem(
        self,
        dado: Dado,
        resultados: list[int],
        *,
        autor_id: str | None,
        autor_nome: str,
        fonte: FonteRolagem,
        motivo: str = "",
        quantidade: int | None = None,
        modificador: int = 0,
        modo: ModoRolagem = ModoRolagem.NORMAL,
        secreta: bool = False,
    ) -> Rolagem:
        escolher = {
            ModoRolagem.NORMAL: sum,
            ModoRolagem.VANTAGEM: max,
            ModoRolagem.DESVANTAGEM: min,
        }[modo]
        item = Rolagem(
            id=self.novo_id("d"),
            autor_id=autor_id,
            autor_nome=autor_nome,
            dado=dado,
            quantidade=quantidade or len(resultados),
            resultados=resultados,
            modificador=modificador,
            modo=modo,
            total=escolher(resultados) + modificador,
            fonte=fonte,
            motivo=motivo,
            criado_em=datetime.now(UTC),
            secreta=secreta,
        )
        self.db.add(
            EventoDB(
                sessao_id=ID_SESSAO,
                tipo="rolagem",
                visibilidade=(Visibilidade.MESTRE if secreta else Visibilidade.PUBLICO).value,
                dados=item.model_dump(mode="json"),
            )
        )
        return item

    def exigir_dados_virtuais(self, personagem_id: str | None) -> None:
        if not self.mestre and not dados_virtuais_liberados(self.sala, personagem_id):
            raise Recusa("Os dados virtuais não estão liberados. Role o dado e digite o resultado.")


def sortear(dado: Dado, vezes: int = 1) -> list[int]:
    return [secrets.randbelow(dado.faces) + 1 for _ in range(vezes)]


def foto_da_mesa(mesa: Mesa) -> dict:
    foto = {}
    # Sem o que estiver ilegível: o desfazer não guarda (nem devolve) lixo.
    limpos = {
        "imagens_reveladas": imagens_reveladas(mesa.sala),
        "tempo_salas": tempo_das_salas(mesa.sala),
    }
    for campo in CAMPOS_DA_SESSAO:
        valor = limpos[campo] if campo in limpos else getattr(mesa.sala, campo)
        if isinstance(valor, datetime):
            valor = valor.astimezone(UTC).isoformat()
        foto[campo] = copy.deepcopy(valor)
    for id_, linha in mesa.fichas.items():
        foto[f"ficha:{id_}"] = copy.deepcopy(linha.estado)
    return foto


def empilhar(mesa: Mesa, descricao: str, antes: dict, lote: str | None = None) -> None:
    depois = foto_da_mesa(mesa)
    mudancas = {k: [antes.get(k), v] for k, v in depois.items() if antes.get(k) != v}
    if not mudancas:
        return
    pilha = pilha_do_desfazer(mesa.sala)
    item = {
        "id": mesa.novo_id("a"),
        "descricao": descricao,
        "autor": mesa.autor,
        "criadoEm": datetime.now(UTC).isoformat(),
        "mudancas": mudancas,
        "registro": mesa.registro,
    }
    if lote:
        item |= {"lote": lote, "primeira": descricao, "alvos": 1}
        topo = pilha[-1] if pilha else None
        if topo is not None and ler_acao(topo) and topo.get("lote") == lote:
            item = _juntar(topo, item)
            pilha = pilha[:-1]
    mesa.sala.historico = [*pilha, item][-LIMITE_DESFAZER:]


def _juntar(anterior: dict, novo: dict) -> dict:
    """O mesmo toque em mais um alvo: um passo só, do estado de antes do primeiro."""
    mudancas = dict(anterior["mudancas"])
    for chave, (antes, depois) in novo["mudancas"].items():
        mudancas[chave] = [mudancas[chave][0] if chave in mudancas else antes, depois]
    alvos = anterior["alvos"] + 1
    return novo | {
        "descricao": f"{anterior['primeira']} e mais {alvos - 1}",
        "primeira": anterior["primeira"],
        "alvos": alvos,
        "mudancas": mudancas,
        "registro": anterior["registro"] + novo["registro"],
    }


def _volta_ilegivel(chave: str, antes, atual) -> bool:
    """Restaurar `antes` traria de volta algo que não dá para ler."""
    if chave == "iniciativa":
        # O que já está ilegível agora não conta: não é o desfazer que o traz.
        return any(b not in ilegiveis(atual) for b in ilegiveis(antes))
    if chave.startswith("ficha:") and antes is not None:
        return ler(EstadoSessao, antes) is None
    return False


async def desfazer(mesa: Mesa, dados: a.DadosDesfazer) -> None:
    pilha = pilha_do_desfazer(mesa.sala)
    legiveis = [item for item in pilha if ler_acao(item)]
    if not legiveis:
        if mesa.sala.historico == []:
            raise Recusa("Não há o que desfazer.")
        mesa.sala.historico = []
        raise RecusaGravando("A lista do desfazer estava ilegível e foi limpa.")
    ultima = legiveis[-1]
    if dados.acao_id != ultima["id"]:
        raise Recusa(
            f"Depois disso houve outra ação: {ultima['descricao']} ({ultima['autor']}). "
            "Confira antes de desfazer."
        )
    mesa.sala.historico = legiveis[:-1]
    atual = foto_da_mesa(mesa)
    if any(_volta_ilegivel(k, antes, atual.get(k)) for k, (antes, _) in ultima["mudancas"].items()):
        raise RecusaGravando(
            f"Não dá para desfazer “{ultima['descricao']}”: o que havia antes está ilegível. "
            "Ela saiu da lista."
        )
    if any(atual.get(k) != depois for k, (_, depois) in ultima["mudancas"].items()):
        # Mudou por fora (ex.: imagem revelada ou ficha refeita pela API): voltar apagaria isso.
        raise RecusaGravando(
            f"Não dá para desfazer “{ultima['descricao']}”: isso já mudou por outro caminho. "
            "Ela saiu da lista."
        )
    for chave, (antes, depois) in ultima["mudancas"].items():
        # Desfazer um cartão novo não traz o anterior de volta aos celulares: o jogador
        # já o tinha visto (e talvez fechado).
        if chave == "destaque_celulares" and antes and depois:
            antes = None
        if chave.startswith("ficha:"):
            mesa.fichas[chave.removeprefix("ficha:")].estado = antes
        else:
            if chave == "contando_desde" and antes:
                antes = datetime.fromisoformat(antes)
            setattr(mesa.sala, chave, antes)
    # De volta à preparação, o cenário não volta ao telão: pode ser o de uma sala do final.
    if (
        "situacao" in ultima["mudancas"]
        and mesa.sala.situacao == SituacaoSessao.PREPARACAO
        and mesa.sala.modo_telao == ModoTelao.CENARIO
    ):
        mesa.sala.modo_telao = ModoTelao.ESPERA
        mesa.sala.imagem_telao_id = None
    apagar = set(ultima["registro"])
    if apagar:
        # Lê o registro inteiro: cerca de 2,5 MB de pico a cada 1.000 linhas, pouco numa noite.
        consulta = select(EventoDB).where(EventoDB.tipo == "registro")
        for linha in await mesa.db.scalars(consulta):
            if isinstance(linha.dados, dict) and linha.dados.get("id") in apagar:
                await mesa.db.delete(linha)
    mesa.registrar(f"Desfeito: {ultima['descricao']} ({ultima['autor']}).", publico=False)
