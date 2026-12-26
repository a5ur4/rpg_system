"""Monstros e NPCs (só do mestre). O que ele muda fica no banco; `content/` não muda."""

from fastapi import APIRouter, HTTPException

from app.api.deps import AcervoDoJogo, Banco, Mestre
from app.db.escrita import escrita
from app.models import AssociacaoDB, CriaturaDB
from app.schemas.api import TipoAlvo
from app.schemas.criaturas import Monstro, Npc
from app.servicos.acervo import Acervo, criaturas

router = APIRouter(prefix="/api", tags=["monstros e NPCs"])


def _conferir_referencias(criatura: Monstro | Npc, acervo: Acervo) -> None:
    bloco = criatura.mestre.estatisticas
    if bloco is None:
        return
    condicoes = {c.id for c in acervo.regras.condicoes}
    faltam = [p for p in bloco.pericias if p not in acervo.catalogo.pericias]
    faltam += [c for c in bloco.imunidades_condicao if c not in condicoes]
    if faltam:
        raise HTTPException(422, f"Não existem nas regras: {', '.join(faltam)}.")


def _registrar(colecao: str, tipo: TipoAlvo, modelo: type[Monstro] | type[Npc]) -> None:
    # `modelo` como anotação é o que o FastAPI usa para validar e documentar cada coleção; o
    # verificador de tipos não aceita uma variável ali, daí os `pyright: ignore` abaixo.
    async def gravar(db: Banco, criatura: Monstro | Npc) -> None:
        await db.merge(
            CriaturaDB(tipo=tipo.value, id=criatura.id, dados=criatura.model_dump(mode="json"))
        )
        # A imagem escrita aqui passa a valer no lugar de uma associação anterior.
        ligacao = await db.get(AssociacaoDB, (tipo.value, criatura.id))
        if ligacao:
            await db.delete(ligacao)
        await db.commit()

    async def uma(db: Banco, acervo: Acervo, id_: str) -> Monstro | Npc:
        todas = await criaturas(db, acervo, tipo)
        if id_ not in todas:
            raise HTTPException(404, "Não encontrado.")
        return todas[id_]

    @router.get(f"/{colecao}", name=f"listar_{colecao}")
    async def listar(quem: Mestre, db: Banco, acervo: AcervoDoJogo) -> list[modelo]:  # pyright: ignore[reportInvalidTypeForm]
        return list((await criaturas(db, acervo, tipo)).values())

    @router.post(f"/{colecao}", status_code=201, name=f"criar_{colecao}")
    async def criar(corpo: modelo, quem: Mestre, db: Banco, acervo: AcervoDoJogo) -> modelo:  # pyright: ignore[reportInvalidTypeForm]
        async with escrita(db):
            if corpo.id in await criaturas(db, acervo, tipo):
                raise HTTPException(409, "Já existe um com esse id.")
            _conferir_referencias(corpo, acervo)
            await gravar(db, corpo)
        return corpo

    @router.get(f"/{colecao}/{{criatura_id}}", name=f"ler_{colecao}")
    async def ler(criatura_id: str, quem: Mestre, db: Banco, acervo: AcervoDoJogo) -> modelo:  # pyright: ignore[reportInvalidTypeForm]
        return await uma(db, acervo, criatura_id)

    @router.put(f"/{colecao}/{{criatura_id}}", name=f"editar_{colecao}")
    async def editar(
        criatura_id: str,
        corpo: modelo,  # pyright: ignore[reportInvalidTypeForm]
        quem: Mestre,
        db: Banco,
        acervo: AcervoDoJogo,
    ) -> modelo:  # pyright: ignore[reportInvalidTypeForm]
        async with escrita(db):
            await uma(db, acervo, criatura_id)
            if corpo.id != criatura_id:
                raise HTTPException(422, "O id do corpo precisa ser o do endereço.")
            _conferir_referencias(corpo, acervo)
            await gravar(db, corpo)
        return corpo

    @router.delete(f"/{colecao}/{{criatura_id}}", status_code=204, name=f"apagar_{colecao}")
    async def apagar(criatura_id: str, quem: Mestre, db: Banco, acervo: AcervoDoJogo) -> None:
        """Apaga o que o mestre criou; num original editado, volta ao arquivo."""
        async with escrita(db):
            linha = await db.get(CriaturaDB, (tipo.value, criatura_id))
            original = criatura_id in acervo.originais(tipo)
            if linha is None:
                if original:
                    raise HTTPException(409, "É do conteúdo original e não foi alterado.")
                raise HTTPException(404, "Não encontrado.")
            await db.delete(linha)
            if not original:
                ligacao = await db.get(AssociacaoDB, (tipo.value, criatura_id))
                if ligacao:
                    await db.delete(ligacao)
            await db.commit()


_registrar("monstros", TipoAlvo.MONSTRO, Monstro)
_registrar("npcs", TipoAlvo.NPC, Npc)
