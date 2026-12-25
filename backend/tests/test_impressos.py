"""Material impresso: os extras do mestre e o mapa que vem com o app."""

import io

from fastapi.testclient import TestClient
from PIL import Image

from app.config import RAIZ, Config
from app.main import criar_app
from app.servicos import impressos
from mesa import Mesa, migrar

SEGREDOS = [
    "Aldemar",
    "Tobias",
    "Rufo",
    "Triz",
    "goblin",
    "esqueleto",
    "lajes",
    "CD 1",
    "alagada",
    "parede falsa",
    "mochila",
    "medalhão",
    "submersa",
    "wight",
]


def test_mapa_dos_jogadores_nao_tem_segredo():
    pasta = RAIZ / "content" / "mapas"
    mestre = (pasta / "cripta-mestre.svg").read_text(encoding="utf-8")
    jogadores = (pasta / "cripta-jogadores.svg").read_text(encoding="utf-8")
    for segredo in SEGREDOS:
        assert segredo.lower() not in jogadores.lower(), segredo
    for segredo in ["Aldemar", "Tobias", "alagada", "parede falsa", "submersa"]:
        assert segredo in mestre, segredo


def test_cartas_vao_sem_a_ordem_certa():
    dados = impressos.material(RAIZ / "content", {})
    assert len(dados.cartas) == 4
    assert len(dados.sussurros) == 3
    assert dados.sussurros[0].startswith("“Você me achou.")
    # A ordem do roteiro já é embaralhada: não começa pela primeira frase do juramento.
    assert not dados.cartas[0].frase.startswith("“Juro")
    assert all("ª" not in c.cena + c.frase for c in dados.cartas)
    assert "Condições" in dados.regras_do_mestre
    assert "Triz" in dados.folha_de_controle and "Tobias" in dados.folha_de_controle


def test_so_o_mestre_le_o_material(tmp_path):
    url = f"sqlite+aiosqlite:///{tmp_path / 'b.db'}"
    migrar(url)
    config = Config(
        _env_file=None,
        database_url=url,
        data_dir=tmp_path / "data",
        senha_mestre="senha-de-teste",
    )
    with TestClient(criar_app(config)) as cliente:
        mesa = Mesa(cliente, config)
        jogador = mesa.jogador("Ana")
        mestre = mesa.mestre()

        for metodo, caminho in [
            ("GET", "/api/mestre/impressos"),
            ("POST", "/api/imagens/mapa-do-app"),
        ]:
            assert cliente.request(metodo, caminho).status_code == 401
            cabecalho = {"Authorization": f"Bearer {jogador}"}
            assert cliente.request(metodo, caminho, headers=cabecalho).status_code == 403

        dados = mesa.ok("GET", "/api/mestre/impressos", mestre)
        assert dados["mapaMestre"].startswith("<!--")
        # Os mesmos bônus do combate: os das notas, que no wight diferem da Destreza.
        assert dados["iniciativas"]["wight"] == 4
        assert dados["iniciativas"]["esqueleto"] == 3

        imagem = mesa.ok("POST", "/api/imagens/mapa-do-app", mestre)
        assert (imagem["id"], imagem["tipo"]) == ("mapa-da-cripta", "mapa")
        repetido = cliente.post(
            "/api/imagens/mapa-do-app", headers={"Authorization": f"Bearer {mestre}"}
        )
        assert repetido.status_code == 409
        # O que o mestre vê como jogador (`m`): coberto até ele revelar.
        visto = cliente.get(f"{imagem['url']}&m=1", headers={"Authorization": f"Bearer {mestre}"})
        assert visto.status_code == 200
        coberto = Image.open(io.BytesIO(visto.content)).convert("L")
        assert max(coberto.getextrema()) < 80
