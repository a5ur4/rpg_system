"""Imprime o JSON Schema de todos os contratos (entrada do gerador de TypeScript).

uv run python -m app.schemas.exportar
"""

import json

from app.schemas.api import (
    Acesso,
    AcessoExterno,
    Associacao,
    EntradaConvite,
    EntradaJogador,
    EntradaMestre,
    EntradaTelao,
    FichaRecusada,
    FichaSalva,
    Identidade,
    ImagemEsperada,
    ImagemMestre,
    Jogador,
    LinkTelao,
    MaterialImpresso,
    MudancaImagem,
    NovoPersonagem,
    NovoPin,
    PedidoPrevia,
    Previa,
    Regras,
    ResumoBackup,
    Revelacao,
    SalaDeJogo,
)
from app.schemas.aventura import Aventura
from app.schemas.base import Esquema
from app.schemas.criaturas import Monstro, Npc
from app.schemas.eventos import EventoCliente, EventoJogador, EventoMestre, EventoTelao
from app.schemas.imagem import Imagem
from app.schemas.personagem import Personagem, PersonagemResumo
from app.schemas.regras import (
    Antecedente,
    Arma,
    Armadura,
    Classe,
    Condicao,
    Especie,
    Item,
    Maestria,
    Magia,
    MetodosAtributos,
    Pericia,
    Talento,
    TermoGlossario,
)
from app.schemas.sessao import NovaRolagem
from app.schemas.sistema import Saude


class Contratos(Esquema):
    """Raiz que referencia tudo o que o frontend precisa conhecer."""

    saude: Saude
    especie: Especie
    classe: Classe
    antecedente: Antecedente
    talento: Talento
    pericia: Pericia
    magia: Magia
    arma: Arma
    armadura: Armadura
    item: Item
    condicao: Condicao
    maestria: Maestria
    termo_glossario: TermoGlossario
    metodos_atributos: MetodosAtributos
    personagem: Personagem
    monstro: Monstro
    npc: Npc
    aventura: Aventura
    imagem: Imagem
    nova_rolagem: NovaRolagem
    evento_mestre: EventoMestre
    evento_jogador: EventoJogador
    evento_telao: EventoTelao
    evento_cliente: EventoCliente
    personagem_resumo: PersonagemResumo
    # API REST
    acesso: Acesso
    associacao: Associacao
    acesso_externo: AcessoExterno
    entrada_convite: EntradaConvite
    entrada_jogador: EntradaJogador
    entrada_mestre: EntradaMestre
    entrada_telao: EntradaTelao
    ficha_recusada: FichaRecusada
    ficha_salva: FichaSalva
    identidade: Identidade
    imagem_esperada: ImagemEsperada
    imagem_mestre: ImagemMestre
    jogador: Jogador
    link_telao: LinkTelao
    material_impresso: MaterialImpresso
    mudanca_imagem: MudancaImagem
    novo_personagem: NovoPersonagem
    novo_pin: NovoPin
    pedido_previa: PedidoPrevia
    previa: Previa
    regras: Regras
    resumo_backup: ResumoBackup
    revelacao: Revelacao
    sala_de_jogo: SalaDeJogo


def esquema_json() -> dict:
    return Contratos.model_json_schema(mode="serialization")


if __name__ == "__main__":
    print(json.dumps(esquema_json(), ensure_ascii=False, sort_keys=True))
