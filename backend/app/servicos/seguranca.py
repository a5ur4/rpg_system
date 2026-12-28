"""Senhas, PINs, tokens e limite de tentativas."""

import base64
import hashlib
import hmac
import secrets
import time
from datetime import UTC, datetime, timedelta
from pathlib import Path

from app.config import Config

# Sem 0/O e 1/I/L, para digitar no celular sem erro.
ALFABETO_CODIGO = "ABCDEFGHJKMNPQRSTUVWXYZ23456789"
# Contado do login. É também o prazo do cookie das imagens.
VALIDADE_DA_SESSAO = timedelta(days=7)


def _scrypt(segredo: str, sal: bytes) -> bytes:
    return hashlib.scrypt(segredo.encode(), salt=sal, n=2**14, r=8, p=1)


def hash_segredo(segredo: str) -> str:
    """Lento de propósito: chame com `asyncio.to_thread`."""
    sal = secrets.token_bytes(16)
    return f"{base64.b64encode(sal).decode()}${base64.b64encode(_scrypt(segredo, sal)).decode()}"


def conferir_segredo(segredo: str, guardado: str) -> bool:
    sal, resumo = (base64.b64decode(parte) for parte in guardado.split("$"))
    return hmac.compare_digest(_scrypt(segredo, sal), resumo)


def novo_token() -> str:
    return secrets.token_urlsafe(32)


def hash_token(token: str) -> str:
    """Para tokens aleatórios longos, um SHA-256 basta."""
    return hashlib.sha256(token.encode()).hexdigest()


def hash_token_do_mestre(token: str, senha: str) -> str:
    """Amarrado à senha: trocada a senha, a sessão antiga não é mais achada, nem depois de
    voltar a uma cópia do banco."""
    return hmac.new(senha.encode(), token.encode(), hashlib.sha256).hexdigest()


def corte_das_sessoes() -> datetime:
    """Sessão aberta até este instante já venceu."""
    return datetime.now(UTC) - VALIDADE_DA_SESSAO


def novo_codigo() -> str:
    return "".join(secrets.choice(ALFABETO_CODIGO) for _ in range(6))


class Limitador:
    """Tentativas erradas por chave dentro de uma janela. Vale para o processo único."""

    def __init__(self, janela_segundos: float = 300) -> None:
        self.janela = janela_segundos
        self._tentativas: dict[str, list[float]] = {}

    def tentar(self, chave: str, maximo: int = 5, janela: float | None = None) -> float:
        """Conta a tentativa antes de conferir (pedidos em paralelo não escapam).

        Devolve 0 se pode seguir, ou quantos segundos faltam para tentar de novo.
        """
        janela = janela or self.janela
        agora = time.monotonic()
        recentes = [t for t in self._tentativas.get(chave, []) if agora - t < janela]
        self._tentativas[chave] = recentes
        if len(recentes) >= maximo:
            return janela - (agora - recentes[0])
        recentes.append(agora)
        return 0

    def acertou(self, chave: str) -> None:
        """A tentativa certa não conta como erro."""
        if self._tentativas.get(chave):
            self._tentativas[chave].pop()

    def liberar(self, chave: str) -> None:
        self._tentativas.pop(chave, None)


def _em_conteiner() -> bool:
    return Path("/.dockerenv").exists()


def preparar_senha(config: Config) -> tuple[str, str]:
    """Senha do mestre e o aviso para o terminal.

    Sem `SENHA_MESTRE`, gera uma e grava no `.env`; no contêiner (que não enxerga o
    `.env`), em `data/senha-mestre.txt`, que é mostrado a cada início.
    """
    if config.senha_mestre:
        return config.senha_mestre, "Senha do mestre: a de SENHA_MESTRE (.env)."
    arquivo = config.data_dir / "senha-mestre.txt"
    if arquivo.exists() and (senha := arquivo.read_text(encoding="utf-8").strip()):
        return senha, f"Senha do mestre: {senha} (guardada em {arquivo})."
    senha = secrets.token_urlsafe(9)
    if not _em_conteiner():
        try:
            anterior = (
                config.arquivo_env.read_text(encoding="utf-8")
                if config.arquivo_env.exists()
                else ""
            )
            separador = "" if not anterior or anterior.endswith("\n") else "\n"
            with config.arquivo_env.open("a", encoding="utf-8") as env:
                env.write(f"{separador}SENHA_MESTRE={senha}\n")
            return senha, f"Senha do mestre gerada: {senha} (gravada em {config.arquivo_env})."
        except OSError:
            pass
    arquivo.parent.mkdir(parents=True, exist_ok=True)
    arquivo.touch(mode=0o600)
    arquivo.write_text(senha + "\n", encoding="utf-8")
    return senha, f"Senha do mestre gerada: {senha} (guardada em {arquivo})."
