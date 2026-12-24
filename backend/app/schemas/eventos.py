"""Mensagens do servidor no WebSocket. Formato: `{"tipo", "seq", "dados"}`.

`seq` cresce a cada mensagem enviada. As do cliente estão em `app.schemas.acoes`.
"""

from typing import Annotated, Literal

from pydantic import AwareDatetime, Field

from app.schemas.acoes import EventoCliente, Ping, Vazio
from app.schemas.aventura import Sala, SalaPublico
from app.schemas.base import Esquema, Texto
from app.schemas.imagem import ImagemPublica
from app.schemas.personagem import Personagem, PersonagemResumo
from app.schemas.sessao import (
    AcaoDesfazivel,
    CombateMestre,
    CombatePublico,
    RegistroEvento,
    RegistroPublico,
    Rolagem,
    RolagemPublica,
    SessaoJogador,
    SessaoMestre,
    SessaoTelao,
)

__all__ = ["EventoCliente", "EventoJogador", "EventoMestre", "EventoTelao", "Ping"]


class DadosConectado(Esquema):
    mensagem: Texto
    servidor_em: AwareDatetime
    instancia: str
    """Muda a cada vez que o servidor sobe."""


class DadosConferida(Esquema):
    ref: str
    aplicada: bool | None
    """Nulo: o servidor reiniciou e não dá para saber."""
    mensagem: str | None = None
    """O motivo, se não entrou."""


class DadosErro(Esquema):
    mensagem: Texto
    ref: str | None = None


class DadosConfirmada(Esquema):
    ref: str | None = None


class DadosImagemTelao(Esquema):
    imagem: ImagemPublica | None


class DadosSala(Esquema):
    sala: Sala | None


class DadosSalaPublica(Esquema):
    sala: SalaPublico | None


class _Evento(Esquema):
    seq: Annotated[int, Field(ge=0)] = 0


# Todos os papéis
class Conectado(_Evento):
    tipo: Literal["sistema.conectado"] = "sistema.conectado"
    dados: DadosConectado


class Pong(_Evento):
    tipo: Literal["sistema.pong"] = "sistema.pong"
    dados: Vazio = Vazio()


class Erro(_Evento):
    tipo: Literal["sistema.erro"] = "sistema.erro"
    dados: DadosErro


class AcaoConfirmada(_Evento):
    """A ação foi gravada; os eventos dela chegam antes."""

    tipo: Literal["acao.confirmada"] = "acao.confirmada"
    dados: DadosConfirmada


class AcaoConferida(_Evento):
    """Resposta a `sistema.conferir`."""

    tipo: Literal["acao.conferida"] = "acao.conferida"
    dados: DadosConferida


class ImagemTelao(_Evento):
    tipo: Literal["telao.imagem"] = "telao.imagem"
    dados: DadosImagemTelao


# Mestre
class EstadoMestre(_Evento):
    tipo: Literal["sessao.estado"] = "sessao.estado"
    dados: SessaoMestre


class SalaAtualizadaMestre(_Evento):
    tipo: Literal["sala.atualizada"] = "sala.atualizada"
    dados: DadosSala


class CombateAtualizadoMestre(_Evento):
    tipo: Literal["combate.atualizado"] = "combate.atualizado"
    dados: CombateMestre


class RolagemRegistradaMestre(_Evento):
    tipo: Literal["rolagem.registrada"] = "rolagem.registrada"
    dados: Rolagem


class RegistroAdicionadoMestre(_Evento):
    tipo: Literal["registro.adicionado"] = "registro.adicionado"
    dados: RegistroEvento


class DadosDesfazivel(Esquema):
    acoes: list[AcaoDesfazivel]


class DesfazerAtualizado(_Evento):
    tipo: Literal["desfazer.atualizado"] = "desfazer.atualizado"
    dados: DadosDesfazivel


# Mestre (qualquer ficha) e jogador (só a própria)
class PersonagemAtualizado(_Evento):
    tipo: Literal["personagem.atualizado"] = "personagem.atualizado"
    dados: Personagem


# Jogador e telão
class EstadoJogador(_Evento):
    tipo: Literal["sessao.estado"] = "sessao.estado"
    dados: SessaoJogador


class EstadoTelao(_Evento):
    tipo: Literal["sessao.estado"] = "sessao.estado"
    dados: SessaoTelao


class SalaAtualizadaPublica(_Evento):
    tipo: Literal["sala.atualizada"] = "sala.atualizada"
    dados: DadosSalaPublica


class CombateAtualizadoPublico(_Evento):
    tipo: Literal["combate.atualizado"] = "combate.atualizado"
    dados: CombatePublico


class RolagemRegistradaPublica(_Evento):
    tipo: Literal["rolagem.registrada"] = "rolagem.registrada"
    dados: RolagemPublica


class RegistroAdicionadoPublico(_Evento):
    tipo: Literal["registro.adicionado"] = "registro.adicionado"
    dados: RegistroPublico


class PersonagemResumoAtualizado(_Evento):
    tipo: Literal["personagem.resumo"] = "personagem.resumo"
    dados: PersonagemResumo


type EventoMestre = Annotated[
    Conectado
    | Pong
    | Erro
    | AcaoConfirmada
    | AcaoConferida
    | ImagemTelao
    | EstadoMestre
    | SalaAtualizadaMestre
    | CombateAtualizadoMestre
    | RolagemRegistradaMestre
    | RegistroAdicionadoMestre
    | PersonagemAtualizado
    | DesfazerAtualizado,
    Field(discriminator="tipo"),
]

type EventoJogador = Annotated[
    Conectado
    | Pong
    | Erro
    | AcaoConfirmada
    | AcaoConferida
    | ImagemTelao
    | EstadoJogador
    | SalaAtualizadaPublica
    | CombateAtualizadoPublico
    | RolagemRegistradaPublica
    | RegistroAdicionadoPublico
    | PersonagemAtualizado
    | PersonagemResumoAtualizado,
    Field(discriminator="tipo"),
]

type EventoTelao = Annotated[
    Conectado
    | Pong
    | Erro
    | AcaoConfirmada
    | AcaoConferida
    | ImagemTelao
    | EstadoTelao
    | SalaAtualizadaPublica
    | CombateAtualizadoPublico
    | RolagemRegistradaPublica
    | RegistroAdicionadoPublico
    | PersonagemResumoAtualizado,
    Field(discriminator="tipo"),
]
