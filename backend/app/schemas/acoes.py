"""Mensagens que o cliente manda pelo WebSocket: `{"tipo", "dados", "ref"}`.

`ref` é opcional: o servidor a devolve em `acao.confirmada` ou `sistema.erro`.
O papel vem do token de `sistema.autenticar`, nunca da mensagem.
"""

from enum import StrEnum
from typing import Annotated, Literal

from pydantic import AfterValidator, Field, StringConstraints, model_validator

from app.schemas.base import (
    Esquema,
    Id,
    IdCondicao,
    IdEquipamento,
    IdImagem,
    IdMagia,
    IdMonstro,
    IdNpc,
    IdPista,
    IdSala,
    TipoDano,
    tem_texto,
)
from app.schemas.personagem import EfeitoCA
from app.schemas.sessao import Alvo, AreaMapa, ModoRolagem, ModoTelao, NovaRolagem

type Valor = Annotated[int, Field(ge=0, le=9999)]
type Delta = Annotated[int, Field(ge=-9999, le=9999)]
type Copias = Annotated[int, Field(ge=1, le=20)]
type Iniciativa = Annotated[int, Field(ge=-20, le=99)]


def _visivel(texto: str) -> str:
    if not tem_texto(texto):
        raise ValueError("precisa de ao menos um caractere visível")
    return texto


_SEM_SOBRAS = StringConstraints(strip_whitespace=True, min_length=1)
type Nome = Annotated[str, _SEM_SOBRAS, Field(max_length=80), AfterValidator(_visivel)]
type NomeDeItem = Annotated[str, _SEM_SOBRAS, Field(max_length=120), AfterValidator(_visivel)]


class Vazio(Esquema):
    pass


class _Acao(Esquema):
    ref: Annotated[str, Field(max_length=40)] | None = None


# Conexão
class Ping(_Acao):
    tipo: Literal["sistema.ping"] = "sistema.ping"
    dados: Vazio = Vazio()


class DadosToken(Esquema):
    token: Annotated[str, Field(min_length=1, max_length=200)]


class Autenticar(_Acao):
    tipo: Literal["sistema.autenticar"] = "sistema.autenticar"
    dados: DadosToken


class DadosConferir(Esquema):
    ref: Annotated[str, Field(min_length=1, max_length=40)]
    """O `ref` da ação cuja resposta se perdeu."""
    instancia: Annotated[str, Field(max_length=40)]
    """A de `sistema.conectado` quando a ação foi mandada."""


class Conferir(_Acao):
    tipo: Literal["sistema.conferir"] = "sistema.conferir"
    dados: DadosConferir


# Sessão (mestre)
class SessaoIniciar(_Acao):
    tipo: Literal["sessao.iniciar"] = "sessao.iniciar"
    dados: Vazio = Vazio()


class SessaoPausar(_Acao):
    tipo: Literal["sessao.pausar"] = "sessao.pausar"
    dados: Vazio = Vazio()


class SessaoEncerrar(_Acao):
    tipo: Literal["sessao.encerrar"] = "sessao.encerrar"
    dados: Vazio = Vazio()


class DadosMudarSala(Esquema):
    sala_id: IdSala | None


class MudarSala(_Acao):
    tipo: Literal["sessao.sala"] = "sessao.sala"
    dados: DadosMudarSala


class DadosMudarTelao(Esquema):
    modo: ModoTelao
    imagem_id: IdImagem | None = None
    """Em `imagem`, informe `imagemId` ou `alvo`. Em `cenario`, o padrão é o da sala atual.
    Sem imagem, o telão mostra um cartão com o nome."""
    alvo: Alvo | None = None
    """Só em `imagem`: cartão de sala, monstro, NPC, personagem ou pista."""


class MudarTelao(_Acao):
    tipo: Literal["sessao.telao"] = "sessao.telao"
    dados: DadosMudarTelao


class DadosMostrarCelulares(Esquema):
    alvo: Alvo | None
    """Nulo: tira o cartão dos celulares."""


class MostrarCelulares(_Acao):
    """Abre um cartão nos celulares e revela o que ele mostra (imagem, NPC ou pista)."""

    tipo: Literal["sessao.celulares"] = "sessao.celulares"
    dados: DadosMostrarCelulares


class DadosMapa(Esquema):
    imagem_id: IdImagem
    areas: list[AreaMapa] = Field(max_length=40)
    """Todas as áreas reveladas (lista vazia cobre o mapa inteiro)."""


class MudarMapa(_Acao):
    tipo: Literal["sessao.mapa"] = "sessao.mapa"
    dados: DadosMapa


class DadosLiberarDados(Esquema):
    personagem_id: Id | None = None
    """Nulo: vale para todos (e apaga as exceções por jogador)."""
    liberado: bool | None
    """Nulo: tira a exceção do personagem."""


class LiberarDados(_Acao):
    tipo: Literal["sessao.dados-virtuais"] = "sessao.dados-virtuais"
    dados: DadosLiberarDados


class DadosDesfazer(Esquema):
    acao_id: Id
    """O primeiro item de `desfazer`: se entrou outra ação depois, o pedido é recusado."""


class Desfazer(_Acao):
    tipo: Literal["sessao.desfazer"] = "sessao.desfazer"
    dados: DadosDesfazer


# Revelar (mestre)
class DadosRevelarPista(Esquema):
    pista_id: IdPista
    revelada: bool = True


class RevelarPista(_Acao):
    tipo: Literal["revelar.pista"] = "revelar.pista"
    dados: DadosRevelarPista


class DadosRevelarNpc(Esquema):
    npc_id: IdNpc
    revelado: bool = True


class RevelarNpc(_Acao):
    tipo: Literal["revelar.npc"] = "revelar.npc"
    dados: DadosRevelarNpc


class DadosRevelarImagem(Esquema):
    imagem_id: IdImagem
    revelada: bool = True


class RevelarImagem(_Acao):
    tipo: Literal["revelar.imagem"] = "revelar.imagem"
    dados: DadosRevelarImagem


# Personagem (o jogador, só o próprio)
class AlvoPersonagem(Esquema):
    personagem_id: Id


class DadosDanoPersonagem(AlvoPersonagem):
    valor: Valor
    """Já com resistências aplicadas."""
    critico: bool = False
    reduz_maximo: bool = False
    """Só o mestre: o máximo de PV diminui no mesmo valor (Dreno de Vida)."""


class DanoPersonagem(_Acao):
    tipo: Literal["personagem.dano"] = "personagem.dano"
    dados: DadosDanoPersonagem


class DadosValorPersonagem(AlvoPersonagem):
    valor: Valor


class CuraPersonagem(_Acao):
    tipo: Literal["personagem.cura"] = "personagem.cura"
    dados: DadosValorPersonagem


class PvTemporarioPersonagem(_Acao):
    """Troca o valor (PV temporários não se somam). 0 tira."""

    tipo: Literal["personagem.pv-temporario"] = "personagem.pv-temporario"
    dados: DadosValorPersonagem


class DefinirPv(_Acao):
    """Correção do mestre."""

    tipo: Literal["personagem.pv"] = "personagem.pv"
    dados: DadosValorPersonagem


class DefinirReducaoMaximo(_Acao):
    """Correção do mestre: quanto o máximo de PV está reduzido. 0 restaura."""

    tipo: Literal["personagem.reducao-maximo"] = "personagem.reducao-maximo"
    dados: DadosValorPersonagem


class DadosAjusteCA(AlvoPersonagem):
    efeito: EfeitoCA
    ativo: bool
    conjurador_id: Id | None = None
    """Quem conjurou a magia. Nulo: o próprio personagem."""
    nome: Nome | None = None
    """Obrigatório no ajuste livre; é por ele que se desliga."""
    valor: Annotated[int, Field(ge=-10, le=10)] | None = None
    """Obrigatório para ligar o ajuste livre."""
    origem: Nome | None = None
    """Ajuste livre: de onde vem. O padrão é "Mestre"."""

    @model_validator(mode="after")
    def _livre(self) -> DadosAjusteCA:
        if self.efeito == EfeitoCA.LIVRE:
            if self.nome is None or (self.ativo and self.valor is None):
                raise ValueError("o ajuste livre precisa de nome e, para ligar, de valor")
        return self


class AjusteCAPersonagem(_Acao):
    tipo: Literal["personagem.ajuste-ca"] = "personagem.ajuste-ca"
    dados: DadosAjusteCA


class DadosEspacoMagia(AlvoPersonagem):
    circulo: Annotated[int, Field(ge=1, le=9)]
    quantidade: Delta
    """Positivo gasta, negativo devolve."""


class EspacoMagiaPersonagem(_Acao):
    tipo: Literal["personagem.espaco-magia"] = "personagem.espaco-magia"
    dados: DadosEspacoMagia


class DadosUso(AlvoPersonagem):
    uso_id: Id
    quantidade: Delta
    """Positivo gasta, negativo devolve."""


class UsoPersonagem(_Acao):
    tipo: Literal["personagem.uso"] = "personagem.uso"
    dados: DadosUso


class DadosItem(AlvoPersonagem):
    nome: NomeDeItem
    item_id: IdEquipamento | None = None
    quantidade: Delta = 0
    """Quanto somar (ou tirar, se negativo). O item some ao chegar a 0."""
    equipado: bool | None = None


class ItemPersonagem(_Acao):
    tipo: Literal["personagem.item"] = "personagem.item"
    dados: DadosItem


class DadosOuro(AlvoPersonagem):
    quantidade: Delta


class OuroPersonagem(_Acao):
    tipo: Literal["personagem.ouro"] = "personagem.ouro"
    dados: DadosOuro


class DadosCondicao(AlvoPersonagem):
    condicao_id: IdCondicao
    ativa: bool


class CondicaoPersonagem(_Acao):
    tipo: Literal["personagem.condicao"] = "personagem.condicao"
    dados: DadosCondicao


class DadosInspiracao(AlvoPersonagem):
    inspiracao: bool


class InspiracaoPersonagem(_Acao):
    tipo: Literal["personagem.inspiracao"] = "personagem.inspiracao"
    dados: DadosInspiracao


class DadosConcentracao(AlvoPersonagem):
    magia_id: IdMagia | None


class ConcentracaoPersonagem(_Acao):
    tipo: Literal["personagem.concentracao"] = "personagem.concentracao"
    dados: DadosConcentracao


class DadosTesteMorte(AlvoPersonagem):
    resultado: Annotated[int, Field(ge=1, le=20)] | None = None
    """O d20 físico. Nulo: o servidor rola (se os dados virtuais estiverem liberados)."""


class TesteMorte(_Acao):
    tipo: Literal["personagem.teste-morte"] = "personagem.teste-morte"
    dados: DadosTesteMorte


class Estabilizar(_Acao):
    tipo: Literal["personagem.estabilizar"] = "personagem.estabilizar"
    dados: AlvoPersonagem


class TipoDescanso(StrEnum):
    CURTO = "curto"
    LONGO = "longo"


class DadosDescanso(AlvoPersonagem):
    tipo: TipoDescanso
    resultados: list[int] = Field(default=[], max_length=20)
    """Descanso curto: os Dados de Vida físicos, um por dado gasto."""
    virtuais: Annotated[int, Field(ge=0, le=20)] = 0
    """Descanso curto: quantos Dados de Vida o servidor deve rolar."""


class Descanso(_Acao):
    tipo: Literal["personagem.descanso"] = "personagem.descanso"
    dados: DadosDescanso


# Combate (mestre, menos a iniciativa do próprio personagem)
class MonstrosDoCombate(Esquema):
    monstro_id: IdMonstro
    quantidade: Copias = 1
    oculto: bool = False


class DadosIniciarCombate(Esquema):
    encontro_id: Id | None = None
    """Encontro da aventura: entram os monstros dele (os NPCs, só se adicionados)."""
    monstros: list[MonstrosDoCombate] = Field(default=[], max_length=20)
    personagem_ids: Annotated[list[Id], Field(max_length=100)] | None = None
    """Nulo: todos os personagens finalizados."""


class IniciarCombate(_Acao):
    tipo: Literal["combate.iniciar"] = "combate.iniciar"
    dados: DadosIniciarCombate


class DadosAdicionarCombatente(Esquema):
    """Um entre `monstroId`, `npcId` (com estatísticas) e `personagemId`."""

    monstro_id: IdMonstro | None = None
    npc_id: IdNpc | None = None
    personagem_id: Id | None = None
    quantidade: Copias = 1
    nome: Nome | None = None
    """Nome que todos veem. O padrão é o nome público da criatura."""
    iniciativa: Iniciativa | None = None
    """Nulo: o servidor rola por monstro e NPC; o jogador informa a do personagem."""
    oculto: bool = False
    pv_temporario: Valor = 0

    @model_validator(mode="after")
    def _um_alvo(self) -> DadosAdicionarCombatente:
        if sum(x is not None for x in (self.monstro_id, self.npc_id, self.personagem_id)) != 1:
            raise ValueError("informe monstroId, npcId ou personagemId (só um)")
        return self


class AdicionarCombatente(_Acao):
    tipo: Literal["combate.adicionar"] = "combate.adicionar"
    dados: DadosAdicionarCombatente


class AlvoCombatente(Esquema):
    combatente_id: Id


class DadosIniciativa(AlvoCombatente):
    valor: Iniciativa | None = None
    """O total do dado físico. Nulo: o servidor rola."""
    modo: ModoRolagem = ModoRolagem.NORMAL
    """Só no dado virtual: no físico, o jogador já manda o total."""


class DefinirIniciativa(_Acao):
    tipo: Literal["combate.iniciativa"] = "combate.iniciativa"
    dados: DadosIniciativa


class DadosDesempate(Esquema):
    ids: list[Id] = Field(max_length=100)
    """Todos os combatentes, na ordem desejada. Só empates podem mudar de lugar."""


class Desempatar(_Acao):
    tipo: Literal["combate.desempate"] = "combate.desempate"
    dados: DadosDesempate


class ProximoTurno(_Acao):
    tipo: Literal["combate.proximo-turno"] = "combate.proximo-turno"
    dados: Vazio = Vazio()


class ItemDeDano(Esquema):
    valor: Valor
    tipo_dano: TipoDano | None = None


class AcaoEmVarios(AlvoCombatente):
    lote: str | None = Field(default=None, pattern=r"^[a-z0-9]{1,32}$")
    """Igual nos envios de uma mesma ação em vários alvos: o desfazer volta todos juntos."""


class DadosDanoCombatente(AcaoEmVarios):
    danos: list[ItemDeDano] = Field(min_length=1, max_length=10)
    """Um item por tipo do mesmo acerto."""
    critico: bool = False
    reduz_maximo: bool = False
    """Só em personagem: o máximo de PV diminui no mesmo valor (Dreno de Vida)."""


class DanoCombatente(_Acao):
    tipo: Literal["combate.dano"] = "combate.dano"
    dados: DadosDanoCombatente


class DadosValorCombatente(AcaoEmVarios):
    valor: Valor


class CuraCombatente(_Acao):
    tipo: Literal["combate.cura"] = "combate.cura"
    dados: DadosValorCombatente


class PvTemporarioCombatente(_Acao):
    tipo: Literal["combate.pv-temporario"] = "combate.pv-temporario"
    dados: DadosValorCombatente


class DadosCondicaoCombatente(AcaoEmVarios):
    condicao_id: IdCondicao
    ativa: bool


class CondicaoCombatente(_Acao):
    tipo: Literal["combate.condicao"] = "combate.condicao"
    dados: DadosCondicaoCombatente


class DadosEditarCombatente(AlvoCombatente):
    nome: Nome | None = None
    oculto: bool | None = None


class EditarCombatente(_Acao):
    tipo: Literal["combate.editar"] = "combate.editar"
    dados: DadosEditarCombatente


class DadosTrocarBloco(AlvoCombatente):
    monstro_id: IdMonstro
    """O bloco que passa a valer."""
    mudar_nome: bool = False
    """Jogadores e telão passam a ver o nome público do novo bloco."""
    mudar_imagem: bool = False
    """O combatente passa a usar a imagem do novo bloco."""


class TrocarBloco(_Acao):
    tipo: Literal["combate.trocar-bloco"] = "combate.trocar-bloco"
    dados: DadosTrocarBloco


class RemoverCombatente(_Acao):
    tipo: Literal["combate.remover"] = "combate.remover"
    dados: AlvoCombatente


class EncerrarCombate(_Acao):
    tipo: Literal["combate.encerrar"] = "combate.encerrar"
    dados: Vazio = Vazio()


# Dados
class Rolar(_Acao):
    tipo: Literal["dados.rolar"] = "dados.rolar"
    dados: NovaRolagem


type EventoCliente = Annotated[
    Ping
    | Autenticar
    | Conferir
    | SessaoIniciar
    | SessaoPausar
    | SessaoEncerrar
    | MudarSala
    | MudarTelao
    | MostrarCelulares
    | MudarMapa
    | LiberarDados
    | Desfazer
    | RevelarPista
    | RevelarNpc
    | RevelarImagem
    | DanoPersonagem
    | CuraPersonagem
    | PvTemporarioPersonagem
    | DefinirPv
    | DefinirReducaoMaximo
    | AjusteCAPersonagem
    | EspacoMagiaPersonagem
    | UsoPersonagem
    | ItemPersonagem
    | OuroPersonagem
    | CondicaoPersonagem
    | InspiracaoPersonagem
    | ConcentracaoPersonagem
    | TesteMorte
    | Estabilizar
    | Descanso
    | IniciarCombate
    | AdicionarCombatente
    | DefinirIniciativa
    | Desempatar
    | ProximoTurno
    | DanoCombatente
    | CuraCombatente
    | PvTemporarioCombatente
    | CondicaoCombatente
    | EditarCombatente
    | TrocarBloco
    | RemoverCombatente
    | EncerrarCombate
    | Rolar,
    Field(discriminator="tipo"),
]
