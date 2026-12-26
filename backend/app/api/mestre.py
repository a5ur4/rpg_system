"""Ferramentas do mestre: sala, telão, jogadores, aventura e backup."""

import asyncio
import logging
import os
import tempfile
from datetime import datetime
from pathlib import Path
from typing import Annotated
from urllib.parse import quote, urlencode

from fastapi import APIRouter, HTTPException, Query, Request
from fastapi.responses import FileResponse
from pydantic import TypeAdapter
from sqlalchemy import delete, select
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.ext.asyncio import AsyncSession
from starlette.background import BackgroundTask

from app.api.deps import AcervoDoJogo, Banco, Configuracao, Mestre, MestreOuTelao
from app.api.portao import encerrar_de_fora
from app.config import Config
from app.db.escrita import escrita
from app.models import AcessoDB, AssociacaoDB, ImagemDB, JogadorDB, PersonagemDB
from app.schemas.api import (
    AcessoExterno,
    Associacao,
    Identidade,
    Jogador,
    JogadorDeCasa,
    LinkTelao,
    MaterialImpresso,
    NovoPin,
    Papel,
    ResumoBackup,
    Roteiro,
    SalaDeJogo,
    SituacaoDaFicha,
    TipoAlvo,
)
from app.schemas.aventura import Aventura
from app.schemas.base import Id
from app.schemas.imagem import Imagem
from app.schemas.sessao import Destaque, SessaoTelao
from app.servicos import backup, externo, impressos
from app.servicos import imagens as arquivos
from app.servicos.acervo import aventura_em_vigor, criaturas
from app.servicos.nomes import arrumar_nomes
from app.servicos.recalculo import recalcular_fichas
from app.servicos.rede import endereco_do_site
from app.servicos.remocao import remover_ficha, remover_imagem
from app.servicos.seguranca import hash_segredo, hash_token, novo_token
from app.servicos.visao import destaque_dos_celulares, sala_de_jogo, sessao_publica
from app.servicos.zerar import zerar_sessao

router = APIRouter(prefix="/api/mestre", tags=["mestre"])
telao = APIRouter(prefix="/api/telao", tags=["telão"])

SEM_ARQUIVO = "X-Imagens-Sem-Arquivo"
"""Cabeçalho do backup: ids das imagens que foram sem arquivo, separados por vírgula."""
ID = TypeAdapter(Id)

log = logging.getLogger(__name__)


@router.post("/zerar", status_code=204)
async def zerar(quem: Mestre, db: Banco, acervo: AcervoDoJogo) -> None:
    """A mesa volta ao começo (`app.servicos.zerar`). Jogadores, fichas e imagens ficam."""
    async with escrita(db):
        await zerar_sessao(db, acervo)
        await db.commit()


@router.get("/aventura")
async def aventura(quem: Mestre, db: Banco, acervo: AcervoDoJogo) -> Aventura:
    atual = await aventura_em_vigor(db, acervo)
    if atual is None:
        raise HTTPException(404, "Não há aventura em content/.")
    return atual


async def _entrada(db: AsyncSession, config: Config) -> SalaDeJogo:
    codigo = (await sala_de_jogo(db)).codigo
    assert codigo is not None  # `sala_de_jogo` cria o que faltar
    url = f"{endereco_do_site(config)}/entrar?{urlencode({'codigo': codigo})}"
    return SalaDeJogo(codigo=codigo, url_jogadores=url)


@router.get("/sala-de-jogo")
async def sala(quem: Mestre, db: Banco, config: Configuracao) -> SalaDeJogo:
    return await _entrada(db, config)


@telao.get("/entrada")
async def entrada(quem: MestreOuTelao, db: Banco, config: Configuracao) -> SalaDeJogo:
    """Código e endereço da tela de espera (o QR code)."""
    return await _entrada(db, config)


@router.get("/telao")
async def previa_do_telao(quem: Mestre, db: Banco, acervo: AcervoDoJogo) -> SessaoTelao:
    """O que o telão recebe agora, para a prévia do painel."""
    visao = await sessao_publica(db, acervo, Identidade(papel=Papel.TELAO))
    assert isinstance(visao, SessaoTelao)  # o papel pedido é o do telão
    return visao


@router.get("/celulares")
async def previa_dos_celulares(quem: Mestre, db: Banco, acervo: AcervoDoJogo) -> Destaque | None:
    """O cartão aberto nos celulares, como os jogadores o recebem."""
    return await destaque_dos_celulares(db, acervo)


@router.get("/roteiro")
async def roteiro(quem: Mestre, config: Configuracao) -> Roteiro:
    """O roteiro do mestre (`docs/aventura.md`), com os finais, falas e cartas."""
    caminho = config.content_dir.parent / "docs" / "aventura.md"
    if not caminho.is_file():
        raise HTTPException(404, "O roteiro (docs/aventura.md) não está neste computador.")
    return Roteiro(texto=caminho.read_text(encoding="utf-8"))


@router.get("/impressos")
async def material_impresso(
    quem: Mestre, db: Banco, acervo: AcervoDoJogo, config: Configuracao
) -> MaterialImpresso:
    """Mapas, cartas, sussurros e regras rápidas para imprimir."""
    monstros = await criaturas(db, acervo, TipoAlvo.MONSTRO)
    return impressos.material(config.content_dir, monstros)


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


def _liberar(request: Request, jogador: JogadorDB) -> None:
    """Desfaz o bloqueio por PIN errado, no Wi-Fi e pelo link externo."""
    for chave in (f"pin:{jogador.nome_chave}", f"fora-nome:{jogador.nome_chave}"):
        request.app.state.limitador.liberar(chave)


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
    _liberar(request, jogador)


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
    _liberar(request, jogador)


async def _fichas_de_casa(db: AsyncSession, data_dir: Path) -> list[JogadorDeCasa]:
    """Quem terminou a ficha e quem falta, entre os jogadores que estão na mesa."""
    ultimas = externo.ultimas_entradas(data_dir)
    consulta = (
        select(JogadorDB.id, JogadorDB.nome, PersonagemDB.finalizado, PersonagemDB.escolhas)
        .outerjoin(PersonagemDB, PersonagemDB.jogador_id == JogadorDB.id)
        .order_by(JogadorDB.nome_chave)
    )
    jogadores = []
    for id_, nome, finalizado, escolhas in await db.execute(consulta):
        heroi = escolhas.get("nome") if isinstance(escolhas, dict) else None
        if finalizado is None:
            ficha = SituacaoDaFicha.SEM_FICHA
        else:
            ficha = SituacaoDaFicha.PRONTA if finalizado else SituacaoDaFicha.RASCUNHO
        jogadores.append(
            JogadorDeCasa(
                nome=nome,
                ficha=ficha,
                heroi=(heroi.strip() or None) if isinstance(heroi, str) else None,
                ultima_entrada=ultimas.get(id_),
            )
        )
    return jogadores


@router.get("/externo")
async def acesso_externo(quem: Mestre, db: Banco, config: Configuracao) -> AcessoExterno:
    """Se o link para montar a ficha de casa está valendo, e quem já terminou a ficha."""
    convite = externo.ler_convite(config.data_dir)
    if convite is None:
        return AcessoExterno()
    return AcessoExterno(
        ligado=convite.ativo,
        expira_em=convite.expira_em,
        endereco=convite.origem,
        encerrado=convite.encerrado,
        jogadores=await _fichas_de_casa(db, config.data_dir),
    )


@router.delete("/externo", status_code=204)
async def encerrar_acesso_externo(quem: Mestre, request: Request) -> None:
    """O link para de valer na hora, e quem está por ele é desconectado. Para tirar o
    endereço da internet, ainda é preciso `scripts/acesso-externo.sh desligar`."""
    await encerrar_de_fora(request.app, "mestre")


def _temporario() -> Path:
    descritor, caminho = tempfile.mkstemp(suffix=".zip")
    os.close(descritor)
    return Path(caminho)


@router.get("/backup", response_class=FileResponse)
async def exportar(quem: Mestre, db: Banco, config: Configuracao) -> FileResponse:
    destino = _temporario()
    try:
        # Sob a trava, as tabelas e as imagens saem do mesmo instante.
        async with escrita(db):
            manifesto, dados = await backup.ler_banco(db)
            faltam = await asyncio.to_thread(
                backup.escrever_zip, destino, manifesto, dados, config.data_dir / "uploads"
            )
    except BaseException as erro:
        destino.unlink(missing_ok=True)
        if isinstance(erro, backup.BackupInvalido):
            raise HTTPException(413, str(erro)) from erro
        raise
    cabecalhos = {}
    if faltam:
        cabecalhos[SEM_ARQUIVO] = ",".join(quote(i.id) for i in faltam)
        log.warning("Backup sem o arquivo de: %s", cabecalhos[SEM_ARQUIVO])
    return FileResponse(
        destino,
        media_type="application/zip",
        filename=f"cripta-backup-{datetime.now():%Y%m%d-%H%M}.zip",
        headers=cabecalhos,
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
    quem: Mestre, request: Request, db: Banco, config: Configuracao, acervo: AcervoDoJogo
) -> ResumoBackup:
    """O corpo do pedido é o próprio arquivo ZIP. Substitui tudo o que há no servidor."""
    uploads = config.data_dir / "uploads"
    recebido = _temporario()
    try:
        await _receber(request, recebido)
        manifesto, dados, nomes = await asyncio.to_thread(backup.abrir_zip, recebido)
        async with escrita(db):
            antigos = set(await db.scalars(select(ImagemDB.arquivo)))
            registros = await backup.restaurar_banco(db, manifesto, dados)
            await arrumar_nomes(db)
            imagens = (await db.execute(select(ImagemDB.__table__))).mappings().all()
            # O nome vira caminho em disco: só os que o app gera podem ir para o banco.
            if not all(backup.NOME_DE_ARQUIVO.fullmatch(i["arquivo"]) for i in imagens):
                raise backup.BackupInvalido("Há um nome de arquivo de imagem inválido no backup.")
            # Um tipo, título ou alvo inválido entraria no banco e derrubaria a lista de imagens.
            for i in imagens:
                Imagem.model_validate({campo: i[campo] for campo in Imagem.model_fields})
                # É o id que jogador e telão recebem: inválido, a imagem sumiria das telas deles.
                if i["id_publico"] is not None:
                    ID.validate_python(i["id_publico"])
            for a in (await db.execute(select(AssociacaoDB.__table__))).mappings():
                Associacao(alvo_tipo=a["alvo_tipo"], alvo_id=a["alvo_id"])
            novos = [nome for nome in nomes if not (uploads / nome).exists()]
            try:
                await asyncio.to_thread(backup.extrair, recebido, nomes, uploads)
                await db.commit()
            except BaseException:
                for nome in novos:
                    (uploads / nome).unlink(missing_ok=True)
                raise
            # Sai só o que era de imagem que deixou de existir. Um envio em andamento grava
            # os arquivos antes do registro: apagar "o que não está no ZIP" os levaria junto.
            for arquivo in antigos - {i["arquivo"] for i in imagens}:
                arquivos.apagar(uploads, arquivo)
            faltam = await asyncio.to_thread(backup.sem_arquivo, uploads, imagens)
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
    # O backup pode trazer textos calculados com regras antigas.
    await recalcular_fichas(db, acervo)
    return backup.resumo(registros, nomes, faltam)
