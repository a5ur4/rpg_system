"""Os contratos de jogador e telão não podem carregar nada que seja só do mestre."""

import pytest
from pydantic import TypeAdapter, ValidationError

from app.schemas.eventos import EventoJogador, EventoTelao
from app.schemas.sessao import CombatenteMestre, CombatePublico

SO_DO_MESTRE = {
    "SalaMestre",
    "Sala",
    "Aventura",
    "Monstro",
    "MonstroMestre",
    "Npc",
    "NpcMestre",
    "BlocoEstatisticas",
    "CombatenteMestre",
    "Rolagem",
    "RegistroEvento",
    "SessaoMestre",
}


@pytest.mark.parametrize("evento", [EventoJogador, EventoTelao], ids=["jogador", "telao"])
def test_evento_publico_nao_alcanca_tipos_do_mestre(evento):
    definicoes = TypeAdapter(evento).json_schema(mode="serialization")["$defs"]
    assert not SO_DO_MESTRE & definicoes.keys()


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
