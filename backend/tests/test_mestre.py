"""Monstros e NPCs do mestre e o backup."""

import io
import json
import zipfile

from fichas import FICHAS
from mesa import MONSTRO, NPC, imagem


def test_mestre_edita_sem_alterar_o_arquivo(mesa):
    mestre = mesa.mestre()
    arquivo = mesa.config.content_dir / "monsters" / "vulto-teste.json"
    antes = arquivo.read_bytes()
    mudado = json.loads(antes)
    mudado["publico"]["nome"] = "Vulto maior"
    mesa.ok("PUT", "/api/monstros/vulto-teste", mestre, json=mudado)
    assert mesa.ok("GET", "/api/monstros/vulto-teste", mestre)["publico"]["nome"] == "Vulto maior"
    assert arquivo.read_bytes() == antes
    # Apagar a versão do mestre volta ao original; o do arquivo não se apaga.
    mesa.ok("DELETE", "/api/monstros/vulto-teste", mestre)
    assert mesa.ok("GET", "/api/monstros/vulto-teste", mestre)["publico"]["nome"] == "Vulto"
    assert mesa.pedir("DELETE", "/api/monstros/vulto-teste", mestre).status_code == 409


def test_mestre_cria_npc_e_monstro(mesa):
    mestre = mesa.mestre()
    for colecao, base in [("monstros", MONSTRO), ("npcs", NPC)]:
        novo = base | {"id": "criado-agora"}
        assert mesa.pedir("POST", f"/api/{colecao}", mestre, json=base).status_code == 409
        mesa.ok("POST", f"/api/{colecao}", mestre, json=novo)
        assert {c["id"] for c in mesa.ok("GET", f"/api/{colecao}", mestre)} == {
            base["id"],
            "criado-agora",
        }
        trocado = mesa.pedir("PUT", f"/api/{colecao}/{base['id']}", mestre, json=novo)
        assert trocado.status_code == 422
        falta = mesa.pedir("PUT", f"/api/{colecao}/nao-existe", mestre, json=novo)
        assert falta.status_code == 404
        mesa.ok("DELETE", f"/api/{colecao}/criado-agora", mestre)
        assert mesa.pedir("GET", f"/api/{colecao}/criado-agora", mestre).status_code == 404
    errado = json.loads(json.dumps(MONSTRO)) | {"id": "torto"}
    errado["mestre"]["estatisticas"]["imunidadesCondicao"] = ["nao-existe"]
    resposta = mesa.pedir("POST", "/api/monstros", mestre, json=errado)
    assert resposta.status_code == 422 and "nao-existe" in resposta.json()["detail"]


def montar(mesa):
    mestre, ana = mesa.mestre(), mesa.jogador("Ana", "4321")
    corpo = {"escolhas": FICHAS["barbaro"]}
    ficha = mesa.ok("POST", "/api/personagens", ana, json=corpo)["personagem"]
    enviada = mesa.enviar_imagem(mestre, titulo="Guardada")
    mesa.ok("POST", "/api/monstros", mestre, json=MONSTRO | {"id": "do-mestre"})
    return mestre, ana, ficha, enviada


def restaurar(mesa, mestre, dados: bytes):
    return mesa.pedir(
        "POST",
        "/api/mestre/backup",
        mestre,
        content=dados,
        headers={"content-type": "application/zip"},
    )


def test_backup_exporta_e_restaura_banco_e_imagens(mesa):
    mestre, ana, ficha, enviada = montar(mesa)
    resposta = mesa.pedir("GET", "/api/mestre/backup", mestre)
    assert resposta.headers["content-type"] == "application/zip"
    copia = resposta.content
    with zipfile.ZipFile(io.BytesIO(copia)) as zip_:
        nomes = zip_.namelist()
        assert sum(n.startswith("uploads/") for n in nomes) == 3
        assert ana not in zip_.read("dados.json").decode()

    # Muda tudo e restaura.
    mesa.ok("DELETE", f"/api/imagens/{enviada['id']}", mestre)
    mesa.ok("DELETE", f"/api/personagens/{ficha['id']}", mestre)
    mesa.ok("DELETE", "/api/monstros/do-mestre", mestre)
    outra = mesa.enviar_imagem(mestre, imagem(cor="blue"))
    resumo = restaurar(mesa, mestre, copia)
    assert resumo.status_code == 200, resumo.text
    assert resumo.json()["arquivos"] == 3

    # O mestre segue conectado; o jogador entra de novo com o mesmo PIN.
    assert mesa.pedir("GET", "/api/personagens", ana).status_code == 401
    ana = mesa.jogador("Ana", "4321")
    assert mesa.ok("GET", "/api/personagens", ana) == [ficha]
    assert mesa.pedir("GET", enviada["url"], mestre).status_code == 200
    assert mesa.pedir("GET", outra["url"], mestre).status_code == 404
    assert mesa.ok("GET", "/api/monstros/do-mestre", mestre)
    assert len(list((mesa.config.data_dir / "uploads").glob("*"))) == 3


def test_backup_invalido_nao_muda_nada(mesa):
    mestre, _, ficha, enviada = montar(mesa)
    copia = mesa.pedir("GET", "/api/mestre/backup", mestre).content

    def refazer(mudar) -> bytes:
        with zipfile.ZipFile(io.BytesIO(copia)) as antigo:
            itens = {n: antigo.read(n) for n in antigo.namelist()}
        mudar(itens)
        saida = io.BytesIO()
        with zipfile.ZipFile(saida, "w") as novo:
            for nome, dados in itens.items():
                novo.writestr(nome, dados)
        return saida.getvalue()

    def outra_versao(itens):
        itens["manifest.json"] = json.dumps({"formato": 1, "revisao": "0001"}).encode()

    def fora_da_pasta(itens):
        itens["uploads/../../fora.png"] = b"x"

    def linha_quebrada(itens):
        dados = json.loads(itens["dados.json"])
        dados["personagens"].append(dados["personagens"][0])
        itens["dados.json"] = json.dumps(dados).encode()

    ruins = [b"nada", refazer(outra_versao), refazer(fora_da_pasta), refazer(linha_quebrada)]
    for ruim in ruins:
        resposta = restaurar(mesa, mestre, ruim)
        assert resposta.status_code == 422, resposta.text
        assert mesa.ok("GET", f"/api/personagens/{ficha['id']}", mestre) == ficha
        assert mesa.pedir("GET", enviada["url"], mestre).status_code == 200
    assert not (mesa.config.data_dir.parent / "fora.png").exists()
