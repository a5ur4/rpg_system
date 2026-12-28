#!/usr/bin/env python3
"""Estabilidade: 6 conexões (mestre, 4 jogadores e telão) agindo sem parar por muito tempo.

Sobe um servidor próprio numa pasta temporária (nunca toca em `data/`) e, durante o tempo
pedido, mistura dano e cura, condições, salas, telão, rolagens, combates, desfazer e
aparelhos que caem e voltam. Sai com erro se uma ação for recusada ou demorar, se algum
aparelho ficar com um PV diferente do que foi feito, se o servidor registrar um erro ou se a
memória dele crescer sem parar.

    cd backend && uv run python ../scripts/estabilidade.py [--minutos 30] [--pausa 0.3]

Sobre a memória: os objetos Python do servidor não se acumulam por ação (contagem igual depois
de 2.000 e de 6.000 ações). O que cresce é o registro da mesa, no banco, e o "desfazer" o lê
inteiro: um pico de uns 2,5 MB a cada 1.000 linhas, que o Python nem sempre devolve ao
sistema. Não há limite até zerar a sessão. Medido em 30 minutos e 5.300 ações: de 97 a 105 MB.
Uma noite de 4h30 numa mesa de verdade fica em poucos milhares de linhas, ou seja, mais uns
5 a 10 MB.
"""

import argparse
import asyncio
import os
import random
import socket
import statistics
import subprocess
import sys
import tempfile
import time
import urllib.error
from pathlib import Path

from simular_mesa import BACKEND, SENHA, Aparelho, montar_mesa, pedir

# Quanto a memória pode subir entre o começo e o fim, já passado o aquecimento.
LIMITE_MB = 15
SALAS = ["porta-da-cripta", "salao-dos-goblins", "capela-do-juramento", "ossuario"]


def memoria_mb(pid: int) -> float:
    for linha in Path(f"/proc/{pid}/status").read_text().splitlines():
        if linha.startswith("VmRSS:"):
            return int(linha.split()[1]) / 1024
    raise RuntimeError("sem VmRSS")


class Mesa:
    def __init__(self, porta: int) -> None:
        self.porta, self.base = porta, f"http://127.0.0.1:{porta}"
        self.acoes = self.reconexoes = self.conferencias = self.combates = 0
        self.pior_ms = 0.0
        self.pausa = 0.3  # segundos entre uma ação e a próxima
        self.fora = ""  # o jogador cujo aparelho está desligado agora

    async def montar(self) -> None:
        mestre, tokens, self.fichas, telao = await asyncio.to_thread(montar_mesa, self.base)
        self.mestre = Aparelho("Mestre", self.porta, mestre)
        self.jogadores = {n: Aparelho(n, self.porta, t) for n, t in tokens.items()}
        self.telao = Aparelho("Telão", self.porta, telao)
        for aparelho in self.aparelhos():
            await aparelho.ligar()
        await self.agir(self.mestre, "sessao.iniciar")
        # O PV que cada ficha deve ter: a conta de quem fez as ações.
        self.pv = dict(self.mestre.pv)

    def aparelhos(self) -> list[Aparelho]:
        return [self.mestre, *self.jogadores.values(), self.telao]

    async def agir(self, quem: Aparelho, tipo: str, **dados) -> None:
        inicio = time.perf_counter()
        await quem.acao(tipo, **dados)
        self.pior_ms = max(self.pior_ms, (time.perf_counter() - inicio) * 1000)
        self.acoes += 1

    async def sessao(self) -> dict:
        return await asyncio.to_thread(pedir, self.base, "GET", "/api/sessao", self.mestre.token)

    # --- o que se faz numa mesa -------------------------------------------------------

    async def vida(self) -> None:
        nome = random.choice(list(self.fichas))
        ficha = self.fichas[nome]
        ferir = self.pv[ficha] > 6 and random.random() < 0.6
        quem = self.mestre if random.random() < 0.6 or nome == self.fora else self.jogadores[nome]
        antes = self.pv[ficha]
        await self.agir(
            quem, f"personagem.{'dano' if ferir else 'cura'}", personagemId=ficha, valor=2
        )
        sessao = await self.sessao()
        depois = next(p for p in sessao["grupo"] if p["id"] == ficha)["estado"]["pvAtual"]
        # A cura para no máximo; o dano tira exatamente o que foi dito.
        assert depois == antes - 2 if ferir else antes <= depois <= antes + 2, (nome, antes, depois)
        self.pv[ficha] = depois

    async def condicao(self) -> None:
        await self.agir(
            self.mestre,
            "personagem.condicao",
            personagemId=random.choice(list(self.fichas.values())),
            condicaoId=random.choice(["caido", "envenenado", "amedrontado"]),
            ativa=random.random() < 0.5,
        )

    async def cena(self) -> None:
        await self.agir(self.mestre, "sessao.sala", salaId=random.choice(SALAS))
        modo = random.choice(["cenario", "espera", "combate"])
        await self.agir(self.mestre, "sessao.telao", modo=modo, imagemId=None, alvo=None)

    async def rolagem(self) -> None:
        await self.agir(
            random.choice(list(self.jogadores.values())),
            "dados.rolar",
            dado="d20",
            quantidade=1,
            modificador=3,
            modo="normal",
            fonte="fisico",
            resultados=[random.randint(1, 20)],
            motivo="teste",
            secreta=False,
        )

    async def desfazer(self) -> None:
        ficha = random.choice(list(self.fichas.values()))
        if self.pv[ficha] <= 2:
            return
        await self.agir(self.mestre, "personagem.dano", personagemId=ficha, valor=1)
        ultima = (await self.sessao())["desfazer"][0]
        await self.agir(self.mestre, "sessao.desfazer", acaoId=ultima["id"])

    async def combate(self) -> None:
        await self.agir(self.mestre, "combate.iniciar", encontroId="goblins-do-salao")
        lista = (await self.sessao())["iniciativa"]
        for c in lista:
            if c["iniciativa"] is None:
                await self.agir(
                    self.mestre,
                    "combate.iniciativa",
                    combatenteId=c["id"],
                    valor=random.randint(1, 20),
                    modo="normal",
                )
        for _ in range(6):
            await self.agir(self.mestre, "combate.proximo-turno")
            await self.vida()
        monstro = next(c for c in lista if c["tipo"] != "personagem")
        await self.agir(
            self.mestre,
            "combate.dano",
            combatenteId=monstro["id"],
            danos=[{"valor": 3, "tipoDano": None}],
        )
        await self.agir(self.mestre, "combate.encerrar")
        self.combates += 1

    async def reconectar(self) -> None:
        nome = random.choice(list(self.jogadores))
        antigo = self.jogadores[nome]
        await antigo.ws.close()
        await antigo.leitor
        self.fora = nome
        await self.vida()  # a mesa segue enquanto o aparelho está fora
        novo = self.jogadores[nome] = Aparelho(nome, self.porta, antigo.token)
        await novo.ligar()
        self.fora = ""
        self.reconexoes += 1

    async def conferir(self) -> None:
        """Todo aparelho tem, sem recarregar, o mesmo PV da conta."""
        for ficha, pv in self.pv.items():
            for aparelho in self.aparelhos():
                await aparelho.esperar_pv(ficha, pv, time.perf_counter())
        self.conferencias += 1

    async def correr(self, segundos: float, pid: int) -> list[tuple[float, float]]:
        inicio = time.monotonic()
        amostras: list[tuple[float, float]] = []
        proxima = {"memoria": 0.0, "combate": 60.0, "reconectar": 20.0, "conferir": 10.0}
        anuncio = 0.0
        while (passado := time.monotonic() - inicio) < segundos:
            if passado >= proxima["memoria"]:
                amostras.append((passado, memoria_mb(pid)))
                proxima["memoria"] = passado + 10
            if passado >= anuncio:
                print(
                    f"  {passado / 60:5.1f} min: {self.acoes} ações, {self.combates} combates, "
                    f"{self.reconexoes} reconexões, {amostras[-1][1]:.0f} MB",
                    flush=True,
                )
                anuncio = passado + 120
            for nome, intervalo, fazer in (
                ("combate", 90, self.combate),
                ("reconectar", 25, self.reconectar),
                ("conferir", 15, self.conferir),
            ):
                if passado >= proxima[nome]:
                    await fazer()
                    proxima[nome] = passado + intervalo
            passo = random.choice([self.vida, self.vida, self.condicao, self.cena, self.rolagem])
            if random.random() < 0.05:
                passo = self.desfazer
            await passo()
            await asyncio.sleep(self.pausa)
        await self.conferir()
        for aparelho in self.aparelhos():
            await aparelho.ws.close()
            await aparelho.leitor
        return amostras


def crescimento(amostras: list[tuple[float, float]]) -> tuple[float, float]:
    """MB a mais entre o primeiro e o último terço (sem o aquecimento) e a inclinação em
    MB por hora."""
    fim = amostras[-1][0]
    estaveis = [a for a in amostras if a[0] >= min(300.0, fim / 4)]
    terco = max(len(estaveis) // 3, 1)
    subiu = statistics.median(m for _, m in estaveis[-terco:]) - statistics.median(
        m for _, m in estaveis[:terco]
    )
    inclinacao = statistics.linear_regression(*zip(*estaveis, strict=True)).slope * 3600
    return subiu, inclinacao


def main() -> int:
    argumentos = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    argumentos.add_argument("--minutos", type=float, default=30)
    argumentos.add_argument("--pausa", type=float, default=0.3, help="0 acelera a sessão")
    pedido = argumentos.parse_args()
    minutos = pedido.minutos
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
        registro = Path(pasta) / "servidor.log"
        with registro.open("w") as saida:
            comando = [sys.executable, "-m", "uvicorn", "app.main:app", "--port", str(porta)]
            servidor = subprocess.Popen(
                [*comando, "--ws-max-size", "65536"],
                cwd=BACKEND,
                env=ambiente,
                stdout=saida,
                stderr=subprocess.STDOUT,
            )
        try:
            for _ in range(200):
                try:
                    pedir(f"http://127.0.0.1:{porta}", "GET", "/api/health")
                    break
                except urllib.error.URLError, ConnectionError:
                    time.sleep(0.1)

            async def rodar():
                mesa = Mesa(porta)
                mesa.pausa = pedido.pausa
                await mesa.montar()
                return mesa, await mesa.correr(minutos * 60, servidor.pid)

            mesa, amostras = asyncio.run(rodar())
            assert servidor.poll() is None, "o servidor caiu"
        finally:
            servidor.terminate()
            servidor.wait(timeout=10)
            texto = registro.read_text()
        erros = [
            linha
            for linha in texto.splitlines()
            if "Traceback" in linha or "ERROR" in linha or '" 500 ' in linha
        ]

    subiu, inclinacao = crescimento(amostras)
    print(
        f"\n{minutos:g} min, 6 conexões: {mesa.acoes} ações, {mesa.combates} combates, "
        f"{mesa.reconexoes} reconexões, {mesa.conferencias} conferências de estado sem diferença.\n"
        f"Ação mais lenta: {mesa.pior_ms:.0f} ms. Erros no registro do servidor: {len(erros)}.\n"
        f"Memória do servidor: início {amostras[0][1]:.0f} MB, fim {amostras[-1][1]:.0f} MB, "
        f"maior {max(m for _, m in amostras):.0f} MB; do primeiro ao último terço "
        f"{subiu:+.1f} MB ({inclinacao:+.1f} MB/h)."
    )
    for linha in erros[:10]:
        print(linha)
    return 0 if not erros and subiu < LIMITE_MB else 1


if __name__ == "__main__":
    sys.exit(main())
