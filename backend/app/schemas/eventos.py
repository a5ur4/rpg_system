"""Mensagens do WebSocket. Formato: `{"tipo": "...", "dados": {...}}`."""

from typing import Annotated, Literal

from pydantic import AwareDatetime, Field

from app.schemas.aventura import Sala, SalaPublico
from app.schemas.base import Esquema, Texto
from app.schemas.imagem import ImagemPublica
from app.schemas.personagem import Personagem, PersonagemResumo
from app.schemas.sessao import (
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


class Vazio(Esquema):
    pass


class DadosConectado(Esquema):
    mensagem: Texto
    servidor_em: AwareDatetime


class DadosErro(Esquema):
    mensagem: Texto


class DadosImagemTelao(Esquema):
    imagem: ImagemPublica | None


class DadosSala(Esquema):
    sala: Sala | None


class DadosSalaPublica(Esquema):
    sala: SalaPublico | None


# Todos os papéis
class Conectado(Esquema):
    tipo: Literal["sistema.conectado"] = "sistema.conectado"
    dados: DadosConectado


class Pong(Esquema):
    tipo: Literal["sistema.pong"] = "sistema.pong"
    dados: Vazio = Vazio()


class Erro(Esquema):
    tipo: Literal["sistema.erro"] = "sistema.erro"
    dados: DadosErro


class ImagemTelao(Esquema):
    tipo: Literal["telao.imagem"] = "telao.imagem"
    dados: DadosImagemTelao


# Mestre
class EstadoMestre(Esquema):
    tipo: Literal["sessao.estado"] = "sessao.estado"
    dados: SessaoMestre


class SalaAtualizadaMestre(Esquema):
    tipo: Literal["sala.atualizada"] = "sala.atualizada"
    dados: DadosSala


class CombateAtualizadoMestre(Esquema):
    tipo: Literal["combate.atualizado"] = "combate.atualizado"
    dados: CombateMestre


class RolagemRegistradaMestre(Esquema):
    tipo: Literal["rolagem.registrada"] = "rolagem.registrada"
    dados: Rolagem


class RegistroAdicionadoMestre(Esquema):
    tipo: Literal["registro.adicionado"] = "registro.adicionado"
    dados: RegistroEvento


# Mestre (qualquer ficha) e jogador (só a própria)
class PersonagemAtualizado(Esquema):
    tipo: Literal["personagem.atualizado"] = "personagem.atualizado"
    dados: Personagem


# Jogador e telão
class EstadoJogador(Esquema):
    tipo: Literal["sessao.estado"] = "sessao.estado"
    dados: SessaoJogador


class EstadoTelao(Esquema):
    tipo: Literal["sessao.estado"] = "sessao.estado"
    dados: SessaoTelao


class SalaAtualizadaPublica(Esquema):
    tipo: Literal["sala.atualizada"] = "sala.atualizada"
    dados: DadosSalaPublica


class CombateAtualizadoPublico(Esquema):
    tipo: Literal["combate.atualizado"] = "combate.atualizado"
    dados: CombatePublico


class RolagemRegistradaPublica(Esquema):
    tipo: Literal["rolagem.registrada"] = "rolagem.registrada"
    dados: RolagemPublica


class RegistroAdicionadoPublico(Esquema):
    tipo: Literal["registro.adicionado"] = "registro.adicionado"
    dados: RegistroPublico


class PersonagemResumoAtualizado(Esquema):
    tipo: Literal["personagem.resumo"] = "personagem.resumo"
    dados: PersonagemResumo


# Cliente -> servidor
class Ping(Esquema):
    tipo: Literal["sistema.ping"] = "sistema.ping"
    dados: Vazio = Vazio()


type EventoMestre = Annotated[
    Conectado
    | Pong
    | Erro
    | ImagemTelao
    | EstadoMestre
    | SalaAtualizadaMestre
    | CombateAtualizadoMestre
    | RolagemRegistradaMestre
    | RegistroAdicionadoMestre
    | PersonagemAtualizado,
    Field(discriminator="tipo"),
]

type EventoJogador = Annotated[
    Conectado
    | Pong
    | Erro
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
    | ImagemTelao
    | EstadoTelao
    | SalaAtualizadaPublica
    | CombateAtualizadoPublico
    | RolagemRegistradaPublica
    | RegistroAdicionadoPublico
    | PersonagemResumoAtualizado,
    Field(discriminator="tipo"),
]

type EventoCliente = Ping
