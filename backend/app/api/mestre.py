"""Ferramentas do mestre: sala, telão, jogadores, aventura e backup."""

import asyncio
import os
import tempfile
from datetime import datetime
from pathlib import Path
from typing import Annotated
from urllib.parse import urlencode

from fastapi import APIRouter, HTTPException, Query, Request
from fastapi.responses import FileResponse
from sqlalchemy import delete, select
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.ext.asyncio import AsyncSession
from starlette.background import BackgroundTask

from app.api.deps import AcervoDoJogo, Banco, Configuracao, Mestre
from app.db.escrita import escrita
from app.models import AcessoDB, ImagemDB, JogadorDB, PersonagemDB
from app.schemas.api import Jogador, LinkTelao, NovoPin, Papel, ResumoBackup, SalaDeJogo
from app.schemas.aventura import Aventura
from app.servicos import backup
from app.servicos import imagens as arquivos
from app.servicos.acervo import aventura_em_vigor
from app.servicos.rede import endereco_do_site
from app.servicos.remocao import remover_ficha, remover_imagem
from app.servicos.seguranca import hash_segredo, hash_token, novo_token
from app.servicos.visao import sala_de_jogo

router = APIRouter(prefix="/api/mestre", tags=["mestre"])


@router.get("/aventura")
async def aventura(quem: Mestre, db: Banco, acervo: AcervoDoJogo) -> Aventura:
    atual = await aventura_em_vigor(db, acervo)
    if atual is None:
        raise HTTPException(404, "Não há aventura em content/.")
    return atual


@router.get("/sala-de-jogo")
async def sala(quem: Mestre, db: Banco, config: Configuracao) -> SalaDeJogo:
    codigo = (await sala_de_jogo(db)).codigo
    url = f"{endereco_do_site(config)}/entrar?{urlencode({'codigo': codigo})}"
    return SalaDeJogo(codigo=codigo, url_jogadores=url)


@router.post("/telao-link")
async def link_do_telao(quem: Mestre, db: Banco, config: Configuracao) -> LinkTelao:
    """Gera um link novo; o anterior e os telões abertos com ele param de valer."""
    chave = novo_token()
    async with escrita(db):
        atual = await sala_de_jogo(db)
        atual.chave_telao_hash = hash_token(chave)
        await db.execute(delete(AcessoDB).where(AcessoDB.papel == Papel.TELAO.value))
        await db.commit()
    url = f"{endereco_do_site(config)}/telao?{urlencode({'chave': chave})}"
    return LinkTelao(url=url, chave=chave)


@router.get("/jogadores")
async def jogadores(quem: Mestre, db: Banco) -> list[Jogador]:
    fichas = dict((await db.execute(select(PersonagemDB.jogador_id, PersonagemDB.id))).all())
    linhas = await db.scalars(select(JogadorDB).order_by(JogadorDB.criado_em, JogadorDB.id))
    return [
        Jogador(id=j.id, nome=j.nome, personagem_id=fichas.get(j.id), criado_em=j.criado_em)
        for j in linhas
    ]


async def _jogador(db: AsyncSession, id_: str) -> JogadorDB:
    jogador = await db.get(JogadorDB, id_)
    if jogador is None:
        raise HTTPException(404, "Jogador não encontrado.")
    return jogador


@router.put("/jogadores/{jogador_id}/pin", status_code=204)
async def redefinir_pin(
    jogador_id: str, corpo: NovoPin, quem: Mestre, request: Request, db: Banco
) -> None:
    """Os aparelhos do jogador saem, e um bloqueio por PIN errado é desfeito."""
    pin_hash = await asyncio.to_thread(hash_segredo, corpo.pin)
    async with escrita(db):
        jogador = await _jogador(db, jogador_id)
        jogador.pin_hash = pin_hash
        await db.execute(delete(AcessoDB).where(AcessoDB.jogador_id == jogador_id))
        await db.commit()
    request.app.state.limitador.liberar(f"pin:{jogador.nome_chave}")


@router.delete("/jogadores/{jogador_id}", status_code=204)
async def remover_jogador(
    jogador_id: str,
    quem: Mestre,
    request: Request,
    db: Banco,
    config: Configuracao,
    apagar_ficha: Annotated[bool, Query(alias="apagarFicha")] = False,
) -> None:
    """Desconecta os aparelhos e libera a vaga. Com ficha, só com `apagarFicha=true`."""
    async with escrita(db):
        jogador = await _jogador(db, jogador_id)
        ficha = await db.scalar(select(PersonagemDB).where(PersonagemDB.jogador_id == jogador_id))
        if ficha and not apagar_ficha:
            raise HTTPException(
                409,
                f"{jogador.nome} tem uma ficha. Para remover o jogador e apagar a ficha e o "
                "retrato, confirme com apagarFicha=true.",
            )
        sobras = []
        if ficha and (retrato := await remover_ficha(db, ficha)):
            sobras.append(retrato)
        # Retratos antigos dele, que o mestre tenha substituído por outra imagem.
        enviadas = select(ImagemDB).where(ImagemDB.enviado_por == jogador_id)
        for imagem in list(await db.scalars(enviadas)):
            await remover_imagem(db, imagem)
            sobras.append(imagem.arquivo)
        await db.execute(delete(AcessoDB).where(AcessoDB.jogador_id == jogador_id))
        await db.delete(jogador)
        await db.commit()
    for arquivo in sobras:
        arquivos.apagar(config.data_dir / "uploads", arquivo)
    request.app.state.limitador.liberar(f"pin:{jogador.nome_chave}")


def _temporario() -> Path:
    descritor, caminho = tempfile.mkstemp(suffix=".zip")
    os.close(descritor)
    return Path(caminho)


@router.get("/backup", response_class=FileResponse)
async def exportar(quem: Mestre, db: Banco, config: Configuracao) -> FileResponse:
    destino = _temporario()
    # Sob a trava, as tabelas e as imagens saem do mesmo instante.
    async with escrita(db):
        manifesto, dados = await backup.ler_banco(db)
        await asyncio.to_thread(
            backup.escrever_zip, destino, manifesto, dados, config.data_dir / "uploads"
        )
    return FileResponse(
        destino,
        media_type="application/zip",
        filename=f"cripta-backup-{datetime.now():%Y%m%d-%H%M}.zip",
        background=BackgroundTask(destino.unlink, missing_ok=True),
    )


async def _receber(request: Request, destino: Path) -> None:
    total = 0
    with destino.open("wb") as arquivo:
        async for pedaco in request.stream():
            total += len(pedaco)
            if total > backup.MAXIMO_TOTAL:
                raise HTTPException(413, "Backup grande demais.")
            await asyncio.to_thread(arquivo.write, pedaco)


@router.post(
    "/backup",
    openapi_extra={
        "requestBody": {
            "required": True,
            "content": {"application/zip": {"schema": {"type": "string", "format": "binary"}}},
        }
    },
)
async def restaurar(
    quem: Mestre, request: Request, db: Banco, config: Configuracao
) -> ResumoBackup:
    """O corpo do pedido é o próprio arquivo ZIP. Substitui tudo o que há no servidor."""
    uploads = config.data_dir / "uploads"
    recebido = _temporario()
    try:
        await _receber(request, recebido)
        manifesto, dados, nomes = await asyncio.to_thread(backup.abrir_zip, recebido)
        async with escrita(db):
            registros = await backup.restaurar_banco(db, manifesto, dados)
            # Só nomes gerados pelo app, e presentes no ZIP, podem ir para o banco.
            imagens = list(await db.scalars(select(ImagemDB.arquivo)))
            if any(nome not in nomes for nome in imagens):
                raise backup.BackupInvalido("Faltam arquivos de imagem no backup.")
            await asyncio.to_thread(backup.extrair, recebido, nomes, uploads)
            await db.commit()
            await asyncio.to_thread(backup.limpar_uploads, uploads, nomes)
    except backup.BackupInvalido as erro:
        raise HTTPException(422, str(erro)) from erro
    except (
        SQLAlchemyError,
        ValueError,
        TypeError,
        KeyError,
        AttributeError,
        OverflowError,
        RecursionError,
    ) as erro:
        raise HTTPException(422, "Os dados do backup estão inconsistentes.") from erro
    finally:
        recebido.unlink(missing_ok=True)
    return backup.resumo(registros, nomes)
