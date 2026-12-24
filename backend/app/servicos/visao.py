"""O que cada papel pode ver da sessão. É o único lugar que monta as visões públicas.

Jogador e telão recebem objetos montados campo a campo; nada do mestre é repassado.
Uma imagem é pública quando está em `imagensReveladas`, é a que o telão mostra, é o
retrato de um personagem ou é a de um NPC revelado.

As visões não usam a hora atual: a mesma sessão dá sempre o mesmo resultado, e o tempo
real só transmite o que mudou.
"""

from pathlib import Path

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import EventoDB, ImagemDB, PersonagemDB, SessaoDB
from app.schemas.api import Identidade, Papel, TipoAlvo
from app.schemas.aventura import Aventura, SalaPublico
from app.schemas.imagem import ImagemPublica
from app.schemas.personagem import Personagem, PersonagemResumo
from app.schemas.sessao import (
    AcaoDesfazivel,
    CombatenteMestre,
    CombatentePublico,
    Cronometro,
    EstadoCriatura,
    ModoTelao,
    NpcPublico,
    PistaPublica,
    RegistroEvento,
    RegistroPublico,
    Rolagem,
    RolagemPublica,
    SessaoJogador,
    SessaoMestre,
    SessaoTelao,
    TempoSala,
    TipoCombatente,
    Visibilidade,
)
from app.servicos.acervo import Acervo, aventura_em_vigor, criaturas
from app.servicos.seguranca import novo_codigo

ID_SESSAO = "mesa"
MODOS_COM_IMAGEM = {ModoTelao.CENARIO, ModoTelao.IMAGEM, ModoTelao.MAPA}
# Últimos itens do registro e das rolagens mandados junto com o estado.
HISTORICO = 100


async def sala_de_jogo(db: AsyncSession) -> SessaoDB:
    """A única sessão do banco; cria na primeira vez, com o código da sala."""
    sala = await db.get(SessaoDB, ID_SESSAO)
    if sala is None:
        sala = SessaoDB(id=ID_SESSAO, codigo=novo_codigo())
        db.add(sala)
        await db.commit()
        sala = await db.get_one(SessaoDB, ID_SESSAO, populate_existing=True)
    elif sala.codigo is None:
        sala.codigo = novo_codigo()
        await db.commit()
    return sala


def montar_personagem(linha: PersonagemDB) -> Personagem:
    return Personagem.model_validate(
        {
            "id": linha.id,
            "jogador": linha.jogador,
            "retratoImagemId": linha.retrato_imagem_id,
            "finalizado": linha.finalizado,
            "escolhas": linha.escolhas,
            "derivados": linha.derivados,
            "estado": linha.estado,
        }
    )


async def personagens(db: AsyncSession) -> list[Personagem]:
    linhas = await db.scalars(select(PersonagemDB))
    return sorted(
        (montar_personagem(linha) for linha in linhas),
        key=lambda p: (p.escolhas.nome.casefold(), p.id),
    )


async def ids_publicos(db: AsyncSession) -> dict[str, str]:
    """Id da imagem -> id que jogador e telão veem, para as que têm um diferente."""
    consulta = select(ImagemDB.id, ImagemDB.id_publico).where(ImagemDB.id_publico.is_not(None))
    return dict((await db.execute(consulta)).all())


def resumir(p: Personagem, publicos: dict[str, str]) -> PersonagemResumo:
    return PersonagemResumo(
        id=p.id,
        nome=p.escolhas.nome,
        jogador=p.jogador,
        especie_id=p.escolhas.especie_id,
        classe_id=p.escolhas.classe_id,
        retrato_imagem_id=publicos.get(p.retrato_imagem_id, p.retrato_imagem_id),
        pv_atual=p.estado.pv_atual if p.estado else None,
        pv_maximo=p.derivados.pv_maximo if p.derivados else None,
        ca=p.derivados.ca if p.derivados else None,
        condicoes=p.estado.condicoes if p.estado else [],
        inspiracao=p.estado.inspiracao if p.estado else False,
    )


def endereco_da_imagem(linha: ImagemDB, versao: str | None = None, id_: str | None = None) -> str:
    """O `v` muda quando o arquivo é trocado, para o navegador não usar o antigo."""
    extra = f"&versao={versao}" if versao else ""
    return f"/api/imagens/{id_ or linha.id}/arquivo?v={Path(linha.arquivo).stem[:8]}{extra}"


def imagem_publica(linha: ImagemDB) -> ImagemPublica:
    id_ = linha.id_publico or linha.id
    return ImagemPublica(
        id=id_, tipo=linha.tipo, titulo=linha.titulo, url=endereco_da_imagem(linha, id_=id_)
    )


async def ids_visiveis(db: AsyncSession, acervo: Acervo) -> set[str]:
    """Imagens que jogador e telão podem abrir."""
    sala = await sala_de_jogo(db)
    ids = set(sala.imagens_reveladas)
    if sala.modo_telao in MODOS_COM_IMAGEM and sala.imagem_telao_id:
        ids.add(sala.imagem_telao_id)
    retratos = await db.scalars(select(PersonagemDB.retrato_imagem_id))
    ids |= {r for r in retratos if r}
    npcs = await criaturas(db, acervo, TipoAlvo.NPC)
    for revelado in sala.npcs_revelados:
        npc = npcs.get(revelado["npcId"])
        if npc and npc.publico.imagem_id:
            ids.add(npc.publico.imagem_id)
    return ids


async def imagens_publicas(db: AsyncSession, acervo: Acervo) -> dict[str, ImagemPublica]:
    """Id interno -> a imagem como jogador e telão a veem (com o id público)."""
    ids = await ids_visiveis(db, acervo)
    linhas = await db.scalars(select(ImagemDB).where(ImagemDB.id.in_(ids)))
    return {linha.id: imagem_publica(linha) for linha in linhas}


async def _eventos(db: AsyncSession, tipo: str, publicos: bool) -> list[dict]:
    consulta = select(EventoDB).where(EventoDB.sessao_id == ID_SESSAO, EventoDB.tipo == tipo)
    if publicos:
        consulta = consulta.where(EventoDB.visibilidade == Visibilidade.PUBLICO.value)
    linhas = await db.scalars(consulta.order_by(EventoDB.id.desc()).limit(HISTORICO))
    return [linha.dados for linha in reversed(linhas.all())]


def combatentes(sala: SessaoDB, fichas: list[Personagem]) -> list[CombatenteMestre]:
    """O combate guardado, com PV, CA e condições dos personagens lidos das fichas."""
    por_id = {p.id: p for p in fichas}
    lista = []
    for bruto in sala.iniciativa:
        c = CombatenteMestre.model_validate(bruto)
        ficha = por_id.get(c.referencia_id) if c.tipo == TipoCombatente.PERSONAGEM else None
        if ficha and ficha.estado and ficha.derivados:
            c = c.model_copy(
                update={
                    "nome": ficha.escolhas.nome or c.nome,
                    "imagem_id": ficha.retrato_imagem_id,
                    "condicoes": ficha.estado.condicoes,
                    "pv_atual": ficha.estado.pv_atual,
                    "pv_maximo": ficha.derivados.pv_maximo,
                    "pv_temporario": ficha.estado.pv_temporario,
                    "ca": ficha.derivados.ca,
                }
            )
        lista.append(c)
    return lista


def _sala_atual(aventura: Aventura | None, sala: SessaoDB):
    salas = aventura.salas if aventura else []
    return next((s for s in salas if s.id == sala.sala_atual_id), None)


def _cronometro(aventura: Aventura | None, sala: SessaoDB) -> Cronometro:
    return Cronometro(
        segundos=round(sala.segundos, 1),
        contando_desde=sala.contando_desde,
        salas=[
            TempoSala(
                sala_id=s.id,
                nome=s.publico.nome,
                segundos=round(sala.tempo_salas.get(s.id, 0), 1),
                previsto_minutos=s.mestre.tempo_minutos,
            )
            for s in (aventura.salas if aventura else [])
        ],
    )


async def sessao_mestre(db: AsyncSession, acervo: Acervo) -> SessaoMestre:
    sala = await sala_de_jogo(db)
    aventura = await aventura_em_vigor(db, acervo)
    grupo = await personagens(db)
    return SessaoMestre(
        id=sala.id,
        situacao=sala.situacao,
        sala_atual_id=sala.sala_atual_id,
        sala_atual=_sala_atual(aventura, sala),
        modo_telao=sala.modo_telao,
        imagem_telao_id=sala.imagem_telao_id,
        imagens_reveladas=sala.imagens_reveladas,
        pistas_reveladas=sala.pistas_reveladas,
        npcs_revelados=sala.npcs_revelados,
        dados_virtuais=sala.dados_virtuais,
        rodada=sala.rodada,
        turno_combatente_id=sala.turno_combatente_id,
        iniciativa=combatentes(sala, grupo),
        grupo=grupo,
        rolagens=[Rolagem.model_validate(d) for d in await _eventos(db, "rolagem", False)],
        registro=[RegistroEvento.model_validate(d) for d in await _eventos(db, "registro", False)],
        cronometro=_cronometro(aventura, sala),
        desfazer=[
            AcaoDesfazivel(
                id=a["id"], descricao=a["descricao"], autor=a["autor"], criado_em=a["criadoEm"]
            )
            for a in reversed(sala.historico)
        ],
    )


def estado_aproximado(pv_atual: int, pv_maximo: int) -> EstadoCriatura:
    if pv_atual <= 0:
        return EstadoCriatura.DERROTADO
    if pv_atual * 2 <= pv_maximo:
        return EstadoCriatura.MUITO_FERIDO
    return EstadoCriatura.FERIDO if pv_atual < pv_maximo else EstadoCriatura.ILESO


async def _comum_publico(db: AsyncSession, acervo: Acervo) -> dict:
    """O que jogadores e telão veem igual."""
    sala = await sala_de_jogo(db)
    imagens = await imagens_publicas(db, acervo)
    publicos = await ids_publicos(db)
    grupo = await personagens(db)

    def id_publico(imagem_id: str | None) -> str | None:
        """Só de imagem que já é pública."""
        return imagens[imagem_id].id if imagem_id in imagens else None

    atual = _sala_atual(await aventura_em_vigor(db, acervo), sala)
    sala_publica = None
    if atual:
        sala_publica = SalaPublico(
            nome=atual.publico.nome,
            texto_leitura=atual.publico.texto_leitura,
            cenario_imagem_id=id_publico(atual.publico.cenario_imagem_id),
        )

    iniciativa = []
    ocultos = set()
    for c in combatentes(sala, grupo):
        if c.oculto:
            ocultos.add(c.id)
            continue
        personagem = c.tipo == TipoCombatente.PERSONAGEM
        iniciativa.append(
            CombatentePublico(
                id=c.id,
                tipo=c.tipo,
                nome=c.nome,
                iniciativa=c.iniciativa,
                imagem_id=id_publico(c.imagem_id),
                condicoes=c.condicoes,
                aguardando_iniciativa=c.aguardando_iniciativa,
                personagem_id=c.referencia_id if personagem else None,
                estado=None if personagem else estado_aproximado(c.pv_atual, c.pv_maximo),
            )
        )

    pistas = [
        PistaPublica(id=r["id"], texto=acervo.pistas[r["pistaId"]].texto)
        for r in sala.pistas_reveladas
        if r["pistaId"] in acervo.pistas
    ]
    todos_npcs = await criaturas(db, acervo, TipoAlvo.NPC)
    npcs = [
        NpcPublico(
            id=r["id"],
            nome=npc.publico.nome,
            aparencia=npc.publico.aparencia,
            imagem=imagens.get(npc.publico.imagem_id),
        )
        for r in sala.npcs_revelados
        if (npc := todos_npcs.get(r["npcId"]))
    ]
    rolagens = [
        RolagemPublica.model_validate({k: v for k, v in d.items() if k != "secreta"})
        for d in await _eventos(db, "rolagem", True)
        if not d.get("secreta")
    ]
    registro = [
        RegistroPublico(id=e.id, texto=e.texto, criado_em=e.criado_em)
        for d in await _eventos(db, "registro", True)
        if (e := RegistroEvento.model_validate(d)).visibilidade == Visibilidade.PUBLICO
    ]
    na_tela = sala.imagem_telao_id if sala.modo_telao in MODOS_COM_IMAGEM else None
    turno = sala.turno_combatente_id

    return {
        "id": sala.id,
        "situacao": sala.situacao,
        "sala_atual": sala_publica,
        "imagem_telao": imagens.get(na_tela),
        "imagens_reveladas": [imagens[i] for i in sala.imagens_reveladas if i in imagens],
        "pistas": pistas,
        "npcs": npcs,
        "grupo": [resumir(p, publicos) for p in grupo],
        "rolagens": rolagens,
        "registro": registro,
        "rodada": sala.rodada,
        "turno_combatente_id": None if turno in ocultos else turno,
        "iniciativa": iniciativa,
    }


async def _para(db: AsyncSession, comum: dict, quem: Identidade) -> SessaoJogador | SessaoTelao:
    sala = await sala_de_jogo(db)
    if quem.papel == Papel.TELAO:
        return SessaoTelao(**comum, modo=sala.modo_telao)
    linha = await db.scalar(select(PersonagemDB).where(PersonagemDB.jogador_id == quem.jogador_id))
    meu = montar_personagem(linha) if linha else None
    if meu and meu.retrato_imagem_id:
        publicos = await ids_publicos(db)
        retrato = publicos.get(meu.retrato_imagem_id, meu.retrato_imagem_id)
        meu = meu.model_copy(update={"retrato_imagem_id": retrato})
    liberado = dados_virtuais_liberados(sala, meu.id if meu else None)
    return SessaoJogador(**comum, personagem=meu, dados_virtuais=liberado)


def dados_virtuais_liberados(sala: SessaoDB, personagem_id: str | None) -> bool:
    """Vale `porJogador[id]`, se houver; senão, `todos`."""
    virtuais = sala.dados_virtuais or {}
    return bool(virtuais.get("porJogador", {}).get(personagem_id or "", virtuais.get("todos")))


async def visoes(
    db: AsyncSession, acervo: Acervo, quens: list[Identidade]
) -> list[SessaoMestre | SessaoJogador | SessaoTelao]:
    """Uma visão para cada identidade, montando uma vez só o que é comum."""
    mestre = comum = None
    resultado = []
    for quem in quens:
        if quem.papel == Papel.MESTRE:
            mestre = mestre or await sessao_mestre(db, acervo)
            resultado.append(mestre)
        else:
            comum = comum or await _comum_publico(db, acervo)
            resultado.append(await _para(db, comum, quem))
    return resultado


async def sessao_publica(
    db: AsyncSession, acervo: Acervo, quem: Identidade
) -> SessaoJogador | SessaoTelao:
    return await _para(db, await _comum_publico(db, acervo), quem)
