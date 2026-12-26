"""O que o mestre precisa na hora de começar, no terminal: endereço, QR code, senha e link do
telão; e zerar a sessão.

Roda ao lado do servidor no ar (`python -m app.mesa_no_terminal [mostrar|zerar]`, usado por
`scripts/jogar.sh`) e fala com ele por HTTP, para nada ser gravado no banco por fora.
"""

import json
import os
import sys
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import Request, urlopen

import segno

from app.config import Config, obter_config
from app.servicos.rede import endereco_do_site
from app.servicos.seguranca import preparar_senha


def _pedir(metodo: str, caminho: str, token: str | None = None, corpo: dict | None = None) -> dict:
    """O JSON da resposta; vazio nas que não têm corpo (204)."""
    base = os.environ.get("CRIPTA_API", "http://127.0.0.1:8000")
    cabecalhos = {"Content-Type": "application/json"}
    if token:
        cabecalhos["Authorization"] = f"Bearer {token}"
    dados = None if corpo is None else json.dumps(corpo).encode()
    pedido = Request(base + caminho, data=dados, headers=cabecalhos, method=metodo)
    with urlopen(pedido, timeout=10) as resposta:
        texto = resposta.read()
    return json.loads(texto) if texto else {}


def _chave_do_telao(config: Config, mestre: str) -> str:
    """A mesma de sempre enquanto valer: um link novo desconectaria a TV já aberta."""
    arquivo = config.data_dir / "telao-chave.txt"
    if arquivo.exists():
        chave = arquivo.read_text(encoding="utf-8").strip()
        try:
            acesso = _pedir("POST", "/api/acesso/telao", corpo={"chave": chave})
        except HTTPError as erro:
            if erro.code not in (401, 422):
                raise
        else:
            _pedir("DELETE", "/api/acesso", acesso["token"])
            return chave
    chave = _pedir("POST", "/api/mestre/telao-link", mestre)["chave"]
    arquivo.parent.mkdir(parents=True, exist_ok=True)
    arquivo.touch(mode=0o600)
    arquivo.write_text(chave + "\n", encoding="utf-8")
    return chave


def mostrar(config: Config, senha: str, mestre: str) -> None:
    jogadores = _pedir("GET", "/api/mestre/sala-de-jogo", mestre)["urlJogadores"]
    site = endereco_do_site(config)
    telao = f"{site}/telao?{urlencode({'chave': _chave_do_telao(config, mestre)})}"
    print("\nAponte a câmera do celular para entrar na mesa:\n")
    segno.make(jogadores, error="m").terminal(out=sys.stdout, border=2)
    print(f"""
Jogadores (celular, no mesmo Wi-Fi):  {jogadores}
Painel do mestre (neste computador):  http://localhost:{config.porta_web}/mestre
Senha do mestre:                      {senha}
Telão (abra na TV ou na aba da TV):   {telao}
""")


def zerar(mestre: str) -> None:
    _pedir("POST", "/api/mestre/zerar", mestre)
    print("Sessão zerada: a mesa voltou ao começo. Fichas, jogadores e imagens ficaram.")


def main(argumentos: list[str]) -> int:
    comando = argumentos[0] if argumentos else "mostrar"
    if comando not in ("mostrar", "zerar"):
        print("Uso: python -m app.mesa_no_terminal [mostrar|zerar]", file=sys.stderr)
        return 2
    config = obter_config()
    senha, _ = preparar_senha(config)
    try:
        mestre = _pedir("POST", "/api/acesso/mestre", corpo={"senha": senha})["token"]
        try:
            if comando == "zerar":
                zerar(mestre)
            else:
                mostrar(config, senha, mestre)
        finally:
            _pedir("DELETE", "/api/acesso", mestre)
    except HTTPError as erro:
        print(f"O servidor recusou ({erro.code}): {erro.read().decode()[:200]}", file=sys.stderr)
        return 1
    except URLError as erro:
        print(f"O servidor não respondeu: {erro.reason}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
