"""Endereço do site na rede local, para o QR code e os links."""

import ipaddress
import socket
from pathlib import Path

from app.config import Config


def detectar_ip() -> str:
    """IP privado da saída padrão. Não envia nada: conectar em UDP só escolhe a rota."""
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as sonda:
            sonda.connect(("192.0.2.1", 9))
            endereco = sonda.getsockname()[0]
    except OSError:
        return ""
    ip = ipaddress.ip_address(endereco)
    return endereco if ip.is_private and not ip.is_loopback else ""


def endereco_do_site(config: Config) -> str:
    """`ENDERECO_LAN` vale sempre; sem ele, só fora do contêiner há como detectar."""
    endereco = config.endereco_lan
    if not endereco and not Path("/.dockerenv").exists():
        endereco = detectar_ip()
    return f"http://{endereco or 'localhost'}:{config.porta_web}"
