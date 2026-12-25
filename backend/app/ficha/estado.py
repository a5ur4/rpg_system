"""O estado de jogo de uma ficha que acabou de ficar pronta."""

from app.schemas.api import Previa
from app.schemas.personagem import Derivados, EscolhasPersonagem, EstadoSessao


def estado_inicial(
    escolhas: EscolhasPersonagem, derivados: Derivados, previa: Previa
) -> EstadoSessao:
    return EstadoSessao(
        pv_atual=derivados.pv_maximo,
        inventario=previa.inventario,
        pecas_de_ouro=previa.pecas_de_ouro,
        # Engenhoso: o humano começa o dia com Inspiração Heroica.
        inspiracao=escolhas.especie_id == "humano",
    )
