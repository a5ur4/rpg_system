"""Backup com envios no meio do caminho e com arquivos que sumiram do disco."""

import io
import json
import zipfile
from pathlib import Path

import httpx2
import pytest

from app.api import imagens as rotas_de_imagens
from app.api import personagens as rotas_de_personagens
from app.servicos import backup
from fichas import FICHAS
from mesa import imagem

ZIP = {"content-type": "application/zip"}


def em_disco(mesa) -> list[str]:
    return sorted(p.name for p in (mesa.config.data_dir / "uploads").glob("*"))


def exportar(mesa, mestre):
    resposta = mesa.pedir("GET", "/api/mestre/backup", mestre)
    assert resposta.status_code == 200, resposta.text
    return resposta


def restaurar(mesa, mestre, dados: bytes):
    return mesa.pedir("POST", "/api/mestre/backup", mestre, content=dados, headers=dict(ZIP))


def refazer(copia: bytes, mudar) -> bytes:
    with zipfile.ZipFile(io.BytesIO(copia)) as antigo:
        itens = {n: antigo.read(n) for n in antigo.namelist()}
    mudar(itens)
    saida = io.BytesIO()
    with zipfile.ZipFile(saida, "w") as novo:
        for nome, dados in itens.items():
            novo.writestr(nome, dados)
    return saida.getvalue()


def foto():
    return {"arquivo": ("f.png", imagem(cor="blue"), "image/png")}


def restaurar_no_meio_do_envio(mesa, monkeypatch, mestre: str, copia: bytes) -> list[int]:
    """O próximo envio grava o arquivo e, antes do commit, o backup `copia` é restaurado."""
    original = rotas_de_imagens.receber_arquivo
    restauracoes = []

    async def receber_e_restaurar(request, envio):
        nome = await original(request, envio)
        transporte = httpx2.ASGITransport(app=mesa.app)
        async with httpx2.AsyncClient(transport=transporte, base_url="http://teste") as cliente:
            resposta = await cliente.post(
                "/api/mestre/backup",
                content=copia,
                headers=ZIP | {"authorization": f"Bearer {mestre}"},
            )
        restauracoes.append(resposta.status_code)
        return nome

    for modulo in (rotas_de_imagens, rotas_de_personagens):
        monkeypatch.setattr(modulo, "receber_arquivo", receber_e_restaurar)
    return restauracoes


def ficha_de(mesa, token: str) -> dict:
    corpo = {"escolhas": FICHAS["barbaro"]}
    return mesa.ok("POST", "/api/personagens", token, json=corpo)["personagem"]


def conferir_que_tudo_tem_arquivo_e_o_backup_volta(mesa, mestre, registros: int):
    lista = mesa.ok("GET", "/api/imagens", mestre)
    assert len(lista) == registros
    for enviada in lista:
        for versao in ("otimizada", "miniatura", "original"):
            url = f"/api/imagens/{enviada['id']}/arquivo?versao={versao}"
            assert mesa.pedir("GET", url, mestre).status_code == 200, url
    # Nem sobra arquivo sem dono.
    assert len(em_disco(mesa)) == 3 * registros
    copia = exportar(mesa, mestre)
    assert "x-imagens-sem-arquivo" not in copia.headers
    resposta = restaurar(mesa, mestre, copia.content)
    assert resposta.status_code == 200, resposta.text
    assert resposta.json()["imagensSemArquivo"] == []


@pytest.mark.parametrize("rota", ["envio", "troca", "retrato-do-mestre", "retrato-do-jogador"])
def test_envio_no_meio_de_uma_restauracao_fica_com_arquivo(mesa, monkeypatch, rota):
    mestre, ana = mesa.mestre(), mesa.jogador("Ana")
    ficha = ficha_de(mesa, ana)
    antiga = mesa.enviar_imagem(mestre)
    copia = exportar(mesa, mestre).content
    restauracoes = restaurar_no_meio_do_envio(mesa, monkeypatch, mestre, copia)

    retrato = f"/api/personagens/{ficha['id']}/retrato"
    if rota == "envio":
        mesa.enviar_imagem(mestre)
        registros = 2
    elif rota == "troca":
        mesa.ok("PUT", f"/api/imagens/{antiga['id']}/arquivo", mestre, files=foto())
        registros = 1
    else:
        token = mestre if rota == "retrato-do-mestre" else ana
        mesa.ok("POST", retrato, token, files=foto())
        registros = 2

    assert restauracoes == [200]
    monkeypatch.undo()
    conferir_que_tudo_tem_arquivo_e_o_backup_volta(mesa, mestre, registros)


@pytest.mark.parametrize(("rota", "status"), [("envio", 409), ("troca", 404), ("retrato", 404)])
def test_envio_que_a_restauracao_invalida_nao_deixa_nada(mesa, monkeypatch, rota, status):
    mestre, ana = mesa.mestre(), mesa.jogador("Ana")
    if rota == "envio":
        # O backup já tem a imagem esperada que o envio queria ocupar.
        mesa.enviar_imagem(mestre, id="cenario-teste")
        copia = exportar(mesa, mestre).content
        mesa.ok("DELETE", "/api/imagens/cenario-teste", mestre)
        pedido = ("POST", "/api/imagens")
        campos = {"data": {"tipo": "cenario", "titulo": "x", "id": "cenario-teste"}}
    else:
        # O que o envio ia mudar não existe no backup.
        copia = exportar(mesa, mestre).content
        campos = {}
        if rota == "troca":
            pedido = ("PUT", f"/api/imagens/{mesa.enviar_imagem(mestre)['id']}/arquivo")
        else:
            pedido = ("POST", f"/api/personagens/{ficha_de(mesa, ana)['id']}/retrato")
    restaurar_no_meio_do_envio(mesa, monkeypatch, mestre, copia)

    resposta = mesa.pedir(*pedido, mestre, files=foto(), **campos)
    assert resposta.status_code == status, resposta.text
    assert resposta.json()["detail"]
    monkeypatch.undo()
    conferir_que_tudo_tem_arquivo_e_o_backup_volta(mesa, mestre, 1 if rota == "envio" else 0)


def test_restaurar_apaga_so_as_imagens_que_deixaram_de_existir(mesa):
    mestre = mesa.mestre()
    mesa.enviar_imagem(mestre)
    antes = em_disco(mesa)
    copia = exportar(mesa, mestre).content
    mesa.enviar_imagem(mestre)
    assert restaurar(mesa, mestre, copia).status_code == 200
    assert em_disco(mesa) == antes


@pytest.mark.parametrize("sumiu", ["original", "miniatura"])
def test_arquivo_sumido_nao_impede_o_backup_e_e_informado(mesa, sumiu):
    mestre, ana = mesa.mestre(), mesa.jogador("Ana")
    ficha = ficha_de(mesa, ana)
    boa = mesa.enviar_imagem(mestre, titulo="Boa")
    ruim = mesa.enviar_imagem(mestre, titulo="Ponte caída")
    nome = ruim["arquivo"]
    if sumiu == "miniatura":
        nome = nome.split(".")[0] + "-miniatura.webp"
    (mesa.config.data_dir / "uploads" / nome).unlink()

    copia = exportar(mesa, mestre)
    assert copia.headers["x-imagens-sem-arquivo"] == ruim["id"]
    # Num servidor que perdeu tudo.
    mesa.ok("DELETE", f"/api/imagens/{boa['id']}", mestre)
    mesa.ok("DELETE", f"/api/imagens/{ruim['id']}", mestre)
    mesa.ok("DELETE", f"/api/personagens/{ficha['id']}", mestre)

    resposta = restaurar(mesa, mestre, copia.content)
    assert resposta.status_code == 200, resposta.text
    assert resposta.json()["imagensSemArquivo"] == [{"id": ruim["id"], "titulo": "Ponte caída"}]
    assert resposta.json()["arquivos"] == 5
    assert mesa.ok("GET", f"/api/personagens/{ficha['id']}", mestre) == ficha
    assert mesa.pedir("GET", boa["url"], mestre).status_code == 200
    versao = "miniatura" if sumiu == "miniatura" else "original"
    falta = f"/api/imagens/{ruim['id']}/arquivo?versao={versao}"
    assert mesa.pedir("GET", falta, mestre).status_code == 404

    # Enviar o arquivo de novo conserta, sem perder o registro.
    mesa.ok("PUT", f"/api/imagens/{ruim['id']}/arquivo", mestre, files=foto())
    conferir_que_tudo_tem_arquivo_e_o_backup_volta(mesa, mestre, 2)


def test_zip_sem_as_imagens_restaura_os_dados_e_poupa_o_que_esta_no_disco(mesa):
    """Como os ZIPs exportados antes, que pulavam o arquivo sumido sem avisar."""
    mestre = mesa.mestre()
    enviada = mesa.enviar_imagem(mestre)
    antes = em_disco(mesa)

    def tirar_imagens(itens):
        for nome in [n for n in itens if n.startswith("uploads/")]:
            del itens[nome]

    copia = refazer(exportar(mesa, mestre).content, tirar_imagens)
    resposta = restaurar(mesa, mestre, copia)
    assert resposta.status_code == 200, resposta.text
    # Os arquivos continuavam no servidor: nada se perde e nada falta.
    assert resposta.json()["imagensSemArquivo"] == []
    assert em_disco(mesa) == antes

    mesa.ok("DELETE", f"/api/imagens/{enviada['id']}", mestre)
    resposta = restaurar(mesa, mestre, copia)
    assert [i["id"] for i in resposta.json()["imagensSemArquivo"]] == [enviada["id"]]


@pytest.mark.parametrize("arquivo", ["../fora.png", "a.png", "0" * 32 + "-miniatura.webp"])
def test_backup_com_nome_de_arquivo_que_o_app_nao_gera_e_recusado(mesa, arquivo):
    mestre = mesa.mestre()
    mesa.enviar_imagem(mestre)
    antes = em_disco(mesa)

    def trocar_nome(itens):
        dados = json.loads(itens["dados.json"])
        dados["imagens"][0]["arquivo"] = arquivo
        itens["dados.json"] = json.dumps(dados).encode()

    resposta = restaurar(mesa, mestre, refazer(exportar(mesa, mestre).content, trocar_nome))
    assert resposta.status_code == 422, resposta.text
    assert "nome de arquivo" in resposta.json()["detail"]
    assert em_disco(mesa) == antes


@pytest.mark.parametrize(
    "tabela,coluna,valor",
    [
        ("imagens", "tipo", "foto"),
        ("imagens", "titulo", ""),
        ("associacoes_imagem", "alvo_tipo", "armadilha"),
        ("associacoes_imagem", "alvo_id", "Com Espaço"),
    ],
)
def test_backup_que_quebraria_a_lista_de_imagens_e_recusado(mesa, tabela, coluna, valor):
    mestre = mesa.mestre()
    enviada = mesa.enviar_imagem(mestre, tipo="monstro")
    alvo = {"alvoTipo": "sala", "alvoId": "sala-teste"}
    mesa.ok("PUT", f"/api/imagens/{enviada['id']}/associacao", mestre, json=alvo)
    antes = mesa.ok("GET", "/api/imagens", mestre)

    def estragar(itens):
        dados = json.loads(itens["dados.json"])
        dados[tabela][0][coluna] = valor
        itens["dados.json"] = json.dumps(dados).encode()

    resposta = restaurar(mesa, mestre, refazer(exportar(mesa, mestre).content, estragar))
    assert resposta.status_code == 422, resposta.text
    assert mesa.ok("GET", "/api/imagens", mestre) == antes


@pytest.mark.parametrize("valor", ["Com Espaço", ""])
def test_backup_com_id_publico_invalido_e_recusado_sem_mudar_nada(mesa, valor):
    """É o id que jogador e telão recebem: inválido, a imagem some das telas deles (e o vazio
    cai no id interno, que numa imagem esperada conta o que ela é)."""
    mestre = mesa.mestre()
    mesa.enviar_imagem(mestre, id="cenario-teste")

    def estragar(itens):
        dados = json.loads(itens["dados.json"])
        dados["imagens"][0]["id_publico"] = valor
        itens["dados.json"] = json.dumps(dados).encode()

    copia = refazer(exportar(mesa, mestre).content, estragar)
    mesa.ok("DELETE", "/api/imagens/cenario-teste", mestre)
    mesa.enviar_imagem(mestre, titulo="Depois da cópia")
    antes = mesa.ok("GET", "/api/imagens", mestre), em_disco(mesa)

    resposta = restaurar(mesa, mestre, copia)

    assert resposta.status_code == 422, resposta.text
    assert (mesa.ok("GET", "/api/imagens", mestre), em_disco(mesa)) == antes


@pytest.mark.parametrize("sem_id_publico", [False, True])
def test_backup_com_imagem_esperada_entra_com_e_sem_id_publico(mesa, sem_id_publico):
    mestre = mesa.mestre()
    mesa.enviar_imagem(mestre, id="cenario-teste")

    def imagens_de(copia: bytes) -> list[dict]:
        with zipfile.ZipFile(io.BytesIO(copia)) as zip_:
            return json.loads(zip_.read("dados.json"))["imagens"]

    def tirar(itens):
        dados = json.loads(itens["dados.json"])
        if sem_id_publico:
            dados["imagens"][0]["id_publico"] = None
        itens["dados.json"] = json.dumps(dados).encode()

    copia = refazer(exportar(mesa, mestre).content, tirar)
    assert (imagens_de(copia)[0]["id_publico"] is None) == sem_id_publico
    mesa.ok("DELETE", "/api/imagens/cenario-teste", mestre)

    resposta = restaurar(mesa, mestre, copia)

    assert resposta.status_code == 200, resposta.text
    assert imagens_de(exportar(mesa, mestre).content) == imagens_de(copia)


def test_restauracao_recusada_ao_gravar_nao_deixa_arquivos(mesa):
    mestre = mesa.mestre()
    mesa.telao(mestre)
    enviada = mesa.enviar_imagem(mestre)

    def estragar_o_combate(itens):
        dados = json.loads(itens["dados.json"])
        dados["sessoes"][0]["iniciativa"] = [{"id": "c-1", "nome": "   "}]
        itens["dados.json"] = json.dumps(dados).encode()

    copia = refazer(exportar(mesa, mestre).content, estragar_o_combate)
    mesa.ok("DELETE", f"/api/imagens/{enviada['id']}", mestre)
    assert restaurar(mesa, mestre, copia).status_code == 422
    assert em_disco(mesa) == []


@pytest.mark.parametrize("limite", ["MAXIMO_DADOS", "MAXIMO_TOTAL"])
def test_nao_exporta_o_que_nao_poderia_ser_restaurado(mesa, monkeypatch, limite):
    mestre = mesa.mestre()
    mesa.enviar_imagem(mestre)
    monkeypatch.setattr(backup, limite, 100)
    resposta = mesa.pedir("GET", "/api/mestre/backup", mestre)
    assert resposta.status_code == 413, resposta.text
    assert "restaurado" in resposta.json()["detail"]


def como_na_0004(itens):
    """O backup como o app anterior o gravava, sem as colunas da 0005."""
    itens["manifest.json"] = json.dumps(json.loads(itens["manifest.json"]) | {"revisao": "0004"})
    dados = json.loads(itens["dados.json"])
    for sessao in dados["sessoes"]:
        for coluna in ("destaque_telao", "destaque_celulares", "areas_mapa"):
            del sessao[coluna]
    itens["dados.json"] = json.dumps(dados)


def test_backup_do_app_anterior_volta_no_novo(mesa):
    mestre, ana = mesa.mestre(), mesa.jogador("Ana")
    ficha = ficha_de(mesa, ana)
    mesa.ok("POST", "/api/mestre/telao-link", mestre)
    copia = refazer(exportar(mesa, mestre).content, como_na_0004)

    assert restaurar(mesa, mestre, copia).status_code == 200
    assert mesa.ok("GET", f"/api/personagens/{ficha['id']}", mestre)["id"] == ficha["id"]
    estado = mesa.ok("GET", "/api/sessao", mestre)
    assert (estado["destaqueTelao"], estado["areasMapa"]) == (None, {})


def test_backup_feito_na_versao_0_1_0_ainda_entra(mesa):
    """`dados/backup-0.1.0.zip` foi exportado pelo app 0.1.0, com o conteúdo dos testes: o que
    decide se um backup entra é a versão do banco, não a do app."""
    mestre = mesa.mestre()
    copia = (Path(__file__).parent / "dados" / "backup-0.1.0.zip").read_bytes()

    resposta = restaurar(mesa, mestre, copia)

    assert resposta.status_code == 200, resposta.text
    assert (resposta.json()["arquivos"], resposta.json()["imagensSemArquivo"]) == (3, [])
    assert {j["nome"] for j in mesa.ok("GET", "/api/mestre/jogadores", mestre)} == {"Ana", "Bia"}
    estado = mesa.ok("GET", "/api/sessao", mestre)
    assert (estado["salaAtualId"], estado["avisos"]) == ("sala-teste", [])
    assert estado["iniciativa"] and estado["pistasReveladas"] and estado["npcsRevelados"]
    # O jogador volta com o mesmo nome e PIN, e acha a ficha.
    (ficha,) = mesa.ok("GET", "/api/personagens", mesa.jogador("Ana"))
    assert ficha["finalizado"]


def test_backup_de_versao_mais_antiga_ou_mais_nova_diz_o_que_houve(mesa):
    mestre = mesa.mestre()
    copia = exportar(mesa, mestre).content
    for revisao in ("0003", "0099"):

        def mudar(itens, revisao=revisao):
            manifesto = json.loads(itens["manifest.json"]) | {"revisao": revisao}
            itens["manifest.json"] = json.dumps(manifesto)

        resposta = restaurar(mesa, mestre, refazer(copia, mudar))
        assert resposta.status_code == 422
        assert revisao in resposta.json()["detail"]
        assert "veio de um app mais novo" in resposta.json()["detail"]
