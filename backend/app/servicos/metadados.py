"""Tira do arquivo de imagem o que não é desenho: EXIF (com o GPS), XMP, IPTC, comentários e
o que vier depois do fim da imagem.

Os blocos são copiados como estão, sem decodificar: nada é recomprimido. Cada formato tem a
lista do que fica; o resto sai, mesmo o que não conhecemos.
"""

import re

# Marcador do JPEG: 0xFF e um código. 00, RSTn e FF fazem parte dos dados comprimidos.
_MARCADOR_JPEG = re.compile(rb"\xff[^\x00\xd0-\xd7\xff]")
# Desenho, cor, resolução e animação.
_BLOCOS_PNG = frozenset(
    {b"IHDR", b"PLTE", b"IDAT", b"IEND", b"tRNS", b"gAMA", b"cHRM", b"sRGB", b"iCCP"}
    | {b"cICP", b"sBIT", b"bKGD", b"pHYs", b"acTL", b"fcTL", b"fdAT"}
)
_QUADRO_WEBP = frozenset({b"ALPH", b"VP8 ", b"VP8L"})
_BLOCOS_WEBP = _QUADRO_WEBP | {b"VP8X", b"ICCP", b"ANIM", b"ANMF"}


def _jpeg(dados: bytes) -> bytes:
    partes = [dados[:2]]
    posicao = 2
    while marcador := _MARCADOR_JPEG.search(dados, posicao):
        codigo = dados[marcador.start() + 1]
        if codigo == 0xD9:  # fim: o que vem depois (outra foto, um vídeo) fica de fora
            partes.append(marcador[0])
            break
        if codigo in (0x01, 0xD8):  # sem conteúdo
            posicao = marcador.end()
            continue
        posicao = marcador.end() + max(2, int.from_bytes(dados[marcador.end() :][:2]))
        corpo = dados[marcador.end() + 2 : posicao]
        if codigo == 0xDA:  # os dados comprimidos vão até o próximo marcador
            proximo = _MARCADOR_JPEG.search(dados, posicao)
            posicao = proximo.start() if proximo else len(dados)
        if codigo == 0xE0:
            if corpo.startswith(b"JFIF\0") and len(corpo) >= 12:
                # Sem a miniatura que o JFIF pode carregar.
                partes.append(b"\xff\xe0\x00\x10" + corpo[:12] + b"\0\0")
        elif (
            0xC0 <= codigo <= 0xDF  # tabelas, quadros e os dados
            or (codigo == 0xE2 and corpo.startswith(b"ICC_PROFILE\0"))  # perfil de cor
            or (codigo == 0xEE and corpo.startswith(b"Adobe"))  # como ler as cores
        ):
            partes.append(dados[marcador.start() : posicao])
    return b"".join(partes)


def _png(dados: bytes) -> bytes:
    partes = [dados[:8]]
    posicao = 8
    while posicao + 8 <= len(dados):
        tipo = dados[posicao + 4 : posicao + 8]
        fim = posicao + 12 + int.from_bytes(dados[posicao : posicao + 4])
        if tipo in _BLOCOS_PNG:
            partes.append(dados[posicao:fim])
        if tipo == b"IEND":
            break
        posicao = fim
    return b"".join(partes)


def _blocos_webp(dados: bytes, ficam: frozenset[bytes]) -> bytes:
    partes = []
    posicao = 0
    while posicao + 8 <= len(dados):
        tipo = dados[posicao : posicao + 4]
        tamanho = int.from_bytes(dados[posicao + 4 : posicao + 8], "little")
        corpo = dados[posicao + 8 : posicao + 8 + tamanho]
        posicao += 8 + tamanho + tamanho % 2
        if tipo not in ficam:
            continue
        if tipo == b"VP8X" and corpo:
            # Desmarca os avisos de "há EXIF" e "há XMP".
            corpo = bytes([corpo[0] & ~0x0C]) + corpo[1:]
        elif tipo == b"ANMF":  # quadro de animação: cabeçalho e blocos próprios
            corpo = corpo[:16] + _blocos_webp(corpo[16:], _QUADRO_WEBP)
        tamanho_novo = len(corpo).to_bytes(4, "little")
        partes.append(tipo + tamanho_novo + corpo + b"\0" * (len(corpo) % 2))
    return b"".join(partes)


def _webp(dados: bytes) -> bytes:
    fim = 8 + int.from_bytes(dados[4:8], "little")
    conteudo = b"WEBP" + _blocos_webp(dados[12:fim], _BLOCOS_WEBP)
    return b"RIFF" + len(conteudo).to_bytes(4, "little") + conteudo


_POR_FORMATO = {"JPEG": _jpeg, "MPO": _jpeg, "PNG": _png, "WEBP": _webp}


def sem_metadados(dados: bytes, formato: str) -> bytes:
    """`formato` é o que o Pillow reconheceu ao abrir `dados`."""
    return _POR_FORMATO[formato](dados)
