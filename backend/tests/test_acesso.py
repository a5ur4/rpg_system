"""Acesso, limite de tentativas e permissão de cada rota."""

import re
from datetime import datetime

from fastapi.routing import APIRoute
from sqlalchemy import select

from app.config import Config
from app.db.base import Base
from app.schemas.api import MAXIMO_A_ARRUMAR
from app.servicos.seguranca import (
    conferir_segredo,
    hash_token,
    hash_token_do_mestre,
    preparar_senha,
)
from mesa import SENHA

M, J, T = "mestre", "jogador", "telao"
TODOS = {M, J, T}
ABERTAS = {
    ("GET", "/api/health"),
    ("POST", "/api/acesso/mestre"),
    ("POST", "/api/acesso/jogador"),
    ("POST", "/api/acesso/telao"),
    # Sem token: só respondem a quem vem pelo portão (ver `test_externo.py`).
    ("GET", "/api/externo/conferir"),
    ("POST", "/api/externo/convite"),
}
# Toda rota com acesso precisa estar aqui: rota nova sem linha faz o teste falhar.
PERMISSOES = {
    ("GET", "/api/acesso"): TODOS,
    ("DELETE", "/api/acesso"): TODOS,
    ("GET", "/api/regras"): TODOS,
    ("GET", "/api/sessao"): TODOS,
    ("GET", "/api/personagens"): {M, J},
    ("POST", "/api/personagens"): {M, J},
    ("GET", "/api/personagens/prontos"): {M, J},
    ("GET", "/api/personagens/grupo"): TODOS,
    ("POST", "/api/personagens/previa"): {M, J},
    ("GET", "/api/personagens/{personagem_id}"): {M, J},
    ("PUT", "/api/personagens/{personagem_id}"): {M, J},
    ("DELETE", "/api/personagens/{personagem_id}"): {M, J},
    ("POST", "/api/personagens/{personagem_id}/finalizar"): {M, J},
    ("POST", "/api/personagens/{personagem_id}/reabrir"): {M},
    ("POST", "/api/personagens/{personagem_id}/retrato"): {M, J},
    ("DELETE", "/api/personagens/{personagem_id}/retrato"): {M, J},
    ("GET", "/api/imagens"): {M},
    ("POST", "/api/imagens"): {M},
    ("GET", "/api/imagens/visiveis"): TODOS,
    ("GET", "/api/imagens/esperadas"): {M},
    ("GET", "/api/imagens/{imagem_id}/arquivo"): TODOS,
    ("PUT", "/api/imagens/{imagem_id}/arquivo"): {M},
    ("PATCH", "/api/imagens/{imagem_id}"): {M},
    ("DELETE", "/api/imagens/{imagem_id}"): {M},
    ("PUT", "/api/imagens/{imagem_id}/revelada"): {M},
    ("PUT", "/api/imagens/{imagem_id}/associacao"): {M},
    ("DELETE", "/api/imagens/{imagem_id}/associacao"): {M},
    **{
        (metodo, f"/api/{colecao}{sufixo}"): {M}
        for colecao in ("monstros", "npcs")
        for metodo, sufixo in [
            ("GET", ""),
            ("POST", ""),
            ("GET", "/{criatura_id}"),
            ("PUT", "/{criatura_id}"),
            ("DELETE", "/{criatura_id}"),
        ]
    },
    ("GET", "/api/mestre/aventura"): {M},
    ("GET", "/api/mestre/sala-de-jogo"): {M},
    ("POST", "/api/mestre/telao-link"): {M},
    ("POST", "/api/mestre/zerar"): {M},
    ("GET", "/api/mestre/jogadores"): {M},
    ("PUT", "/api/mestre/jogadores/{jogador_id}/pin"): {M},
    ("DELETE", "/api/mestre/jogadores/{jogador_id}"): {M},
    ("GET", "/api/mestre/backup"): {M},
    ("POST", "/api/mestre/backup"): {M},
    ("GET", "/api/mestre/telao"): {M},
    ("GET", "/api/mestre/celulares"): {M},
    ("GET", "/api/mestre/roteiro"): {M},
    ("GET", "/api/mestre/impressos"): {M},
    ("POST", "/api/imagens/mapa-do-app"): {M},
    ("GET", "/api/mestre/externo"): {M},
    ("DELETE", "/api/mestre/externo"): {M},
    ("GET", "/api/telao/entrada"): {M, T},
}


def rotas_da_api(app) -> set[tuple[str, str]]:
    caminhos = app.openapi()["paths"]
    return {(metodo.upper(), caminho) for caminho, itens in caminhos.items() for metodo in itens}


def test_toda_rota_confere_o_papel(mesa):
    assert rotas_da_api(mesa.app) == ABERTAS | set(PERMISSOES)
    mestre = mesa.mestre()
    tokens = {J: mesa.jogador("Ana"), T: mesa.telao(mestre)}
    for (metodo, caminho), papeis in PERMISSOES.items():
        url = caminho.replace("{personagem_id}", "x").replace("{imagem_id}", "x")
        url = url.replace("{criatura_id}", "x").replace("{jogador_id}", "x")
        assert mesa.pedir(metodo, url).status_code == 401, (metodo, caminho)
        assert mesa.pedir(metodo, url, "token-falso").status_code == 401, (metodo, caminho)
        for papel, token in tokens.items():
            if papel not in papeis:
                resposta = mesa.pedir(metodo, url, token)
                assert resposta.status_code == 403, (papel, metodo, caminho, resposta.text)


def test_nao_ha_rota_fora_do_esquema(mesa):
    rotas = [r for r in mesa.app.routes if isinstance(r, APIRoute)]
    assert all(r.include_in_schema for r in rotas)


def test_mestre_entra_com_a_senha_e_sai(mesa):
    assert mesa.pedir("POST", "/api/acesso/mestre", json={"senha": "errada"}).status_code == 401
    token = mesa.mestre()
    assert mesa.ok("GET", "/api/acesso", token)["papel"] == "mestre"
    mesa.ok("DELETE", "/api/acesso", token)
    assert mesa.pedir("GET", "/api/acesso", token).status_code == 401


def test_senha_do_mestre_trava_depois_de_cinco_erros(mesa):
    for _ in range(5):
        resposta = mesa.pedir("POST", "/api/acesso/mestre", json={"senha": "errada"})
        assert resposta.status_code == 401
    travada = mesa.pedir("POST", "/api/acesso/mestre", json={"senha": SENHA})
    assert travada.status_code == 429
    assert int(travada.headers["retry-after"]) > 0


def test_jogador_entra_e_volta_de_outro_aparelho(mesa):
    codigo = mesa.codigo(mesa.mestre())
    entrar = {"codigo": codigo.lower(), "nome": "Ana Clara", "pin": "1234"}
    primeiro = mesa.ok("POST", "/api/acesso/jogador", json=entrar)
    outro = entrar | {"nome": "  ana   clara "}
    segundo = mesa.ok("POST", "/api/acesso/jogador", json=outro)
    assert primeiro["jogadorId"] == segundo["jogadorId"]
    assert primeiro["token"] != segundo["token"]
    assert mesa.ok("GET", "/api/acesso", primeiro["token"])["nome"] == "Ana Clara"


def test_limite_do_nome_vale_depois_de_normalizar(mesa):
    mestre = mesa.mestre()
    base = {"codigo": mesa.codigo(mestre), "pin": "1234"}
    # U+0958 vira duas letras em NFC: 80 delas passariam de 80 depois de arrumadas.
    for nome in ("\u0958" * 80, "\u0958" * 41, "a" * 81, "   "):
        resposta = mesa.pedir("POST", "/api/acesso/jogador", json=base | {"nome": nome})
        assert resposta.status_code == 422, resposta.text
        assert "nome" in resposta.json()["detail"]
    assert mesa.ok("GET", "/api/mestre/jogadores", mestre) == []
    # No limite (também quem só fica curto depois de juntar os acentos) entra e cria ficha.
    for nome in ("\u0958" * 40, "e\u0301" * 80):
        entrou = mesa.ok("POST", "/api/acesso/jogador", json=base | {"nome": nome})
        assert len(entrou["nome"]) == 80
        mesa.ok("POST", "/api/personagens", entrou["token"], json={})
    assert len(mesa.ok("GET", "/api/personagens/grupo", mestre)) == 2


def test_nome_enorme_e_recusado_antes_de_ser_arrumado(mesa, monkeypatch):
    codigo = mesa.codigo(mesa.mestre())
    olhadas = []
    monkeypatch.setattr("app.schemas.api._invisivel", lambda c: olhadas.append(c) or False)
    for tamanho in (MAXIMO_A_ARRUMAR + 1, 1_000_000):
        entrar = {"codigo": codigo, "nome": "a" * tamanho, "pin": "1234"}
        resposta = mesa.pedir("POST", "/api/acesso/jogador", json=entrar)
        assert resposta.status_code == 422, resposta.text
        assert resposta.json()["detail"] == "Pedido inválido: nome: é longo demais."
    assert olhadas == []


def test_nome_com_emoji_composto_acentos_e_espacos_repetidos_continua_aceito(mesa):
    codigo = mesa.codigo(mesa.mestre())
    familia = "\U0001f468\u200d\U0001f469\u200d\U0001f467"
    # Com as sobras, bem acima de 80; arrumado, cabe.
    nome = f"  Jose\u0301{' ' * 500}da   Conceição {familia}  "
    entrar = {"codigo": codigo, "nome": nome, "pin": "1234"}
    entrou = mesa.ok("POST", "/api/acesso/jogador", json=entrar)
    assert entrou["nome"] == f"José da Conceição {familia}"


def test_codigo_pin_errado_e_bloqueio_por_nome(mesa):
    mestre = mesa.mestre()
    codigo = mesa.codigo(mestre)
    base = {"codigo": codigo, "nome": "Ana", "pin": "1234"}
    errado = base | {"codigo": "ZZZZZZ"}
    assert mesa.pedir("POST", "/api/acesso/jogador", json=errado).status_code == 401
    mesa.ok("POST", "/api/acesso/jogador", json=base)
    for _ in range(5):
        resposta = mesa.pedir("POST", "/api/acesso/jogador", json=base | {"pin": "0000"})
        assert resposta.status_code == 401
    assert mesa.pedir("POST", "/api/acesso/jogador", json=base).status_code == 429
    mesa.ok("POST", "/api/acesso/jogador", json=base | {"nome": "Bia"})

    # O mestre redefine o PIN de quem esqueceu: os aparelhos antigos saem.
    ana = next(j for j in mesa.ok("GET", "/api/mestre/jogadores", mestre) if j["nome"] == "Ana")
    mesa.ok("PUT", f"/api/mestre/jogadores/{ana['id']}/pin", mestre, json={"pin": "9999"})
    mesa.ok("POST", "/api/acesso/jogador", json=base | {"pin": "9999"})


def test_pin_precisa_ter_quatro_digitos(mesa):
    codigo = mesa.codigo(mesa.mestre())
    resposta = mesa.pedir(
        "POST", "/api/acesso/jogador", json={"codigo": codigo, "nome": "Ana", "pin": "12a"}
    )
    assert resposta.status_code == 422
    assert "pin" in resposta.json()["detail"]


def test_telao_usa_link_proprio_e_o_link_novo_derruba_o_antigo(mesa):
    mestre = mesa.mestre()
    link = mesa.ok("POST", "/api/mestre/telao-link", mestre)
    assert link["url"] == f"http://192.168.0.50:3000/telao?chave={link['chave']}"
    token = mesa.ok("POST", "/api/acesso/telao", json={"chave": link["chave"]})["token"]
    assert mesa.ok("GET", "/api/sessao", token)["modo"] == "espera"
    mesa.ok("POST", "/api/mestre/telao-link", mestre)
    assert mesa.pedir("GET", "/api/sessao", token).status_code == 401
    antiga = mesa.pedir("POST", "/api/acesso/telao", json={"chave": link["chave"]})
    assert antiga.status_code == 401


def test_link_dos_jogadores_usa_o_endereco_da_rede(mesa):
    sala = mesa.ok("GET", "/api/mestre/sala-de-jogo", mesa.mestre())
    assert sala["urlJogadores"] == f"http://192.168.0.50:3000/entrar?codigo={sala['codigo']}"


def test_tokens_e_pins_nao_ficam_em_texto_no_banco(mesa):
    mestre = mesa.mestre()
    chave = mesa.ok("POST", "/api/mestre/telao-link", mestre)["chave"]
    telao = mesa.ok("POST", "/api/acesso/telao", json={"chave": chave})["token"]
    token = mesa.jogador("Ana", "4821")

    async def ler() -> dict[str, list[dict]]:
        async with mesa.app.state.sessoes() as db:
            return {
                t.name: [dict(linha) for linha in (await db.execute(select(t))).mappings()]
                for t in Base.metadata.sorted_tables
            }

    banco = mesa.cliente.portal.call(ler)
    valores = [
        (tabela, coluna, valor)
        for tabela, linhas in banco.items()
        for linha in linhas
        for coluna, valor in linha.items()
    ]

    # Token e chave são longos e sorteados: não aparecem em nenhum valor, nem por acaso.
    for segredo in (mestre, telao, chave, token):
        assert not [v for v in valores if segredo in str(v[2])]
    # O que fica no lugar deles é o hash.
    hashes = {a["token_hash"] for a in banco["acessos"]}
    # O do mestre leva a senha junto (ver `test_sessoes.py`).
    assert {hash_token_do_mestre(mestre, SENHA), hash_token(telao), hash_token(token)} <= hashes
    assert banco["sessoes"][0]["chave_telao_hash"] == hash_token(chave)
    [ana] = banco["jogadores"]
    assert conferir_segredo("4821", ana["pin_hash"])

    # Quatro dígitos aparecem por acaso em hashes, ids sorteados e microssegundos. Procure o
    # PIN em todo o resto, e confira o formato do que fica de fora.
    aleatorios = {
        ("acessos", "token_hash"): r"[0-9a-f]{64}",
        ("sessoes", "chave_telao_hash"): r"[0-9a-f]{64}",
        ("jogadores", "pin_hash"): r"[A-Za-z0-9+/]{22}==\$[A-Za-z0-9+/]{86}==",
        ("jogadores", "id"): r"jog-[0-9a-f]{12}",
        ("acessos", "jogador_id"): r"jog-[0-9a-f]{12}|None",
    }
    for tabela, coluna, valor in valores:
        if formato := aleatorios.get((tabela, coluna)):
            assert re.fullmatch(formato, str(valor)), (tabela, coluna, valor)
        elif not isinstance(valor, datetime):
            assert "4821" not in str(valor), (tabela, coluna, valor)


def test_senha_gerada_vai_para_o_env_e_e_reaproveitada(tmp_path, monkeypatch):
    monkeypatch.delenv("SENHA_MESTRE")
    # Os testes também rodam no contêiner, onde o `.env` não é usado.
    monkeypatch.setattr("app.servicos.seguranca._em_conteiner", lambda: False)
    env = tmp_path / ".env"
    env.write_text("PORTA_WEB=3000", encoding="utf-8")
    config = Config(_env_file=None, arquivo_env=env, data_dir=tmp_path / "data", senha_mestre="")
    senha, aviso = preparar_senha(config)
    assert senha in aviso and len(senha) >= 10
    lido = Config(_env_file=env, arquivo_env=env)
    assert (lido.senha_mestre, lido.porta_web) == (senha, 3000)
    assert preparar_senha(lido)[0] == senha


def test_senha_sem_env_gravavel_fica_em_data(tmp_path):
    config = Config(
        _env_file=None,
        arquivo_env=tmp_path / "nao" / "existe" / ".env",
        data_dir=tmp_path / "data",
        senha_mestre="",
    )
    senha, _ = preparar_senha(config)
    assert (tmp_path / "data" / "senha-mestre.txt").read_text().strip() == senha
    assert senha in preparar_senha(config)[1]
    assert preparar_senha(config)[0] == senha
