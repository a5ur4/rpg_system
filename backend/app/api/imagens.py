"""Imagens: envio, troca, exclusão, revelação, associação e entrega dos arquivos."""

import asyncio
import secrets
from typing import Annotated

from fastapi import APIRouter, Depends, File, Form, HTTPException, Query, Request, UploadFile
from fastapi.responses import FileResponse, Response
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import (
    AcervoDoJogo,
    Banco,
    Configuracao,
    Mestre,
    Qualquer,
    quem_abre_arquivo,
)
from app.api.portao import Fora
from app.db.escrita import escrita
from app.models import AssociacaoDB, CriaturaDB, ImagemDB, PersonagemDB
from app.schemas.api import (
    Associacao,
    Identidade,
    ImagemEsperada,
    ImagemMestre,
    MudancaImagem,
    Papel,
    Revelacao,
    TipoAlvo,
)
from app.schemas.base import Id
from app.schemas.imagem import ImagemPublica, TipoImagem, TituloImagem
from app.servicos import imagens as arquivos
from app.servicos.acervo import Acervo
from app.servicos.impressos import MAPA_DOS_JOGADORES, MAPA_ID
from app.servicos.remocao import cobrir_mapa, fechar_cartao_da_imagem, remover_imagem
from app.servicos.visao import (
    areas_do_mapa,
    endereco_da_imagem,
    ids_visiveis,
    imagens_publicas,
    imagens_reveladas,
    sala_de_jogo,
)

router = APIRouter(prefix="/api/imagens", tags=["imagens"])


async def receber_arquivo(request: Request, envio: UploadFile) -> str:
    """Valida e grava fora do laço assíncrono; devolve o nome gerado."""
    dados = await envio.read(arquivos.MAXIMO_BYTES + 1)
    if len(dados) > arquivos.MAXIMO_BYTES:
        raise HTTPException(413, "A imagem passa de 15 MB.")
    pasta = request.app.state.config.data_dir / "uploads"
    # Poucas por vez: cada imagem descompactada ocupa bastante memória.
    async with request.app.state.processando:
        try:
            return await asyncio.to_thread(arquivos.gravar, pasta, dados)
        except arquivos.ImagemInvalida as erro:
            raise HTTPException(422, str(erro)) from erro


async def _buscar(db: AsyncSession, id_: str) -> ImagemDB:
    linha = await db.get(ImagemDB, id_)
    if linha is None:
        raise HTTPException(404, "Imagem não encontrada.")
    return linha


async def _visoes_do_mestre(db: AsyncSession, linhas: list[ImagemDB]) -> list[ImagemMestre]:
    reveladas = set(imagens_reveladas(await sala_de_jogo(db)))
    ligacoes: dict[str, list[Associacao]] = {}
    for a in await db.scalars(select(AssociacaoDB)):
        ligacoes.setdefault(a.imagem_id, []).append(
            Associacao(alvo_tipo=TipoAlvo(a.alvo_tipo), alvo_id=a.alvo_id)
        )
    retratos = select(PersonagemDB.id, PersonagemDB.retrato_imagem_id)
    for personagem, imagem_id in await db.execute(retratos):
        if imagem_id:
            ligacoes.setdefault(imagem_id, []).append(
                Associacao(alvo_tipo=TipoAlvo.PERSONAGEM, alvo_id=personagem)
            )
    return [
        ImagemMestre(
            id=linha.id,
            tipo=TipoImagem(linha.tipo),
            arquivo=linha.arquivo,
            titulo=linha.titulo,
            url=endereco_da_imagem(linha),
            url_miniatura=endereco_da_imagem(linha, arquivos.Versao.MINIATURA),
            revelada=linha.id in reveladas,
            associacoes=ligacoes.get(linha.id, []),
        )
        for linha in linhas
    ]


async def _visao(db: AsyncSession, linha: ImagemDB) -> ImagemMestre:
    return (await _visoes_do_mestre(db, [linha]))[0]


@router.get("")
async def listar(quem: Mestre, db: Banco) -> list[ImagemMestre]:
    linhas = await db.scalars(select(ImagemDB).order_by(ImagemDB.criado_em, ImagemDB.id))
    return await _visoes_do_mestre(db, list(linhas))


@router.get("/visiveis")
async def visiveis(quem: Qualquer, db: Banco, acervo: AcervoDoJogo) -> list[ImagemPublica]:
    """O que jogador e telão podem abrir agora."""
    return list((await imagens_publicas(db, acervo)).values())


@router.get("/esperadas")
async def esperadas(quem: Mestre, db: Banco, acervo: AcervoDoJogo) -> list[ImagemEsperada]:
    enviadas = set(await db.scalars(select(ImagemDB.id)))
    return [
        ImagemEsperada(id=i.id, tipo=i.tipo, titulo=i.titulo, enviada=i.id in enviadas)
        for i in acervo.imagens_esperadas.values()
    ]


@router.post("", status_code=201)
async def enviar(
    quem: Mestre,
    request: Request,
    db: Banco,
    acervo: AcervoDoJogo,
    arquivo: Annotated[UploadFile, File()],
    tipo: Annotated[TipoImagem, Form()],
    titulo: Annotated[TituloImagem, Form()],
    id: Annotated[Id | None, Form()] = None,
) -> ImagemMestre:
    """`id` só para ocupar o lugar de uma imagem esperada pela aventura."""
    if id is not None:
        if id not in acervo.imagens_esperadas:
            raise HTTPException(422, "A aventura não espera uma imagem com esse id.")
        if await db.get(ImagemDB, id):
            raise HTTPException(409, "Essa imagem já foi enviada: troque o arquivo dela.")
    nome = await receber_arquivo(request, arquivo)
    return await _registrar(db, request, nome, tipo, titulo, id)


@router.post("/mapa-do-app", status_code=201)
async def usar_mapa_do_app(
    quem: Mestre, request: Request, db: Banco, acervo: AcervoDoJogo, config: Configuracao
) -> ImagemMestre:
    """O mapa dos jogadores que vem com o app (sem segredos) vira a imagem de mapa do telão."""
    esperada = acervo.imagens_esperadas.get(MAPA_ID)
    caminho = config.content_dir / MAPA_DOS_JOGADORES
    if esperada is None or not caminho.is_file():
        raise HTTPException(404, "O mapa do app não está neste computador.")
    if await db.get(ImagemDB, MAPA_ID):
        raise HTTPException(409, "O mapa da cripta já foi enviado.")
    async with request.app.state.processando:
        nome = await asyncio.to_thread(
            arquivos.gravar, config.data_dir / "uploads", caminho.read_bytes()
        )
    return await _registrar(db, request, nome, esperada.tipo, esperada.titulo, MAPA_ID)


async def _registrar(
    db: AsyncSession,
    request: Request,
    nome: str,
    tipo: TipoImagem,
    titulo: str,
    id_: str | None,
) -> ImagemMestre:
    """Cria o registro de um arquivo já gravado; se não der, apaga o arquivo."""
    esperada = id_ is not None
    id_ = id_ or f"img-{secrets.token_hex(8)}"
    linha = ImagemDB(id=id_, tipo=tipo, arquivo=nome, titulo=titulo)
    # O id de uma imagem esperada conta o que ela é: jogador e telão recebem outro.
    if esperada:
        linha.id_publico = f"img-{secrets.token_hex(8)}"
    try:
        async with escrita(db):
            db.add(linha)
            await db.commit()
    except BaseException as erro:
        arquivos.apagar(request.app.state.config.data_dir / "uploads", nome)
        if isinstance(erro, IntegrityError):
            raise HTTPException(409, "Essa imagem já foi enviada.") from erro
        raise
    return await _visao(db, linha)


@router.get("/{imagem_id}/arquivo", response_class=FileResponse)
async def abrir(
    request: Request,
    imagem_id: str,
    db: Banco,
    acervo: AcervoDoJogo,
    config: Configuracao,
    identidades: Annotated[list[Identidade], Depends(quem_abre_arquivo)],
    fora: Fora,
    versao: arquivos.Versao = arquivos.Versao.OTIMIZADA,
) -> Response:
    mestre = any(quem.papel == Papel.MESTRE for quem in identidades)
    # Jogador e telão usam o id público; o interno também vale (retrato da própria ficha).
    linha = await db.get(ImagemDB, imagem_id) or await db.scalar(
        select(ImagemDB).where(ImagemDB.id_publico == imagem_id)
    )
    # Por fora, só o que o próprio jogador enviou.
    if fora and linha and linha.enviado_por not in {quem.jogador_id for quem in identidades}:
        linha = None
    # Imagem escondida responde como se não existisse.
    if linha is None or not (mestre or linha.id in await ids_visiveis(db, acervo)):
        raise HTTPException(404, "Imagem não encontrada.")
    if versao == arquivos.Versao.ORIGINAL and not mestre:
        raise HTTPException(403, "O arquivo original é só do mestre.")
    caminho = config.data_dir / "uploads" / arquivos.nome_da_versao(linha.arquivo, versao)
    if not caminho.is_file():
        raise HTTPException(404, "Arquivo da imagem não encontrado.")
    cabecalhos = {"Cache-Control": "private, no-cache", "X-Content-Type-Options": "nosniff"}
    # Mapa: jogador e telão só recebem as áreas reveladas. O `m` das URLs públicas cobre
    # também quando o telão roda no navegador do mestre (os dois cookies vão juntos).
    if linha.tipo == TipoImagem.MAPA and (not mestre or "m" in request.query_params):
        if versao == arquivos.Versao.ORIGINAL:
            raise HTTPException(403, "O arquivo original é só do mestre.")
        areas = areas_do_mapa(await sala_de_jogo(db)).get(linha.id, [])
        # Libera a conexão antes do trabalho pesado.
        await db.close()
        async with request.app.state.processando:
            dados = await asyncio.to_thread(
                arquivos.cobrir, caminho, [(a.x, a.y, a.largura, a.altura) for a in areas]
            )
        return Response(dados, media_type="image/webp", headers=cabecalhos)
    return FileResponse(caminho, headers=cabecalhos)


@router.put("/{imagem_id}/arquivo")
async def trocar(
    imagem_id: str,
    quem: Mestre,
    request: Request,
    db: Banco,
    config: Configuracao,
    arquivo: Annotated[UploadFile, File()],
) -> ImagemMestre:
    await _buscar(db, imagem_id)
    novo = await receber_arquivo(request, arquivo)
    try:
        async with escrita(db):
            linha = await _buscar(db, imagem_id)
            antigo = linha.arquivo
            linha.arquivo = novo
            linha.enviado_por = None
            # O desenho é outro: o que estava revelado no mapa antigo volta a ficar coberto.
            cobrir_mapa(await sala_de_jogo(db), imagem_id)
            await db.commit()
    except BaseException:
        arquivos.apagar(config.data_dir / "uploads", novo)
        raise
    arquivos.apagar(config.data_dir / "uploads", antigo)
    return await _visao(db, linha)


@router.patch("/{imagem_id}")
async def mudar(imagem_id: str, corpo: MudancaImagem, quem: Mestre, db: Banco) -> ImagemMestre:
    async with escrita(db):
        linha = await _buscar(db, imagem_id)
        if corpo.tipo and corpo.tipo != TipoImagem.PERSONAGEM:
            usada = select(PersonagemDB.id).where(PersonagemDB.retrato_imagem_id == imagem_id)
            if await db.scalar(usada):
                raise HTTPException(409, "A imagem é retrato de um personagem.")
        linha.titulo = corpo.titulo or linha.titulo
        linha.tipo = corpo.tipo or linha.tipo
        await db.commit()
    return await _visao(db, linha)


@router.delete("/{imagem_id}", status_code=204)
async def apagar(
    imagem_id: str, quem: Mestre, db: Banco, config: Configuracao, acervo: AcervoDoJogo
) -> None:
    async with escrita(db):
        linha = await _buscar(db, imagem_id)
        # Antes de apagar: é a associação que liga o cartão (monstro, NPC, sala) à imagem.
        await fechar_cartao_da_imagem(db, acervo, await sala_de_jogo(db), imagem_id)
        await remover_imagem(db, linha)
        await db.commit()
    arquivos.apagar(config.data_dir / "uploads", linha.arquivo)


@router.put("/{imagem_id}/revelada")
async def revelar(
    imagem_id: str, corpo: Revelacao, quem: Mestre, db: Banco, acervo: AcervoDoJogo
) -> ImagemMestre:
    async with escrita(db):
        linha = await _buscar(db, imagem_id)
        sala = await sala_de_jogo(db)
        outras = [i for i in imagens_reveladas(sala) if i != imagem_id]
        sala.imagens_reveladas = [*outras, imagem_id] if corpo.revelada else outras
        if not corpo.revelada:
            await fechar_cartao_da_imagem(db, acervo, sala, imagem_id)
        await db.commit()
    return await _visao(db, linha)


def _alvo_existe(acervo: Acervo, alvo: Associacao, criados: set[str]) -> bool:
    if alvo.alvo_tipo == TipoAlvo.SALA:
        return alvo.alvo_id in acervo.salas
    return alvo.alvo_id in acervo.originais(alvo.alvo_tipo) or alvo.alvo_id in criados


@router.put("/{imagem_id}/associacao")
async def associar(
    imagem_id: str, alvo: Associacao, quem: Mestre, db: Banco, acervo: AcervoDoJogo
) -> ImagemMestre:
    """Liga a imagem a uma sala, monstro, NPC ou personagem (um alvo tem uma imagem só)."""
    async with escrita(db):
        linha = await _buscar(db, imagem_id)
        nao_achou = HTTPException(404, "Não há esse alvo para associar.")
        if alvo.alvo_tipo == TipoAlvo.PERSONAGEM:
            personagem = await db.get(PersonagemDB, alvo.alvo_id)
            if personagem is None:
                raise nao_achou
            if linha.tipo != TipoImagem.PERSONAGEM:
                raise HTTPException(422, "O retrato precisa ser uma imagem do tipo personagem.")
            personagem.retrato_imagem_id = imagem_id
        else:
            tipo = alvo.alvo_tipo.value
            criados = set(await db.scalars(select(CriaturaDB.id).where(CriaturaDB.tipo == tipo)))
            if not _alvo_existe(acervo, alvo, criados):
                raise nao_achou
            await db.merge(
                AssociacaoDB(alvo_tipo=alvo.alvo_tipo, alvo_id=alvo.alvo_id, imagem_id=imagem_id)
            )
        await db.commit()
    return await _visao(db, linha)


@router.delete("/{imagem_id}/associacao")
async def desassociar(
    imagem_id: str,
    quem: Mestre,
    db: Banco,
    alvo_tipo: Annotated[TipoAlvo, Query(alias="alvoTipo")],
    alvo_id: Annotated[str, Query(alias="alvoId")],
) -> ImagemMestre:
    async with escrita(db):
        linha = await _buscar(db, imagem_id)
        if alvo_tipo == TipoAlvo.PERSONAGEM:
            personagem = await db.get(PersonagemDB, alvo_id)
            if personagem and personagem.retrato_imagem_id == imagem_id:
                personagem.retrato_imagem_id = None
        else:
            ligacao = await db.get(AssociacaoDB, (alvo_tipo.value, alvo_id))
            if ligacao and ligacao.imagem_id == imagem_id:
                await db.delete(ligacao)
        await db.commit()
    return await _visao(db, linha)
