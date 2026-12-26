"""Backup em um arquivo ZIP: as tabelas em JSON e as imagens.

O JSON não depende do banco, então um backup do SQLite entra num PostgreSQL. Os tokens de
acesso ficam de fora. A senha do mestre não está no banco.

Um arquivo de imagem que sumiu do disco não impede o backup: a imagem continua registrada,
e quem exporta e quem restaura ficam sabendo qual foi.
"""

import json
import re
import zipfile
from collections.abc import Iterable, Mapping
from datetime import UTC, datetime
from pathlib import Path

from sqlalchemy import column, delete, insert, or_, select, table
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.base import Base
from app.db.tipos import DataHoraUTC
from app.models import AcessoDB, ImagemDB
from app.schemas.api import ImagemSemArquivo, Papel, ResumoBackup
from app.servicos.imagens import MAXIMO_BYTES, Versao, nome_da_versao

FORMATO = 1
MAXIMO_DADOS = 50 * 1024 * 1024
MAXIMO_TOTAL = 2 * 1024 * 1024 * 1024
NOME_DE_UPLOAD = re.compile(r"uploads/([0-9a-f]{32}(-miniatura|-otimizada)?\.(webp|png|jpg))")
# O que pode estar em `imagens.arquivo`.
NOME_DE_ARQUIVO = re.compile(r"[0-9a-f]{32}\.(webp|png|jpg)")
# Backup de (revisão antiga, revisão atual) que ainda entra: a diferença é só de colunas
# novas, e aqui está o valor de cada uma para quem ainda não as tinha.
# A revisão antiga é a que o arquivo disser: pode ser qualquer valor do JSON.
COLUNAS_NOVAS: dict[tuple[object, str], dict[str, dict]] = {
    ("0004", "0005"): {
        "sessoes": {"destaque_telao": None, "destaque_celulares": None, "areas_mapa": {}}
    }
}


class BackupInvalido(ValueError):
    pass


def _tabelas() -> list:
    """Na ordem em que as chaves estrangeiras permitem inserir."""
    return [t for t in Base.metadata.sorted_tables if t.name != AcessoDB.__tablename__]


async def _revisao(db: AsyncSession) -> str:
    return await db.scalar(select(table("alembic_version", column("version_num"))))


async def ler_banco(db: AsyncSession) -> tuple[dict, dict[str, list[dict]]]:
    manifesto = {
        "formato": FORMATO,
        "revisao": await _revisao(db),
        "criadoEm": datetime.now(UTC).isoformat(),
    }
    dados = {}
    for tabela in _tabelas():
        ordem = list(tabela.primary_key.columns)
        linhas = (await db.execute(select(tabela).order_by(*ordem))).mappings()
        dados[tabela.name] = [
            {k: v.isoformat() if isinstance(v, datetime) else v for k, v in linha.items()}
            for linha in linhas
        ]
    return manifesto, dados


def sem_arquivo(uploads: Path, imagens: Iterable[Mapping]) -> list[ImagemSemArquivo]:
    """As imagens com alguma das versões fora do disco."""
    return [
        ImagemSemArquivo(id=i["id"], titulo=i["titulo"])
        for i in imagens
        if not all((uploads / nome_da_versao(i["arquivo"], v)).is_file() for v in Versao)
    ]


def escrever_zip(
    destino: Path, manifesto: dict, dados: dict, uploads: Path
) -> list[ImagemSemArquivo]:
    """Devolve as imagens que foram sem arquivo. Recusa o que não poderia ser restaurado."""
    with zipfile.ZipFile(destino, "w", zipfile.ZIP_DEFLATED) as zip_:
        zip_.writestr("manifest.json", json.dumps(manifesto))
        zip_.writestr("dados.json", json.dumps(dados, ensure_ascii=False))
        for imagem in dados[ImagemDB.__tablename__]:
            for versao in Versao:
                nome = nome_da_versao(imagem["arquivo"], versao)
                if (uploads / nome).is_file():
                    # Imagens já são comprimidas.
                    zip_.write(uploads / nome, f"uploads/{nome}", zipfile.ZIP_STORED)
        tamanho_dos_dados = zip_.getinfo("dados.json").file_size
        total = sum(info.file_size for info in zip_.infolist())
    # Os mesmos limites de `abrir_zip` e do envio: melhor falhar agora do que na restauração.
    if tamanho_dos_dados > MAXIMO_DADOS or max(total, destino.stat().st_size) > MAXIMO_TOTAL:
        raise BackupInvalido(
            "O backup passaria do tamanho que pode ser restaurado (2 GB, com até 50 MB de "
            "dados). Apague imagens que não usa."
        )
    return sem_arquivo(uploads, dados[ImagemDB.__tablename__])


def abrir_zip(caminho: Path) -> tuple[dict, dict, list[str]]:
    """Confere o arquivo inteiro antes de mexer em qualquer coisa."""
    try:
        with zipfile.ZipFile(caminho) as zip_:
            total = 0
            arquivos = []
            for info in zip_.infolist():
                total += info.file_size
                if casou := NOME_DE_UPLOAD.fullmatch(info.filename):
                    if info.file_size > MAXIMO_BYTES:
                        raise BackupInvalido("Há uma imagem grande demais no backup.")
                    arquivos.append(casou.group(1))
                elif info.filename not in ("manifest.json", "dados.json"):
                    raise BackupInvalido(f"Arquivo inesperado no backup: {info.filename}")
                elif info.file_size > MAXIMO_DADOS:
                    raise BackupInvalido("Os dados do backup são grandes demais.")
            if total > MAXIMO_TOTAL or zip_.testzip() is not None:
                raise BackupInvalido("Backup grande demais ou corrompido.")
            manifesto = json.loads(zip_.read("manifest.json"))
            dados = json.loads(zip_.read("dados.json"))
    except BackupInvalido:
        raise
    except Exception as erro:
        # Arquivo de fora: além de BadZipFile, escapam zlib.error, compressão desconhecida,
        # entrada cifrada e JSON fundo demais.
        raise BackupInvalido("O arquivo está corrompido ou não é um backup deste app.") from erro
    return manifesto, dados, arquivos


def extrair(caminho: Path, arquivos: list[str], uploads: Path) -> None:
    uploads.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(caminho) as zip_:
        for nome in arquivos:
            (uploads / nome).write_bytes(zip_.read(f"uploads/{nome}"))


async def restaurar_banco(db: AsyncSession, manifesto: dict, dados: dict) -> int:
    """Troca o conteúdo de todas as tabelas, sem `commit` (quem chama decide)."""
    if not isinstance(manifesto, dict) or manifesto.get("formato") != FORMATO:
        raise BackupInvalido("Formato de backup desconhecido.")
    de, para = manifesto.get("revisao"), await _revisao(db)
    novas = COLUNAS_NOVAS.get((de, para), {})
    if de != para and not novas:
        raise BackupInvalido(
            f"Backup de outra versão do banco ({de}); este app usa a {para} e não sabe trazê-lo. "
            "Se o backup veio de um app mais novo, atualize este."
        )
    tabelas = _tabelas()
    if not isinstance(dados, dict) or set(dados) != {t.name for t in tabelas}:
        raise BackupInvalido("O backup não traz as tabelas esperadas.")
    # O mestre que está restaurando continua conectado; os outros entram de novo.
    await db.execute(
        delete(AcessoDB).where(
            or_(AcessoDB.jogador_id.is_not(None), AcessoDB.papel != Papel.MESTRE.value)
        )
    )
    for tabela in reversed(tabelas):
        await db.execute(delete(tabela))
    registros = 0
    for tabela in tabelas:
        datas = [c.name for c in tabela.columns if isinstance(c.type, DataHoraUTC)]
        linhas = []
        for linha in dados[tabela.name]:
            linha = novas.get(tabela.name, {}) | linha
            if set(linha) != set(tabela.columns.keys()):
                raise BackupInvalido(f"Colunas inesperadas em {tabela.name}.")
            linha = linha | {c: datetime.fromisoformat(linha[c]) for c in datas if linha[c]}
            if tabela.name == "eventos":
                # O banco numera de novo (no PostgreSQL a sequência precisa avançar).
                del linha["id"]
            linhas.append(linha)
        if linhas:
            await db.execute(insert(tabela), linhas)
        registros += len(linhas)
    return registros


def resumo(registros: int, arquivos: list[str], faltam: list[ImagemSemArquivo]) -> ResumoBackup:
    return ResumoBackup(registros=registros, arquivos=len(arquivos), imagens_sem_arquivo=faltam)
