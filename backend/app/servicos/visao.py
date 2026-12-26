"""O que cada papel pode ver da sessão. É o único lugar que monta as visões públicas.

Jogador e telão recebem objetos montados campo a campo; nada do mestre é repassado.
Uma imagem é pública quando está em `imagensReveladas`, é a que o telão mostra, é o
retrato de um personagem ou é a de um NPC revelado.

A leitura é item a item: o que estiver gravado e não passar mais no contrato fica de fora
(o mestre recebe um aviso em `avisos`), em vez de derrubar a tela de alguém.

As visões não usam a hora atual: a mesma sessão dá sempre o mesmo resultado, e o tempo
real só transmite o que mudou.
"""

import hashlib
import json
import re
from math import inf
from pathlib import Path

from pydantic import BaseModel, ValidationError
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.ficha.calculo import calcular
from app.ficha.estado import estado_inicial
from app.models import EventoDB, ImagemDB, PersonagemDB, SessaoDB
from app.schemas.api import Identidade, Papel, TipoAlvo
from app.schemas.aventura import Aventura, SalaPublico
from app.schemas.base import tem_texto
from app.schemas.imagem import ImagemPublica, TipoImagem
from app.schemas.personagem import Personagem, PersonagemResumo
from app.schemas.sessao import (
    AcaoDesfazivel,
    Alvo,
    AreaMapa,
    CombatenteMestre,
    CombatentePublico,
    Cronometro,
    DadosVirtuais,
    Destaque,
    EstadoCriatura,
    ModoTelao,
    NpcPublico,
    NpcRevelado,
    PistaPublica,
    PistaRevelada,
    RegistroEvento,
    RegistroPublico,
    Rolagem,
    RolagemPublica,
    SessaoJogador,
    SessaoMestre,
    SessaoTelao,
    SituacaoSessao,
    TempoSala,
    TipoCombatente,
    TipoDestaque,
    Visibilidade,
)
from app.servicos.acervo import Acervo, aventura_em_vigor, criaturas
from app.servicos.seguranca import novo_codigo

ID_SESSAO = "mesa"
_ID = re.compile(r"[a-z0-9]+(-[a-z0-9]+)*")
MODOS_COM_IMAGEM = {ModoTelao.CENARIO, ModoTelao.IMAGEM, ModoTelao.MAPA}
# Últimos itens do registro e das rolagens mandados junto com o estado.
HISTORICO = 100

type Avisos = dict[str, str]
"""Chave do que não deu para ler -> aviso ao mestre. A chave muda se o dado mudar."""


def _avisar(avisos: Avisos | None, onde: str, bruto, aviso: str) -> None:
    if avisos is not None:
        avisos[f"{onde}:{json.dumps(bruto, sort_keys=True, default=str)}"] = aviso


def ler[M: BaseModel](modelo: type[M], bruto) -> M | None:
    """O objeto gravado, ou None se ele não serve mais para ir a uma tela."""
    try:
        objeto = modelo.model_validate(bruto)
        # Há texto que passa na validação e não vira JSON (surrogate solto).
        objeto.model_dump_json()
    except ValueError:
        return None
    return objeto


def _lista(valor) -> list:
    return valor if isinstance(valor, list) else []


def _ler_itens[M: BaseModel](
    modelo: type[M], brutos, avisos: Avisos | None, onde: str, aviso: str
) -> list[M]:
    lidos = []
    for bruto in _lista(brutos):
        if item := ler(modelo, bruto):
            lidos.append(item)
        else:
            _avisar(avisos, onde, bruto, aviso)
    return lidos


def _montar[M: BaseModel](modelo: type[M], campos: dict, avisos: Avisos | None) -> M:
    """Um campo solto ilegível (ex.: a situação) volta ao padrão, em vez de derrubar a tela."""
    while True:
        try:
            return modelo(**campos)
        except ValidationError as erro:
            ruins = {e["loc"][0] for e in erro.errors() if e["loc"]}
            nomes = [n for n, c in modelo.model_fields.items() if {n, c.alias} & ruins]
            if not set(nomes) & campos.keys():
                raise
            for nome in nomes:
                if nome in campos:
                    aviso = f"O campo {nome} da sessão está ilegível; vale o padrão."
                    _avisar(avisos, f"campo-{nome}", campos.pop(nome), aviso)


def imagens_reveladas(sala: SessaoDB, avisos: Avisos | None = None) -> list[str]:
    """Os ids gravados. O que não for lista, ou não for um id, fica de fora."""
    bruto = sala.imagens_reveladas
    bons = [i for i in _lista(bruto) if isinstance(i, str) and _ID.fullmatch(i)]
    if bons != bruto:
        aviso = "A lista de imagens reveladas tem dados ilegíveis, que foram ignorados."
        _avisar(avisos, "imagens-reveladas", bruto, aviso)
    return bons


def areas_do_mapa(sala: SessaoDB, avisos: Avisos | None = None) -> dict[str, list[AreaMapa]]:
    """Áreas reveladas por imagem. O que não der para ler continua coberto."""
    bruto = sala.areas_mapa
    bons = {}
    if isinstance(bruto, dict):
        for imagem_id, areas in bruto.items():
            lidas = [ler(AreaMapa, a) for a in _lista(areas)]
            if _ID.fullmatch(imagem_id) and isinstance(areas, list) and all(lidas):
                bons[imagem_id] = lidas
    if len(bons) != len(bruto if isinstance(bruto, dict) else [bruto]):
        aviso = "As áreas do mapa têm dados ilegíveis; essa parte ficou coberta."
        _avisar(avisos, "areas-mapa", bruto, aviso)
    return bons


def alvo_gravado(bruto, avisos: Avisos | None = None) -> Alvo | None:
    if not isinstance(bruto, dict):
        if bruto is not None:
            _avisar(avisos, "destaque", bruto, "O cartão em exibição está ilegível.")
        return None
    alvo = ler(Alvo, {"tipo": bruto.get("tipo"), "id": bruto.get("id")})
    if alvo is None:
        _avisar(avisos, "destaque", bruto, "O cartão em exibição está ilegível.")
    return alvo


async def descrever_alvo(
    db: AsyncSession, acervo: Acervo, alvo: Alvo
) -> tuple[str, str, str | None] | None:
    """Nome, texto e imagem do alvo, só com o que é público. None se ele não existe."""
    if alvo.tipo in (TipoDestaque.MONSTRO, TipoDestaque.NPC):
        criatura = (await criaturas(db, acervo, TipoAlvo(alvo.tipo.value))).get(alvo.id)
        if criatura is None:
            return None
        publico = criatura.publico
        return publico.nome, publico.aparencia, publico.imagem_id
    if alvo.tipo == TipoDestaque.CENARIO:
        aventura = await aventura_em_vigor(db, acervo)
        sala = next((s for s in (aventura.salas if aventura else []) if s.id == alvo.id), None)
        return (sala.publico.nome, "", sala.publico.cenario_imagem_id) if sala else None
    if alvo.tipo == TipoDestaque.PERSONAGEM:
        linha = await db.get(PersonagemDB, alvo.id)
        ficha = ler_personagem(linha) if linha else None
        if ficha is None:
            return None
        aparencia = ficha.escolhas.detalhes.aparencia
        return nome_visivel(ficha.escolhas.nome, "Sem nome"), aparencia, ficha.retrato_imagem_id
    if alvo.tipo == TipoDestaque.PISTA:
        pista = acervo.pistas.get(alvo.id)
        return ("Pista", pista.texto, None) if pista else None
    imagem = await db.get(ImagemDB, alvo.id)
    return (imagem.titulo, "", imagem.id) if imagem else None


async def _destaque(
    db: AsyncSession,
    acervo: Acervo,
    bruto,
    imagens: dict[str, ImagemPublica],
) -> Destaque | None:
    """O cartão público de um alvo gravado; a imagem só vai se já for pública."""
    alvo = alvo_gravado(bruto)
    if alvo is None or (descricao := await descrever_alvo(db, acervo, alvo)) is None:
        return None
    nome, texto, imagem_id = descricao
    chave = bruto.get("chave")
    try:
        return Destaque(
            id=chave,
            tipo=alvo.tipo,
            nome=nome,
            texto=texto,
            imagem=imagens.get(imagem_id or ""),
        )
    except ValueError:
        return None


async def _destaque_dos_celulares(
    db: AsyncSession, acervo: Acervo, sala: SessaoDB, imagens: dict[str, ImagemPublica]
) -> Destaque | None:
    """Pista ou NPC escondidos de novo tiram o cartão junto."""
    alvo = alvo_gravado(sala.destaque_celulares)
    if alvo is None:
        return None
    if alvo.tipo == TipoDestaque.PISTA:
        reveladas = _ler_itens(PistaRevelada, sala.pistas_reveladas, None, "", "")
        if all(r.pista_id != alvo.id for r in reveladas):
            return None
    if alvo.tipo == TipoDestaque.NPC:
        revelados = _ler_itens(NpcRevelado, sala.npcs_revelados, None, "", "")
        if all(r.npc_id != alvo.id for r in revelados):
            return None
    return await _destaque(db, acervo, sala.destaque_celulares, imagens)


async def destaque_dos_celulares(db: AsyncSession, acervo: Acervo) -> Destaque | None:
    """O cartão aberto nos celulares, como os jogadores o recebem (a prévia do mestre)."""
    sala = await sala_de_jogo(db)
    return await _destaque_dos_celulares(db, acervo, sala, await imagens_publicas(db, acervo))


def tempo_das_salas(sala: SessaoDB, avisos: Avisos | None = None) -> dict[str, float]:
    """Segundos por sala. O que não for um número (ou um objeto) fica de fora."""
    bruto = sala.tempo_salas
    bons = {}
    if isinstance(bruto, dict):
        bons = {k: v for k, v in bruto.items() if type(v) in (int, float) and 0 <= v < inf}
    if bons != bruto:
        aviso = "O tempo por sala tem dados ilegíveis, que foram ignorados."
        _avisar(avisos, "tempo-salas", bruto, aviso)
    return bons


def pilha_do_desfazer(sala: SessaoDB, avisos: Avisos | None = None) -> list:
    """A pilha gravada, ou uma vazia se ela nem for uma lista."""
    bruto = sala.historico
    if not isinstance(bruto, list):
        _avisar(avisos, "desfazer", bruto, "A lista do desfazer está ilegível e foi ignorada.")
    return _lista(bruto)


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


def ler_personagem(linha: PersonagemDB) -> Personagem | None:
    """Como `montar_personagem`, mas None para a ficha que não dá para mostrar."""
    try:
        ficha = montar_personagem(linha)
        ficha.model_dump_json()
    except ValueError:
        return None
    return ficha


async def personagens(db: AsyncSession, avisos: Avisos | None = None) -> list[Personagem]:
    lidas = []
    for linha in await db.scalars(select(PersonagemDB)):
        if ficha := ler_personagem(linha):
            lidas.append(ficha)
        else:
            _avisar(
                avisos,
                f"ficha-{linha.id}",
                [linha.escolhas, linha.derivados, linha.estado],
                f"A ficha {linha.id} está ilegível e ficou fora das telas.",
            )
    return sorted(lidas, key=lambda p: (p.escolhas.nome.casefold(), p.id))


async def ids_publicos(db: AsyncSession) -> dict[str, str]:
    """Id da imagem -> id que jogador e telão veem, para as que têm um diferente."""
    consulta = select(ImagemDB.id, ImagemDB.id_publico).where(ImagemDB.id_publico.is_not(None))
    linhas = await db.execute(consulta)
    return {id_: publico for id_, publico in linhas if publico is not None}


def nome_visivel(nome, padrao: str) -> str:
    """O nome sem sobras, ou `padrao` se não houver nada para mostrar."""
    return nome.strip() if isinstance(nome, str) and tem_texto(nome) else padrao


def resumir(p: Personagem, publicos: dict[str, str]) -> PersonagemResumo:
    return PersonagemResumo(
        id=p.id,
        nome=p.escolhas.nome,
        jogador=p.jogador,
        especie_id=p.escolhas.especie_id,
        classe_id=p.escolhas.classe_id,
        retrato_imagem_id=publicos.get(p.retrato_imagem_id or "", p.retrato_imagem_id),
        pv_atual=p.estado.pv_atual if p.estado else None,
        pv_maximo=p.pv_maximo_em_vigor,
        ca=p.ca_em_vigor,
        condicoes=p.estado.condicoes if p.estado else [],
        inspiracao=p.estado.inspiracao if p.estado else False,
    )


def endereco_da_imagem(linha: ImagemDB, versao: str | None = None, id_: str | None = None) -> str:
    """O `v` muda quando o arquivo é trocado, para o navegador não usar o antigo."""
    extra = f"&versao={versao}" if versao else ""
    return f"/api/imagens/{id_ or linha.id}/arquivo?v={Path(linha.arquivo).stem[:8]}{extra}"


def marca_das_areas(areas: list[AreaMapa]) -> str:
    """Muda quando as áreas mudam, para o telão buscar o mapa de novo."""
    texto = json.dumps([a.model_dump() for a in areas], sort_keys=True)
    return hashlib.sha256(texto.encode()).hexdigest()[:8]


def imagem_publica(linha: ImagemDB, areas: dict[str, list[AreaMapa]]) -> ImagemPublica:
    id_ = linha.id_publico or linha.id
    url = endereco_da_imagem(linha, id_=id_)
    # O `m` manda a rota cobrir o que não foi revelado, mesmo para quem tem cookie de mestre.
    if linha.tipo == TipoImagem.MAPA:
        url += f"&m={marca_das_areas(areas.get(linha.id, []))}"
    return ImagemPublica(id=id_, tipo=TipoImagem(linha.tipo), titulo=linha.titulo, url=url)


async def ids_visiveis(db: AsyncSession, acervo: Acervo) -> set[str]:
    """Imagens que jogador e telão podem abrir."""
    sala = await sala_de_jogo(db)
    ids = set(imagens_reveladas(sala))
    if sala.modo_telao in MODOS_COM_IMAGEM and sala.imagem_telao_id:
        ids.add(sala.imagem_telao_id)
    if sala.modo_telao == ModoTelao.IMAGEM and (alvo := alvo_gravado(sala.destaque_telao)):
        descricao = await descrever_alvo(db, acervo, alvo)
        if descricao and descricao[2]:
            ids.add(descricao[2])
    retratos = await db.scalars(select(PersonagemDB.retrato_imagem_id))
    ids |= {r for r in retratos if r}
    npcs = await criaturas(db, acervo, TipoAlvo.NPC)
    for bruto in _lista(sala.npcs_revelados):
        revelado = ler(NpcRevelado, bruto)
        npc = npcs.get(revelado.npc_id) if revelado else None
        if npc and npc.publico.imagem_id:
            ids.add(npc.publico.imagem_id)
    return ids


async def imagens_publicas(db: AsyncSession, acervo: Acervo) -> dict[str, ImagemPublica]:
    """Id interno -> a imagem como jogador e telão a veem (com o id público)."""
    ids = await ids_visiveis(db, acervo)
    publicas = {}
    areas = areas_do_mapa(await sala_de_jogo(db))
    for linha in await db.scalars(select(ImagemDB).where(ImagemDB.id.in_(ids))):
        try:
            publicas[linha.id] = imagem_publica(linha, areas)
        except ValueError:
            continue
    return publicas


async def _eventos[M: BaseModel](
    db: AsyncSession,
    tipo: str,
    modelo: type[M],
    publicos: bool,
    avisos: Avisos | None = None,
) -> list[M]:
    consulta = select(EventoDB).where(EventoDB.sessao_id == ID_SESSAO, EventoDB.tipo == tipo)
    if publicos:
        consulta = consulta.where(EventoDB.visibilidade == Visibilidade.PUBLICO.value)
    linhas = await db.scalars(consulta.order_by(EventoDB.id.desc()).limit(HISTORICO))
    lidos = []
    for linha in reversed(linhas.all()):
        if item := ler(modelo, linha.dados):
            lidos.append(item)
        else:
            aviso = f"Há um item ilegível no histórico ({tipo}); ele não aparece."
            _avisar(avisos, f"{tipo}-{linha.id}", linha.dados, aviso)
    return lidos


def ilegiveis(iniciativa) -> list:
    """Os itens do combate gravado que não dá mais para ler."""
    return [b for b in _lista(iniciativa) if ler(CombatenteMestre, b) is None]


def combatentes(
    sala: SessaoDB, fichas: list[Personagem], avisos: Avisos | None = None
) -> list[CombatenteMestre]:
    """O combate guardado, com PV, CA e condições dos personagens lidos das fichas."""
    por_id = {p.id: p for p in fichas}
    lista = []
    for bruto in _lista(sala.iniciativa):
        c = ler(CombatenteMestre, bruto)
        if c is None:
            nome = bruto.get("nome") if isinstance(bruto, dict) else None
            nome = "".join(x for x in str(nome or "") if x.isprintable()).strip()[:40]
            _avisar(
                avisos,
                "combatente",
                bruto,
                f"Há um combatente ilegível no combate{f' ({nome})' if nome else ''}, fora das "
                "telas. Desfaça a última ação ou encerre o combate.",
            )
            continue
        ficha = por_id.get(c.referencia_id) if c.tipo == TipoCombatente.PERSONAGEM else None
        if ficha and ficha.estado and ficha.derivados:
            c = c.model_copy(
                update={
                    "nome": nome_visivel(ficha.escolhas.nome, c.nome),
                    "imagem_id": ficha.retrato_imagem_id,
                    "condicoes": ficha.estado.condicoes,
                    "pv_atual": ficha.estado.pv_atual,
                    "pv_maximo": ficha.pv_maximo_em_vigor,
                    "pv_temporario": ficha.estado.pv_temporario,
                    "ca": ficha.ca_em_vigor,
                }
            )
        lista.append(c)
    return lista


def ler_acao(bruto) -> AcaoDesfazivel | None:
    """Uma entrada da pilha do desfazer, se ainda dá para mostrar e aplicar."""
    try:
        pares = bruto["mudancas"].values()
        if not isinstance(bruto["registro"], list) or any(len(par) != 2 for par in pares):
            return None
        return ler(
            AcaoDesfazivel,
            {
                "id": bruto["id"],
                "descricao": bruto["descricao"],
                "autor": bruto["autor"],
                "criadoEm": bruto["criadoEm"],
            },
        )
    except KeyError, TypeError, AttributeError:
        return None


def _desfaziveis(sala: SessaoDB, avisos: Avisos) -> list[AcaoDesfazivel]:
    acoes = []
    for bruto in reversed(pilha_do_desfazer(sala, avisos)):
        if acao := ler_acao(bruto):
            acoes.append(acao)
        else:
            aviso = "Há uma ação ilegível na lista do desfazer; ela será descartada."
            _avisar(avisos, "desfazer", bruto, aviso)
    return acoes


def _sala_atual(aventura: Aventura | None, sala: SessaoDB):
    salas = aventura.salas if aventura else []
    return next((s for s in salas if s.id == sala.sala_atual_id), None)


def _cronometro(aventura: Aventura | None, sala: SessaoDB, avisos: Avisos) -> Cronometro:
    tempos = tempo_das_salas(sala, avisos)
    try:
        return Cronometro(
            segundos=round(sala.segundos, 1),
            contando_desde=sala.contando_desde,
            salas=[
                TempoSala(
                    sala_id=s.id,
                    nome=s.publico.nome,
                    segundos=round(tempos.get(s.id, 0), 1),
                    previsto_minutos=s.mestre.tempo_minutos,
                )
                for s in (aventura.salas if aventura else [])
            ],
        )
    except TypeError, ValueError:
        bruto = [sala.segundos, sala.contando_desde]
        _avisar(avisos, "cronometro", bruto, "O cronômetro está ilegível.")
        return Cronometro()


async def sessao_mestre(
    db: AsyncSession, acervo: Acervo, avisos: Avisos | None = None
) -> SessaoMestre:
    avisos = {} if avisos is None else avisos
    sala = await sala_de_jogo(db)
    aventura = await aventura_em_vigor(db, acervo)
    grupo = await personagens(db, avisos)
    campos = {
        "id": sala.id,
        "situacao": sala.situacao,
        "sala_atual_id": sala.sala_atual_id,
        "sala_atual": _sala_atual(aventura, sala),
        "modo_telao": sala.modo_telao,
        "imagem_telao_id": sala.imagem_telao_id,
        "destaque_telao": alvo_gravado(sala.destaque_telao, avisos),
        "destaque_celulares": alvo_gravado(sala.destaque_celulares, avisos),
        "areas_mapa": areas_do_mapa(sala, avisos),
        "imagens_reveladas": imagens_reveladas(sala, avisos),
        "pistas_reveladas": _ler_itens(
            PistaRevelada,
            sala.pistas_reveladas,
            avisos,
            "pista",
            "Há uma pista revelada ilegível.",
        ),
        "npcs_revelados": _ler_itens(
            NpcRevelado, sala.npcs_revelados, avisos, "npc", "Há um NPC revelado ilegível."
        ),
        "dados_virtuais": sala.dados_virtuais,
        "rodada": sala.rodada,
        "turno_combatente_id": sala.turno_combatente_id,
        "iniciativa": combatentes(sala, grupo, avisos),
        "grupo": grupo,
        "rolagens": await _eventos(db, "rolagem", Rolagem, False, avisos),
        "registro": await _eventos(db, "registro", RegistroEvento, False, avisos),
        "cronometro": _cronometro(aventura, sala, avisos),
        "desfazer": _desfaziveis(sala, avisos),
    }
    visao = _montar(SessaoMestre, campos, avisos)
    return visao.model_copy(update={"avisos": list(dict.fromkeys(avisos.values()))})


def estado_aproximado(pv_atual: int, pv_maximo: int) -> EstadoCriatura:
    if pv_atual <= 0:
        return EstadoCriatura.DERROTADO
    if pv_atual * 2 <= pv_maximo:
        return EstadoCriatura.MUITO_FERIDO
    return EstadoCriatura.FERIDO if pv_atual < pv_maximo else EstadoCriatura.ILESO


def pior_estado(*estados: EstadoCriatura) -> EstadoCriatura:
    """O mais machucado deles (o enum vai do melhor para o pior)."""
    return max(estados, key=list(EstadoCriatura).index)


def estado_publico(c: CombatenteMestre) -> EstadoCriatura:
    """O que jogador e telão veem de um monstro ou NPC."""
    atual = estado_aproximado(c.pv_atual, c.pv_maximo)
    return pior_estado(atual, c.melhor_estado_publico or atual)


async def _comum_publico(db: AsyncSession, acervo: Acervo) -> dict:
    """O que jogadores e telão veem igual."""
    sala = await sala_de_jogo(db)
    imagens = await imagens_publicas(db, acervo)
    publicos = await ids_publicos(db)
    grupo = await personagens(db)

    def id_publico(imagem_id: str | None) -> str | None:
        """Só de imagem que já é pública."""
        return imagens[imagem_id].id if imagem_id in imagens else None

    # Na preparação, a sala escolhida (num teste, ou relendo o roteiro) não sai: o nome e o
    # texto da última entregam o final.
    atual = None
    if sala.situacao != SituacaoSessao.PREPARACAO:
        atual = _sala_atual(await aventura_em_vigor(db, acervo), sala)
    sala_publica = None
    if atual:
        sala_publica = SalaPublico(
            nome=atual.publico.nome,
            texto_leitura=atual.publico.texto_leitura,
            cenario_imagem_id=id_publico(atual.publico.cenario_imagem_id),
        )

    iniciativa = []
    for c in combatentes(sala, grupo):
        if c.oculto:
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
                estado=None if personagem else estado_publico(c),
            )
        )

    pistas = [
        PistaPublica(id=r.id, texto=acervo.pistas[r.pista_id].texto)
        for r in _ler_itens(PistaRevelada, sala.pistas_reveladas, None, "", "")
        if r.pista_id in acervo.pistas
    ]
    todos_npcs = await criaturas(db, acervo, TipoAlvo.NPC)
    npcs = [
        NpcPublico(
            id=r.id,
            nome=npc.publico.nome,
            aparencia=npc.publico.aparencia,
            imagem=imagens.get(npc.publico.imagem_id),
        )
        for r in _ler_itens(NpcRevelado, sala.npcs_revelados, None, "", "")
        if (npc := todos_npcs.get(r.npc_id))
    ]
    rolagens = [
        RolagemPublica.model_validate(r.model_dump(exclude={"secreta"}))
        for r in await _eventos(db, "rolagem", Rolagem, True)
        if not r.secreta
    ]
    registro = [
        RegistroPublico(id=e.id, texto=e.texto, criado_em=e.criado_em)
        for e in await _eventos(db, "registro", RegistroEvento, True)
        if e.visibilidade == Visibilidade.PUBLICO
    ]
    na_tela = sala.imagem_telao_id if sala.modo_telao in MODOS_COM_IMAGEM else None
    # A vez de quem não aparece (oculto ou ilegível) não é dita.
    turno = sala.turno_combatente_id

    return {
        "id": sala.id,
        "situacao": sala.situacao,
        "sala_atual": sala_publica,
        "imagem_telao": imagens.get(na_tela or ""),
        "imagens_reveladas": [imagens[i] for i in imagens_reveladas(sala) if i in imagens],
        "pistas": pistas,
        "npcs": npcs,
        "grupo": [resumir(p, publicos) for p in grupo],
        "rolagens": rolagens,
        "registro": registro,
        "rodada": sala.rodada,
        "turno_combatente_id": turno if any(c.id == turno for c in iniciativa) else None,
        "iniciativa": iniciativa,
        # Um por papel: `_para` escolhe qual vai como `destaque`.
        "destaque_telao": await _destaque(db, acervo, sala.destaque_telao, imagens)
        if sala.modo_telao == ModoTelao.IMAGEM
        else None,
        "destaque_celulares": await _destaque_dos_celulares(db, acervo, sala, imagens),
    }


async def _para(db: AsyncSession, comum: dict, quem: Identidade) -> SessaoJogador | SessaoTelao:
    sala = await sala_de_jogo(db)
    comum = dict(comum)
    do_telao, dos_celulares = comum.pop("destaque_telao"), comum.pop("destaque_celulares")
    if quem.papel == Papel.TELAO:
        telao = {**comum, "modo": sala.modo_telao, "destaque": do_telao}
        return _montar(SessaoTelao, telao, None)
    comum["destaque"] = dos_celulares
    linha = await db.scalar(select(PersonagemDB).where(PersonagemDB.jogador_id == quem.jogador_id))
    meu = ler_personagem(linha) if linha else None
    if meu and meu.retrato_imagem_id:
        publicos = await ids_publicos(db)
        retrato = publicos.get(meu.retrato_imagem_id, meu.retrato_imagem_id)
        meu = meu.model_copy(update={"retrato_imagem_id": retrato})
    liberado = dados_virtuais_liberados(sala, meu.id if meu else None)
    return _montar(SessaoJogador, {**comum, "personagem": meu, "dados_virtuais": liberado}, None)


def dados_virtuais_liberados(sala: SessaoDB, personagem_id: str | None) -> bool:
    """Vale `porJogador[id]`, se houver; senão, `todos`."""
    virtuais = ler(DadosVirtuais, sala.dados_virtuais or {}) or DadosVirtuais()
    return virtuais.por_jogador.get(personagem_id or "", virtuais.todos)


async def visoes(
    db: AsyncSession, acervo: Acervo, quens: list[Identidade], avisos: Avisos | None = None
) -> list[SessaoMestre | SessaoJogador | SessaoTelao]:
    """Uma visão para cada identidade, montando uma vez só o que é comum.

    `avisos` junta o que não deu para ler (só quando há um mestre entre as identidades).
    """
    mestre = comum = None
    resultado = []
    for quem in quens:
        if quem.papel == Papel.MESTRE:
            mestre = mestre or await sessao_mestre(db, acervo, avisos)
            resultado.append(mestre)
        else:
            comum = comum or await _comum_publico(db, acervo)
            resultado.append(await _para(db, comum, quem))
    return resultado


async def personagem_de_fora(
    db: AsyncSession, acervo: Acervo, ficha: Personagem, jogador_id: str
) -> Personagem:
    """A própria ficha como sai pelo link externo: como no primeiro dia.

    Sem o que a mesa fez com ela (dano, condições, itens dados em teste) e só com o retrato
    que o próprio jogador enviou: as outras imagens são do mestre.
    """
    estado = None
    if ficha.finalizado and ficha.derivados:
        previa = calcular(ficha.escolhas, acervo.catalogo)
        estado = estado_inicial(ficha.escolhas, ficha.derivados, previa)
    retrato = None
    if ficha.retrato_imagem_id:
        imagem = await db.get(ImagemDB, ficha.retrato_imagem_id)
        if imagem and imagem.enviado_por == jogador_id:
            retrato = imagem.id
    return Personagem(
        id=ficha.id,
        jogador=ficha.jogador,
        retrato_imagem_id=retrato,
        finalizado=ficha.finalizado,
        escolhas=ficha.escolhas,
        derivados=ficha.derivados,
        estado=estado,
    )


async def visao_de_fora(db: AsyncSession, acervo: Acervo, quem: Identidade) -> SessaoJogador:
    """A sessão de quem monta a ficha de casa. Montada do zero: o que não está aqui não vai,
    nem o que o mestre já revelou ou rolou em testes."""
    assert quem.jogador_id is not None  # quem vem de fora é sempre um jogador
    sala = await sala_de_jogo(db)
    linha = await db.scalar(select(PersonagemDB).where(PersonagemDB.jogador_id == quem.jogador_id))
    meu = ler_personagem(linha) if linha else None
    return SessaoJogador(
        id=sala.id,
        rodada=0,
        turno_combatente_id=None,
        iniciativa=[],
        # Do grupo, só quem é quem: para não repetirem a mesma classe.
        grupo=[
            PersonagemResumo(
                id=p.id,
                nome=p.escolhas.nome,
                jogador=p.jogador,
                especie_id=p.escolhas.especie_id,
                classe_id=p.escolhas.classe_id,
            )
            for p in await personagens(db)
        ],
        personagem=await personagem_de_fora(db, acervo, meu, quem.jogador_id) if meu else None,
    )


async def sessao_publica(
    db: AsyncSession, acervo: Acervo, quem: Identidade
) -> SessaoJogador | SessaoTelao:
    return await _para(db, await _comum_publico(db, acervo), quem)
