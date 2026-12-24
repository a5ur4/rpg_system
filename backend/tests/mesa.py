"""Servidor de teste com banco, `data/` e conteúdo próprios (só as regras são as reais)."""

import asyncio
import io
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

import httpx2
import pytest
from fastapi.testclient import TestClient
from PIL import Image

from app.config import RAIZ, Config
from app.main import criar_app
from fichas import FICHAS

BACKEND = Path(__file__).resolve().parents[1]
SENHA = "senha-de-teste"

BLOCO = {
    "tamanho": "medio",
    "tipo": "Morto-vivo",
    "alinhamento": "Neutro",
    "ca": 13,
    "pv": 77,
    "dadosDeVida": "10d8+32",
    "deslocamentoMetros": 9,
    "atributos": dict.fromkeys(
        ["forca", "destreza", "constituicao", "inteligencia", "sabedoria", "carisma"], 10
    ),
    "salvaguardas": {},
    "percepcaoPassiva": 10,
    "nivelDesafio": "1",
    "xp": 200,
    "bonusProficiencia": 2,
}
MONSTRO = {
    "id": "vulto-teste",
    "publico": {"nome": "Vulto", "aparencia": "Uma sombra alta.", "imagemId": "monstro-teste"},
    "mestre": {
        "estatisticas": BLOCO,
        "adaptacao": "SEGREDO-ADAPTACAO",
        "tatica": "SEGREDO-TATICA",
    },
}
NPC = {
    "id": "velho-teste",
    "publico": {"nome": "Velho Anselmo", "aparencia": "Barba branca.", "imagemId": "npc-teste"},
    "mestre": {"voz": "SEGREDO-VOZ", "objetivo": "SEGREDO-OBJETIVO", "segredo": "SEGREDO-NPC"},
}
AVENTURA = {
    "id": "aventura-teste",
    "nome": "Teste",
    "premissa": "Uma sala.",
    "notasMestre": "SEGREDO-NOTAS",
    "salas": [
        {
            "id": "sala-teste",
            "publico": {
                "nome": "Salão",
                "textoLeitura": "Um salão frio.",
                "cenarioImagemId": "cenario-teste",
            },
            "mestre": {
                "descricao": "SEGREDO-SALA",
                "tempoMinutos": 5,
                "encontros": [
                    {
                        "id": "encontro-teste",
                        "nome": "SEGREDO-ENCONTRO",
                        "descricao": "SEGREDO-EMBOSCADA",
                        "monstros": [{"monstroId": "vulto-teste", "quantidade": 2}],
                    }
                ],
                "pistas": [
                    {
                        "id": "pista-segredo",
                        "texto": "Há marcas no chão.",
                        "comoObter": ["SEGREDO-COMO"],
                    }
                ],
            },
        }
    ],
}
IMAGENS = [
    {"id": i, "tipo": t, "arquivo": f"{i}.webp", "titulo": f"Esperada {t}"}
    for i, t in [("cenario-teste", "cenario"), ("monstro-teste", "monstro"), ("npc-teste", "npc")]
]


@pytest.fixture(scope="session")
def conteudo(tmp_path_factory) -> Path:
    raiz = tmp_path_factory.mktemp("content")
    shutil.copytree(RAIZ / "content" / "rules", raiz / "rules")
    pronto = {"id": "pronto-teste", "finalizado": True, "escolhas": FICHAS["barbaro"]}
    for arquivo, dados in {
        "adventure/aventura.json": AVENTURA,
        "adventure/imagens.json": IMAGENS,
        "monsters/vulto-teste.json": MONSTRO,
        "npcs/velho-teste.json": NPC,
        "characters/pronto-teste.json": pronto,
    }.items():
        (raiz / arquivo).parent.mkdir(exist_ok=True)
        (raiz / arquivo).write_text(json.dumps(dados), encoding="utf-8")
    return raiz


def migrar(url: str) -> None:
    subprocess.run(
        [sys.executable, "-m", "alembic", "upgrade", "head"],
        cwd=BACKEND,
        env=os.environ | {"DATABASE_URL": url},
        capture_output=True,
        check=True,
    )


class Mesa:
    """Um servidor de teste e os atalhos para entrar nele."""

    def __init__(self, cliente: TestClient, config: Config) -> None:
        self.cliente = cliente
        self.config = config

    @property
    def app(self):
        return self.cliente.app

    def pedir(self, metodo: str, caminho: str, token: str | None = None, **resto):
        cabecalhos = resto.pop("headers", {})
        if token:
            cabecalhos["authorization"] = f"Bearer {token}"
        # Só o token do pedido vale: os cookies de logins anteriores não entram.
        self.cliente.cookies.clear()
        return self.cliente.request(metodo, caminho, headers=cabecalhos, **resto)

    def juntos(self, *pedidos: tuple) -> list:
        """Manda `(método, caminho, token, resto?)` ao mesmo tempo, no laço do servidor."""

        async def mandar():
            transporte = httpx2.ASGITransport(app=self.app)
            async with httpx2.AsyncClient(transport=transporte, base_url="http://teste") as c:
                return await asyncio.gather(
                    *(
                        c.request(
                            metodo,
                            caminho,
                            headers={"authorization": f"Bearer {token}"} if token else {},
                            **(resto[0] if resto else {}),
                        )
                        for metodo, caminho, token, *resto in pedidos
                    )
                )

        return self.cliente.portal.call(mandar)

    def ok(self, metodo: str, caminho: str, token: str | None = None, **resto):
        resposta = self.pedir(metodo, caminho, token, **resto)
        assert resposta.status_code < 300, f"{resposta.status_code} {resposta.text}"
        return resposta.json() if resposta.content else None

    def mestre(self) -> str:
        return self.ok("POST", "/api/acesso/mestre", json={"senha": SENHA})["token"]

    def codigo(self, mestre: str) -> str:
        return self.ok("GET", "/api/mestre/sala-de-jogo", mestre)["codigo"]

    def jogador(self, nome: str, pin: str = "1234") -> str:
        dados = {"codigo": self.codigo(self.mestre()), "nome": nome, "pin": pin}
        return self.ok("POST", "/api/acesso/jogador", json=dados)["token"]

    def telao(self, mestre: str | None = None) -> str:
        link = self.ok("POST", "/api/mestre/telao-link", mestre or self.mestre())
        return self.ok("POST", "/api/acesso/telao", json={"chave": link["chave"]})["token"]

    def enviar_imagem(self, token: str, dados: bytes | None = None, **campos) -> dict:
        return self.ok(
            "POST",
            "/api/imagens",
            token,
            data={"tipo": "cenario", "titulo": "Uma imagem"} | campos,
            files={"arquivo": ("foto.png", dados or imagem(), "image/png")},
        )


def imagem(formato: str = "PNG", tamanho: tuple[int, int] = (800, 600), cor="red") -> bytes:
    saida = io.BytesIO()
    Image.new("RGB", tamanho, cor).save(saida, formato)
    return saida.getvalue()


@pytest.fixture
def configuracao(url_banco, tmp_path, conteudo) -> Config:
    migrar(url_banco)
    return Config(
        _env_file=None,
        database_url=url_banco,
        data_dir=tmp_path / "data",
        content_dir=conteudo,
        senha_mestre=SENHA,
        endereco_lan="192.168.0.50",
        porta_web=3000,
    )


@pytest.fixture
def mesa(configuracao):
    with TestClient(criar_app(configuracao)) as cliente:
        yield Mesa(cliente, configuracao)
