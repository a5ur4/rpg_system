#!/usr/bin/env python3
"""Simula a mesa: mestre, 4 jogadores e telão, e mede quanto cada mudança de PV demora.

Sobe um servidor próprio, com banco e imagens numa pasta temporária (nunca toca em
`data/`), usa os personagens prontos e a aventura de `content/`, e sai com erro se
alguma entrega passar de 500 ms.

    cd backend && uv run python ../scripts/simular_mesa.py [--mudancas 40]
"""

import argparse
import asyncio
import json
import os
import socket
import statistics
import subprocess
import sys
import tempfile
import time
import urllib.error
import urllib.request
from pathlib import Path

from websockets.asyncio.client import connect

BACKEND = Path(__file__).resolve().parents[1] / "backend"
LIMITE_MS = 500
SENHA = "simulacao"
PRONTOS = {"Ana": "grusha", "Bia": "dora", "Caio": "rhaskar", "Duda": "nico"}


class Aparelho:
    def __init__(self, nome: str, porta: int, token: str) -> None:
        self.nome, self.porta, self.token = nome, porta, token
        self.pv: dict[str, int] = {}
        self.chegou = asyncio.Event()
        self.respostas: asyncio.Queue[dict] = asyncio.Queue()

    async def ligar(self) -> None:
        self.ws = await connect(f"ws://127.0.0.1:{self.porta}/ws", max_size=None)
        self.leitor = asyncio.create_task(self._ler())
        await self.acao("sistema.autenticar", token=self.token)

    async def _ler(self) -> None:
        async for texto in self.ws:
            mensagem = json.loads(texto)
            tipo, dados = mensagem["tipo"], mensagem["dados"]
            if tipo in ("acao.confirmada", "sistema.erro"):
                self.respostas.put_nowait(mensagem)
            elif tipo == "personagem.resumo":
                self.pv[dados["id"]] = dados["pvAtual"]
            elif tipo == "personagem.atualizado" and dados["estado"]:
                self.pv[dados["id"]] = dados["estado"]["pvAtual"]
            elif tipo == "sessao.estado":
                for p in dados["grupo"]:
                    estado = p.get("estado")
                    self.pv[p["id"]] = estado["pvAtual"] if estado else p.get("pvAtual")
            self.chegou.set()

    async def acao(self, tipo: str, /, **dados) -> None:
        await self.ws.send(json.dumps({"tipo": tipo, "dados": dados}))
        resposta = await asyncio.wait_for(self.respostas.get(), 10)
        if resposta["tipo"] != "acao.confirmada":
            raise RuntimeError(f"{self.nome}: {tipo} recusada: {resposta['dados']['mensagem']}")

    async def esperar_pv(self, personagem: str, pv: int, inicio: float) -> float:
        """Milissegundos entre o envio e a chegada do novo PV neste aparelho."""
        async with asyncio.timeout(5):
            while self.pv.get(personagem) != pv:
                self.chegou.clear()
                await self.chegou.wait()
        return (time.perf_counter() - inicio) * 1000


def pedir(base: str, metodo: str, caminho: str, token: str | None = None, corpo=None) -> dict:
    cabecalhos = {"Content-Type": "application/json"}
    if token:
        cabecalhos["Authorization"] = f"Bearer {token}"
    dados = None if corpo is None else json.dumps(corpo).encode()
    pedido = urllib.request.Request(base + caminho, dados, cabecalhos, method=metodo)
    with urllib.request.urlopen(pedido, timeout=30) as resposta:
        return json.loads(resposta.read() or "null")


def montar_mesa(base: str) -> tuple[str, dict[str, str], dict[str, str], str]:
    """Token do mestre, tokens e fichas dos jogadores, e token do telão."""
    mestre = pedir(base, "POST", "/api/acesso/mestre", corpo={"senha": SENHA})["token"]
    codigo = pedir(base, "GET", "/api/mestre/sala-de-jogo", mestre)["codigo"]
    tokens, fichas = {}, {}
    for nome, pronto in PRONTOS.items():
        entrada = {"codigo": codigo, "nome": nome, "pin": "1234"}
        tokens[nome] = pedir(base, "POST", "/api/acesso/jogador", corpo=entrada)["token"]
        criada = pedir(base, "POST", "/api/personagens", tokens[nome], {"prontoId": pronto})
        fichas[nome] = criada["personagem"]["id"]
        pedir(base, "POST", f"/api/personagens/{fichas[nome]}/finalizar", tokens[nome])
    chave = pedir(base, "POST", "/api/mestre/telao-link", mestre)["chave"]
    telao = pedir(base, "POST", "/api/acesso/telao", corpo={"chave": chave})["token"]
    return mestre, tokens, fichas, telao


async def simular(porta: int, mudancas: int) -> bool:
    mestre_token, tokens, fichas, telao = await asyncio.to_thread(
        montar_mesa, f"http://127.0.0.1:{porta}"
    )
    mestre = Aparelho("Mestre", porta, mestre_token)
    jogadores = [Aparelho(nome, porta, token) for nome, token in tokens.items()]
    aparelhos = [mestre, *jogadores, Aparelho("Telão", porta, telao)]
    for aparelho in aparelhos:
        await aparelho.ligar()
    await mestre.acao("sessao.iniciar")
    await mestre.acao("combate.iniciar", encontroId="goblins-do-salao")

    tempos: dict[str, list[float]] = {a.nome: [] for a in aparelhos}
    nomes = list(fichas)
    for n in range(mudancas):
        nome = nomes[n % len(nomes)]
        alvo = fichas[nome]
        antes = mestre.pv[alvo]
        # Alterna dano e cura, pelo mestre e pelo próprio jogador.
        ferir = (n // len(nomes)) % 2 == 0
        tipo, pv = ("personagem.dano", antes - 1) if ferir else ("personagem.cura", antes + 1)
        quem = mestre if n % 2 == 0 else jogadores[n % len(nomes)]
        inicio = time.perf_counter()
        envio = asyncio.create_task(quem.acao(tipo, personagemId=alvo, valor=1))
        chegadas = await asyncio.gather(*(a.esperar_pv(alvo, pv, inicio) for a in aparelhos))
        await envio
        for aparelho, ms in zip(aparelhos, chegadas, strict=True):
            tempos[aparelho.nome].append(ms)
    for aparelho in aparelhos:
        await aparelho.ws.close()
        await aparelho.leitor

    print(f"{mudancas} mudanças de PV, 6 aparelhos, durante um combate:")
    print(f"{'aparelho':<8} {'mediana':>9} {'pior':>9}")
    for nome, lista in tempos.items():
        print(f"{nome:<8} {statistics.median(lista):>6.0f} ms {max(lista):>6.0f} ms")
    pior = max(max(lista) for lista in tempos.values())
    print(f"Pior de todas: {pior:.0f} ms (limite {LIMITE_MS} ms)")
    return pior < LIMITE_MS


def main() -> int:
    argumentos = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    argumentos.add_argument("--mudancas", type=int, default=40)
    mudancas = argumentos.parse_args().mudancas
    with socket.socket() as livre:
        livre.bind(("127.0.0.1", 0))
        porta = livre.getsockname()[1]
    with tempfile.TemporaryDirectory() as pasta:
        ambiente = os.environ | {
            "DATABASE_URL": f"sqlite+aiosqlite:///{pasta}/mesa.db",
            "DATA_DIR": pasta,
            "CONTENT_DIR": str(BACKEND.parent / "content"),
            "SENHA_MESTRE": SENHA,
        }
        subprocess.run(
            [sys.executable, "-m", "alembic", "upgrade", "head"],
            cwd=BACKEND,
            env=ambiente,
            check=True,
            capture_output=True,
        )
        comando = [sys.executable, "-m", "uvicorn", "app.main:app", "--port", str(porta)]
        servidor = subprocess.Popen(
            [*comando, "--ws-max-size", "65536", "--log-level", "warning"],
            cwd=BACKEND,
            env=ambiente,
            stdout=subprocess.DEVNULL,
        )
        try:
            for _ in range(200):
                try:
                    pedir(f"http://127.0.0.1:{porta}", "GET", "/api/health")
                    break
                except urllib.error.URLError, ConnectionError:
                    time.sleep(0.1)
            return 0 if asyncio.run(simular(porta, mudancas)) else 1
        finally:
            servidor.terminate()
            servidor.wait(timeout=10)


if __name__ == "__main__":
    sys.exit(main())
