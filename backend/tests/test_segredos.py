"""Os contratos de jogador e telão não podem carregar nada que seja só do mestre."""

import pytest
from pydantic import TypeAdapter, ValidationError

from app.schemas.aventura import Pista
from app.schemas.eventos import EventoJogador, EventoTelao
from app.schemas.sessao import (
    CombatenteMestre,
    CombatePublico,
    DadosVirtuais,
    NpcRevelado,
    PistaRevelada,
    SessaoJogador,
    SessaoTelao,
)

SO_DO_MESTRE = {
    "SalaMestre",
    "Sala",
    "Aventura",
    "Pista",
    "PistaRevelada",
    "Monstro",
    "MonstroMestre",
    "Npc",
    "NpcMestre",
    "NpcRevelado",
    "BlocoEstatisticas",
    "CombatenteMestre",
    "DadosVirtuais",
    "Rolagem",
    "RegistroEvento",
    "SessaoMestre",
    "Cronometro",
    "TempoSala",
    "AcaoDesfazivel",
}
# Nomes de campo que entregariam um segredo, em qualquer tipo que chegue ao público.
CAMPOS_DO_MESTRE = {
    "comoObter",
    "essencial",
    "segredo",
    "notas",
    "tatica",
    "estatisticas",
    "salaId",
    "salaAtualId",
    "monstroId",
    "npcId",
    "pistaId",
    "referenciaId",
    "oculto",
    "secreta",
    "porJogador",
    "pistasReveladas",
    "npcsRevelados",
    "cronometro",
    "previstoMinutos",
    "desfazer",
}
NOVOS_PUBLICOS = {"EstadoCriatura", "SituacaoSessao", "PistaPublica", "NpcPublico", "ImagemPublica"}


def definicoes(evento) -> dict:
    return TypeAdapter(evento).json_schema(mode="serialization")["$defs"]


@pytest.mark.parametrize("evento", [EventoJogador, EventoTelao], ids=["jogador", "telao"])
def test_evento_publico_nao_alcanca_tipos_do_mestre(evento):
    alcancados = definicoes(evento)
    assert not SO_DO_MESTRE & alcancados.keys()
    assert NOVOS_PUBLICOS <= alcancados.keys()
    for nome, definicao in alcancados.items():
        assert not CAMPOS_DO_MESTRE & definicao.get("properties", {}).keys(), nome


@pytest.mark.parametrize(
    ("visao", "campo", "objeto"),
    [
        (SessaoJogador, "pistas", Pista(id="x", texto="X.", como_obter=["Olhar"])),
        (SessaoJogador, "pistas", PistaRevelada(id="p-1", pista_id="x")),
        (SessaoJogador, "npcs", NpcRevelado(id="n-1", npc_id="coveiro")),
        (SessaoJogador, "dados_virtuais", DadosVirtuais()),
        (SessaoTelao, "pistas", Pista(id="x", texto="X.", como_obter=["Olhar"])),
        (SessaoTelao, "npcs", NpcRevelado(id="n-1", npc_id="coveiro")),
    ],
)
def test_objeto_do_mestre_nao_entra_nos_revelados(visao, campo, objeto):
    valor = objeto if campo == "dados_virtuais" else [objeto]
    with pytest.raises(ValidationError):
        visao.model_validate({"id": "s", campo: valor})


def test_combatente_do_mestre_nao_entra_na_visao_publica():
    goblin = CombatenteMestre(
        id="goblin-1",
        tipo="monstro",
        nome="Goblin",
        iniciativa=12,
        referencia_id="goblin",
        pv_atual=7,
        pv_maximo=7,
        ca=12,
    )
    with pytest.raises(ValidationError):
        CombatePublico(iniciativa=[goblin])
