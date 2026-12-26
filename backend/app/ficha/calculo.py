"""Cálculo da ficha de nível 1 ou 2 (SRD 5.2.1) e validação das escolhas.

Funções puras: recebem as escolhas e o catálogo de regras, não tocam em banco nem disco.
Escolha ilegal vira `erro`; escolha que falta vira `pendencia`. O que é ilegal é ignorado
no cálculo, para a prévia continuar funcionando durante a montagem.
"""

from collections import Counter
from dataclasses import dataclass, field
from functools import cached_property
from pathlib import Path

from app.content.carregar import Conteudo, carregar_conteudo
from app.schemas.api import Previa, Problema, VagaMagia
from app.schemas.base import Atributo, Atributos, Recarga, ValoresPorAtributo
from app.schemas.personagem import (
    Ataque,
    ConjuracaoDerivada,
    Derivados,
    EscolhasPersonagem,
    ItemInventario,
    MetodoAtributos,
    Proficiencias,
    UsoHabilidade,
)
from app.schemas.regras import (
    Antecedente,
    Arma,
    Armadura,
    CategoriaArma,
    CategoriaArmadura,
    CategoriaItem,
    Classe,
    Especie,
    GrupoEscolha,
    Item,
    ListaMagia,
    Maestria,
    Magia,
    MetodosAtributos,
    Opcao,
    Pericia,
    PropriedadeArma,
    Talento,
)

NIVEL_MAXIMO = 2
BONUS_PROFICIENCIA = 2  # níveis 1 a 4

NOMES_ATRIBUTOS = {
    "forca": "Força",
    "destreza": "Destreza",
    "constituicao": "Constituição",
    "inteligencia": "Inteligência",
    "sabedoria": "Sabedoria",
    "carisma": "Carisma",
}
TREINO_ARMADURA = {
    CategoriaArmadura.LEVE: "Armaduras leves",
    CategoriaArmadura.MEDIA: "Armaduras médias",
    CategoriaArmadura.PESADA: "Armaduras pesadas",
    CategoriaArmadura.ESCUDO: "Escudos",
}
NOMES_LISTAS = {
    "clerigo": "clérigo",
    "druida": "druida",
    "mago": "mago",
    "patrulheiro": "patrulheiro",
}


@dataclass(frozen=True)
class Catalogo:
    """Regras indexadas por id."""

    especies: dict[str, Especie]
    classes: dict[str, Classe]
    antecedentes: dict[str, Antecedente]
    talentos: dict[str, Talento]
    pericias: dict[str, Pericia]
    magias: dict[str, Magia]
    armas: dict[str, Arma]
    armaduras: dict[str, Armadura]
    itens: dict[str, Item]
    maestrias: dict[str, Maestria]
    atributos: MetodosAtributos

    @classmethod
    def de_conteudo(cls, conteudo: Conteudo) -> Catalogo:
        def indice(colecao: str) -> dict:
            return {objeto.id: objeto for objeto in conteudo.objetos(colecao)}

        colecoes = [c for c in cls.__dataclass_fields__ if c != "atributos"]
        return cls(**{c: indice(c) for c in colecoes}, atributos=conteudo.objetos("atributos")[0])

    @classmethod
    def de_pasta(cls, pasta: Path) -> Catalogo:
        conteudo, problemas = carregar_conteudo(pasta)
        if problemas:
            raise ValueError("\n".join(str(p) for p in problemas))
        return cls.de_conteudo(conteudo)

    @cached_property
    def grupos(self) -> dict[str, GrupoEscolha]:
        """Todos os grupos de escolha das regras."""
        caracteristicas = [t for e in self.especies.values() for t in e.tracos] + [
            c for classe in self.classes.values() for n in classe.niveis for c in n.caracteristicas
        ]
        donos = [*caracteristicas, *self.antecedentes.values(), *self.talentos.values()]
        return {grupo.id: grupo for dono in donos for grupo in dono.escolhas}

    def nome(self, id_: str) -> str:
        for colecao in (
            self.especies,
            self.classes,
            self.antecedentes,
            self.talentos,
            self.pericias,
            self.magias,
            self.armas,
            self.armaduras,
            self.itens,
        ):
            if id_ in colecao:
                return colecao[id_].nome
        return id_


@dataclass
class _Problemas:
    erros: list[Problema] = field(default_factory=list)
    pendencias: list[Problema] = field(default_factory=list)

    def erro(self, campo: str, mensagem: str) -> None:
        self.erros.append(Problema(campo=campo, mensagem=mensagem))

    def falta(self, campo: str, mensagem: str, quantidade: int | None = None) -> None:
        self.pendencias.append(Problema(campo=campo, mensagem=mensagem, quantidade=quantidade))


def modificador(valor: int) -> int:
    return (valor - 10) // 2


def _com_sinal(dado: str, bonus: int) -> str:
    if "d" not in dado:
        return str(max(0, int(dado) + bonus))
    return f"{dado}{bonus:+d}" if bonus else dado


def _metros(valor: float) -> str:
    return f"{valor:g}".replace(".", ",")


def _buscar(colecao: dict, id_: str | None, campo: str, artigo: str, p: _Problemas):
    if id_ is None:
        p.falta(campo, f"Escolha {artigo}.")
        return None
    if id_ not in colecao:
        p.erro(campo, f'A opção "{id_}" não existe.')
    return colecao.get(id_)


def _sem_repetir(ids: list[str], campo: str, cat: Catalogo, p: _Problemas) -> list[str]:
    for id_, vezes in Counter(ids).items():
        if vezes > 1:
            p.erro(campo, f"{cat.nome(id_)} foi escolhida mais de uma vez.")
    return list(dict.fromkeys(ids))


def _atributos(
    escolhas: EscolhasPersonagem,
    antecedente: Antecedente | None,
    cat: Catalogo,
    p: _Problemas,
) -> Atributos | None:
    base = {k: v for k, v in escolhas.atributos_base.model_dump().items() if v is not None}
    metodos = cat.atributos
    metodo = escolhas.metodo_atributos
    if metodo is None:
        p.falta("metodoAtributos", "Escolha como definir os atributos.")
    if len(base) < len(Atributo):
        p.falta("atributosBase", "Preencha os seis atributos.")

    if metodo == MetodoAtributos.CONJUNTO_PADRAO:
        sobra = Counter(base.values()) - Counter(metodos.conjunto_padrao)
        if sobra:
            conjunto = ", ".join(map(str, metodos.conjunto_padrao))
            p.erro("atributosBase", f"Use cada valor do conjunto padrão uma vez: {conjunto}.")
    elif metodo == MetodoAtributos.COMPRA_PONTOS:
        custos = metodos.compra_pontos.custos
        if any(v not in custos for v in base.values()):
            p.erro(
                "atributosBase",
                f"Na compra de pontos cada atributo vai de {min(custos)} a {max(custos)}.",
            )
        elif (gasto := sum(custos[v] for v in base.values())) > metodos.compra_pontos.pontos:
            p.erro(
                "atributosBase",
                f"A compra usa {gasto} pontos, mais que os {metodos.compra_pontos.pontos} pontos"
                " disponíveis.",
            )

    bonus = {k: v for k, v in escolhas.bonus_antecedente.model_dump().items() if v}
    if antecedente:
        permitidos = [a.value for a in antecedente.atributos]
        nomes = ", ".join(NOMES_ATRIBUTOS[a] for a in permitidos)
        valido = True
        for atributo in bonus:
            if atributo not in permitidos:
                p.erro(
                    "bonusAntecedente",
                    f"{antecedente.nome} não aumenta {NOMES_ATRIBUTOS[atributo]}; só {nomes}.",
                )
                valido = False
        total = sum(bonus.values())
        if any(v < 0 or v > 2 for v in bonus.values()) or total > 3:
            p.erro("bonusAntecedente", "Distribua +2 e +1, ou +1 nos três atributos.")
            valido = False
        elif total < 3:
            p.falta("bonusAntecedente", f"Distribua os bônus do antecedente entre {nomes}.")
        if not valido:
            bonus = {}

    if len(base) < len(Atributo):
        return None
    # Sem antecedente não há como saber de onde vêm os bônus.
    return Atributos(**{k: v + (bonus.get(k, 0) if antecedente else 0) for k, v in base.items()})


def _escolhas_dos_grupos(
    grupos: list[GrupoEscolha], escolhas: EscolhasPersonagem, p: _Problemas
) -> dict[str, list[Opcao]]:
    resultado = {}
    for grupo in grupos:
        campo = f"opcoes.{grupo.id}"
        por_id = {o.id: o for o in grupo.opcoes}
        ids = escolhas.opcoes.get(grupo.id, [])
        validas = []
        for id_ in ids:
            if id_ not in por_id:
                p.erro(campo, f'"{id_}" não é uma opção de {grupo.nome}.')
            elif por_id[id_] in validas:
                p.erro(campo, f"{por_id[id_].nome} foi escolhida mais de uma vez.")
            else:
                validas.append(por_id[id_])
        if len(validas) > grupo.quantidade:
            p.erro(campo, f"{grupo.nome}: escolha só {grupo.quantidade}.")
        elif len(validas) < grupo.quantidade:
            faltam = grupo.quantidade - len(validas)
            p.falta(campo, f"{grupo.nome}: escolha {faltam}.", faltam)
        resultado[grupo.id] = validas[: grupo.quantidade]
    return resultado


@dataclass
class _Vaga:
    lista: ListaMagia
    quantidade: int
    do_grimorio: bool = False
    talento: str | None = None


def _distribuir(
    escolhidas: list[str], vagas: list[_Vaga], cabe
) -> tuple[dict[str, int], list[str]]:
    """Casa cada magia com uma vaga (caminhos aumentantes): {magia: vaga} e as que sobraram."""
    unidades = [i for i, vaga in enumerate(vagas) for _ in range(vaga.quantidade)]
    dona: dict[int, str] = {}

    def tentar(magia: str, visitadas: set[int]) -> bool:
        possiveis = [
            unidade
            for unidade, indice in enumerate(unidades)
            if unidade not in visitadas and cabe(magia, vagas[indice])
        ]
        # Vaga livre primeiro: as primeiras magias ficam com a classe (as primeiras vagas).
        for unidade in sorted(possiveis, key=lambda u: u in dona):
            visitadas.add(unidade)
            if unidade not in dona or tentar(dona[unidade], visitadas):
                dona[unidade] = magia
                return True
        return False

    sobraram = [magia for magia in escolhidas if not tentar(magia, set())]
    return {magia: unidades[unidade] for unidade, magia in dona.items()}, sobraram


def _conferir_magias(
    campo: str,
    escolhidas: list[str],
    vagas: list[_Vaga],
    circulo: int,
    grimorio: list[str],
    sempre: list[str],
    cat: Catalogo,
    p: _Problemas,
    sem_classe: bool,
) -> dict[str, _Vaga]:
    tipo = "truque" if circulo == 0 else "magia"

    def nas_listas(magia: str, vaga: _Vaga) -> bool:
        return vaga.lista in {c.value for c in cat.magias[magia].classes}

    def cabe(magia: str, vaga: _Vaga) -> bool:
        return nas_listas(magia, vaga) and (not vaga.do_grimorio or magia in grimorio)

    validas = []
    for id_ in _sem_repetir(escolhidas, campo, cat, p):
        magia = cat.magias.get(id_)
        if magia is None:
            p.erro(campo, f'A magia "{id_}" não existe.')
        elif magia.circulo != circulo:
            esperado = "um truque" if circulo == 0 else "uma magia de 1º círculo"
            p.erro(campo, f"{magia.nome} não é {esperado}.")
        elif circulo and id_ in sempre:
            p.erro(campo, f"{magia.nome} já está sempre preparada: escolha outra.")
        else:
            validas.append(id_)
    destino, sobraram = _distribuir(validas, vagas, cabe)
    # Sem classe escolhida, o que sobra ainda pode caber nas vagas dela.
    for id_ in [] if sem_classe else sobraram:
        nome = cat.magias[id_].nome
        possiveis = [v for v in vagas if nas_listas(id_, v)]
        if vagas and not possiveis:
            listas = ", ".join(dict.fromkeys(NOMES_LISTAS[v.lista] for v in vagas))
            p.erro(campo, f"{nome} não está nas listas que você pode usar ({listas}).")
        elif possiveis and not any(cabe(id_, v) for v in possiveis):
            p.erro(campo, f"{nome} precisa estar no seu grimório.")
        elif id_ not in grimorio and any(v.do_grimorio for v in possiveis):
            # Só as vagas do talento aceitam uma magia de fora, e já estão ocupadas.
            de_fora = sum(v.quantidade for v in possiveis if not v.do_grimorio)
            p.erro(
                campo,
                f"{nome} não está no seu grimório. As magias preparadas do mago vêm dele; de"
                f" fora, só {de_fora} (pelo talento Iniciado em Magia). Desmarque {nome}.",
            )
        else:
            p.erro(campo, f"{nome} não cabe: você já escolheu o máximo que a ficha permite.")
    faltam = sum(v.quantidade for v in vagas) - len(destino)
    if faltam > 0:
        p.falta(campo, f"Escolha mais {faltam} {tipo}(s).", faltam)
    return {magia: vagas[indice] for magia, indice in destino.items()}


def _proficiente_na_arma(arma: Arma, proficiencias: list[str]) -> bool:
    leve_ou_acuidade = {PropriedadeArma.ACUIDADE, PropriedadeArma.LEVE} & set(arma.propriedades)
    if arma.categoria == CategoriaArma.SIMPLES:
        return "Armas simples" in proficiencias
    return "Armas marciais" in proficiencias or (
        "Armas marciais com Acuidade ou Leve" in proficiencias and bool(leve_ou_acuidade)
    )


def _inventario(
    escolhas: EscolhasPersonagem,
    classe: Classe | None,
    antecedente: Antecedente | None,
    kit: Opcao | None,
    cat: Catalogo,
    p: _Problemas,
) -> tuple[list[ItemInventario], int]:
    quantidades: dict[str, int] = {}
    ouro = 0
    for campo, dono, opcoes, escolhida in (
        (
            "equipamentoClasse",
            classe,
            classe.equipamento_inicial if classe else [],
            escolhas.equipamento_classe,
        ),
        (
            "equipamentoAntecedente",
            antecedente,
            antecedente.equipamento if antecedente else [],
            escolhas.equipamento_antecedente,
        ),
    ):
        if dono is None or not opcoes:
            continue
        opcao = next((o for o in opcoes if o.id == escolhida), None)
        if escolhida is None:
            p.falta(campo, f"Escolha o equipamento de {dono.nome}.")
        elif opcao is None:
            p.erro(campo, f'A opção "{escolhida}" não existe no equipamento de {dono.nome}.')
        else:
            ouro += opcao.pecas_de_ouro
            for item in opcao.itens:
                quantidades[item.item_id] = quantidades.get(item.item_id, 0) + item.quantidade
    itens = []
    for id_, quantidade in quantidades.items():
        nome = kit.nome if id_ == "kit-de-jogo" and kit else cat.nome(id_)
        itens.append(ItemInventario(item_id=id_, nome=nome, quantidade=quantidade))
    return itens, ouro


def _ataques(
    inventario: list[ItemInventario],
    mods: dict[str, int],
    proficiencias: list[str],
    estilos: set[str],
    maestrias: set[str],
    classe: Classe,
    cat: Catalogo,
) -> list[Ataque]:
    ataques = []
    for item in inventario:
        arma = cat.armas.get(item.item_id or "")
        if arma is None:
            continue
        propriedades = set(arma.propriedades)
        if arma.a_distancia:
            mod = mods["destreza"]
        elif PropriedadeArma.ACUIDADE in propriedades:
            mod = max(mods["forca"], mods["destreza"])
        else:
            mod = mods["forca"]
        bonus = mod
        if _proficiente_na_arma(arma, proficiencias):
            bonus += BONUS_PROFICIENCIA
        notas = []
        if arma.a_distancia and "arqueria" in estilos:
            bonus += 2
            notas.append("Já inclui +2 de Arqueria.")
        if PropriedadeArma.DUAS_MAOS in propriedades:
            notas.append("Duas mãos.")
        if PropriedadeArma.LEVE in propriedades:
            notas.append("Leve.")
        if arma.dano_versatil:
            notas.append(f"Com as duas mãos: {_com_sinal(arma.dano_versatil, mod)}.")
        if arma.alcance:
            tipo = "Alcance" if arma.a_distancia else "Arremesso"
            curto, longo = arma.alcance.normal_metros, arma.alcance.longo_metros
            notas.append(f"{tipo} {_metros(curto)}/{_metros(longo)} m.")
        if "luta-com-armas-grandes" in estilos and not arma.a_distancia:
            if propriedades & {PropriedadeArma.DUAS_MAOS, PropriedadeArma.VERSATIL}:
                notas.append("Com as duas mãos, 1 e 2 no dado de dano viram 3.")
        if "luta-com-duas-armas" in estilos and PropriedadeArma.LEVE in propriedades:
            notas.append(f"No ataque extra, também soma {mod:+d} no dano.")
        finesse = arma.a_distancia or PropriedadeArma.ACUIDADE in propriedades
        if classe.id == "ladino" and finesse:
            notas.append("Ataque Furtivo: +1d6.")
        if classe.id == "barbaro" and not arma.a_distancia and mod == mods["forca"]:
            notas.append("Em Fúria: +2 no dano.")
        if arma.id in maestrias:
            maestria = cat.maestrias[arma.maestria_id]
            notas.append(f"{maestria.nome}: {maestria.resumo}")
        ataques.append(
            Ataque(
                nome=arma.nome,
                bonus=bonus,
                dano=_com_sinal(arma.dano, mod),
                tipo_dano=arma.tipo_dano,
                observacao=" ".join(notas),
            )
        )
    return ataques


def calcular(escolhas: EscolhasPersonagem, cat: Catalogo) -> Previa:
    """Devolve os derivados (quando possível), o inventário inicial e os problemas."""
    p = _Problemas()
    if not escolhas.nome.strip():
        p.falta("nome", "Dê um nome ao personagem.")
    nivel = min(escolhas.nivel, NIVEL_MAXIMO)
    if escolhas.nivel > NIVEL_MAXIMO:
        p.erro("nivel", "Só os níveis 1 e 2 são aceitos.")
    especie = _buscar(cat.especies, escolhas.especie_id, "especieId", "a espécie", p)
    classe = _buscar(cat.classes, escolhas.classe_id, "classeId", "a classe", p)
    antecedente = _buscar(
        cat.antecedentes, escolhas.antecedente_id, "antecedenteId", "o antecedente", p
    )
    if especie:
        if escolhas.tamanho and escolhas.tamanho not in especie.tamanhos:
            p.erro("tamanho", f"{especie.nome} não pode ter esse tamanho.")
        elif not escolhas.tamanho and len(especie.tamanhos) > 1:
            p.falta("tamanho", "Escolha o tamanho.")
    atributos = _atributos(escolhas, antecedente, cat, p)

    niveis = [n for n in classe.niveis if n.nivel <= nivel] if classe else []
    do_nivel = niveis[-1] if niveis else None
    caracteristicas = [c for n in niveis for c in n.caracteristicas]
    tracos = especie.tracos if especie else []

    # Grupos de escolha: primeiro os de antecedente, espécie e classe; depois os dos
    # talentos que esses grupos (e o antecedente) concederem.
    grupos = [
        *(antecedente.escolhas if antecedente else []),
        *(g for t in tracos for g in t.escolhas),
        *(g for c in caracteristicas for g in c.escolhas),
    ]
    escolhidas = _escolhas_dos_grupos(grupos, escolhas, p)
    talentos = [antecedente.talento_id] if antecedente else []
    estilos: set[str] = set()
    for id_grupo, opcoes in escolhidas.items():
        if not id_grupo.endswith(("-talento", "-estilo")):
            continue
        for opcao in opcoes:
            if id_grupo.endswith("-estilo"):
                estilos.add(opcao.id)
            if opcao.id not in cat.talentos:
                continue
            if opcao.id in talentos and not cat.talentos[opcao.id].repetivel:
                p.erro(f"opcoes.{id_grupo}", f"Você já tem o talento {opcao.nome}.")
            elif opcao.id in talentos:
                p.erro(f"opcoes.{id_grupo}", f"Você já tem {opcao.nome}: escolha outra lista.")
            else:
                talentos.append(opcao.id)
    grupos_de_talento = [g for t in talentos for g in cat.talentos[t].escolhas]
    escolhidas |= _escolhas_dos_grupos(grupos_de_talento, escolhas, p)
    ids_de_grupos = {g.id for g in [*grupos, *grupos_de_talento]}
    # Antes das três escolhas, um grupo ou talento pode vir da que ainda falta.
    origem_completa = None not in (
        escolhas.especie_id,
        escolhas.classe_id,
        escolhas.antecedente_id,
    )
    for id_grupo, ids in escolhas.opcoes.items():
        if ids and id_grupo not in ids_de_grupos and origem_completa:
            p.erro(f"opcoes.{id_grupo}", "Essa escolha não se aplica a esta ficha.")
    for id_ in escolhas.talentos:
        if id_ not in talentos and origem_completa:
            p.erro("talentos", f"Nenhuma escolha sua concede o talento {cat.nome(id_)}.")
    opcoes = [o for lista in escolhidas.values() for o in lista]
    ids_opcoes = {o.id for o in opcoes}

    # Perícias e ferramentas
    pericias: list[str] = list(antecedente.pericias) if antecedente else []
    ferramentas: list[str] = list(classe.proficiencias_ferramentas) if classe else []
    kit = None
    if antecedente:
        if antecedente.escolhas:
            kit = next(iter(escolhidas.get(antecedente.escolhas[0].id, [])), None)
            ferramentas += [kit.nome] if kit else []
        else:
            ferramentas.append(antecedente.ferramenta)
    if classe:
        permitidas = classe.pericias.opcoes
        da_classe = _sem_repetir(escolhas.pericias, "pericias", cat, p)
        validas = 0
        for id_ in da_classe:
            if id_ not in permitidas:
                p.erro("pericias", f"{cat.nome(id_)} não está na lista de {classe.nome}.")
            elif id_ in pericias:
                p.erro("pericias", f"{cat.nome(id_)} já vem do antecedente; escolha outra.")
            else:
                pericias.append(id_)
                validas += 1
        faltam = classe.pericias.quantidade - validas
        if len(da_classe) > classe.pericias.quantidade:
            p.erro("pericias", f"{classe.nome} escolhe {classe.pericias.quantidade} perícias.")
        elif faltam > 0:
            p.falta("pericias", f"Escolha mais {faltam} perícia(s) de {classe.nome}.", faltam)
    for id_grupo, lista in escolhidas.items():
        if not id_grupo.endswith(("-pericia", "-proficiencia")):
            continue
        for opcao in lista:
            destino = pericias if opcao.id in cat.pericias else ferramentas
            valor = opcao.id if opcao.id in cat.pericias else opcao.nome
            if valor in destino:
                p.erro(f"opcoes.{id_grupo}", f"Você já tem proficiência em {opcao.nome}.")
            else:
                destino.append(valor)

    especializacoes: list[str] = []
    for id_grupo, lista in escolhidas.items():
        if not id_grupo.endswith("-especializacao"):
            continue
        for opcao in lista:
            if opcao.id not in pericias:
                # A proficiência ainda pode vir de uma escolha que falta.
                if origem_completa:
                    p.erro(
                        f"opcoes.{id_grupo}",
                        f"Especialização em {opcao.nome} exige proficiência nessa perícia.",
                    )
            elif opcao.id in especializacoes:
                p.erro(f"opcoes.{id_grupo}", f"Você já tem Especialização em {opcao.nome}.")
            else:
                especializacoes.append(opcao.id)
    for id_ in escolhas.especializacoes:
        if id_ not in especializacoes and origem_completa:
            p.erro("especializacoes", f"Nenhuma escolha sua dá Especialização em {cat.nome(id_)}.")

    # Armas e armaduras
    armas_prof = list(classe.proficiencias_armas) if classe else []
    armaduras_prof = list(classe.proficiencias_armaduras) if classe else []
    if "protetor" in ids_opcoes:
        armas_prof.append("Armas marciais")
        armaduras_prof.append("Armaduras pesadas")

    quantidade = do_nivel.maestrias_arma if do_nivel else 0
    maestrias = []
    for id_ in _sem_repetir(escolhas.maestrias_arma, "maestriasArma", cat, p):
        arma = cat.armas.get(id_)
        if arma is None:
            p.erro("maestriasArma", f'A arma "{id_}" não existe.')
        elif escolhas.classe_id is None:
            continue
        elif not classe or not quantidade:
            p.erro("maestriasArma", "Sua classe não usa Maestria em Arma.")
        elif classe.id == "barbaro" and arma.a_distancia:
            p.erro("maestriasArma", f"A maestria do bárbaro é só corpo a corpo: {arma.nome}.")
        elif not _proficiente_na_arma(arma, armas_prof):
            p.erro("maestriasArma", f"Você não tem proficiência com {arma.nome}.")
        else:
            maestrias.append(id_)
    if len(maestrias) > quantidade:
        p.erro("maestriasArma", f"Escolha só {quantidade} armas para a Maestria.")
    elif len(maestrias) < quantidade:
        faltam = quantidade - len(maestrias)
        p.falta("maestriasArma", f"Escolha mais {faltam} arma(s).", faltam)

    inventario, ouro = _inventario(escolhas, classe, antecedente, kit, cat, p)

    # Magias
    concedidas = list(
        dict.fromkeys(
            m
            for dono in [*tracos, *opcoes, *caracteristicas]
            for m in dono.magias
            if m in cat.magias
        )
    )
    iniciados = [t for t in talentos if t.startswith("iniciado-em-magia-")]
    truques: list[_Vaga] = []
    preparadas: list[_Vaga] = []
    lista_classe = ListaMagia(classe.id) if classe and classe.id in NOMES_LISTAS else None
    if lista_classe and do_nivel:
        extra = 1 if "taumaturgo" in ids_opcoes else 0
        if do_nivel.truques:
            truques.append(_Vaga(lista_classe, do_nivel.truques + extra))
        if do_nivel.magias_preparadas:
            preparadas.append(
                _Vaga(lista_classe, do_nivel.magias_preparadas, lista_classe == ListaMagia.MAGO)
            )
    if "guerreiro-druidico" in ids_opcoes:
        truques.append(_Vaga(ListaMagia.DRUIDA, 2))
    for talento in iniciados:
        lista = ListaMagia(talento.removeprefix("iniciado-em-magia-"))
        truques.append(_Vaga(lista, 2, talento=talento))
        preparadas.append(_Vaga(lista, 1, talento=talento))

    grimorio = _sem_repetir(escolhas.grimorio, "grimorio", cat, p)
    no_grimorio = do_nivel.magias_grimorio if do_nivel else 0
    if grimorio and not no_grimorio and escolhas.classe_id is not None:
        p.erro("grimorio", "Só o mago tem grimório.")
    elif no_grimorio:
        for id_ in grimorio:
            magia = cat.magias.get(id_)
            if magia is None or magia.circulo != 1 or "mago" not in magia.classes:
                nome = magia.nome if magia else id_
                p.erro("grimorio", f"{nome} não é uma magia de 1º círculo de mago.")
        if len(grimorio) > no_grimorio:
            p.erro("grimorio", f"O grimório tem {no_grimorio} magias neste nível.")
        elif len(grimorio) < no_grimorio:
            faltam = no_grimorio - len(grimorio)
            p.falta("grimorio", f"Escolha mais {faltam} magia(s).", faltam)

    sem_classe = escolhas.classe_id is None
    truques_das_vagas = _conferir_magias(
        "truques", escolhas.truques, truques, 0, grimorio, concedidas, cat, p, sem_classe
    )
    das_vagas = _conferir_magias(
        "magias", escolhas.magias, preparadas, 1, grimorio, concedidas, cat, p, sem_classe
    )

    # Quem dá cada magia ("classe", "especie" ou o id do talento): decide o atributo dela.
    da_especie = {
        dono.id for t in tracos for dono in [t, *(o for g in t.escolhas for o in g.opcoes)]
    }
    origens: dict[str, list[str]] = {}
    for dono in [*tracos, *opcoes, *caracteristicas]:
        for magia in dono.magias:
            origens.setdefault(magia, []).append("especie" if dono.id in da_especie else "classe")
    for magia, vaga in [*truques_das_vagas.items(), *das_vagas.items()]:
        origens.setdefault(magia, []).append(vaga.talento or "classe")
    for magia in grimorio:
        origens.setdefault(magia, ["classe"])

    derivados = None
    if especie and classe and antecedente and atributos and escolhas.nivel <= NIVEL_MAXIMO:
        derivados = _derivados(
            nivel=nivel,
            especie=especie,
            classe=classe,
            atributos=atributos,
            talentos=talentos,
            estilos=estilos,
            escolhidas=escolhidas,
            ids_opcoes=ids_opcoes,
            proficiencias=Proficiencias(
                pericias=pericias,
                especializacoes=especializacoes,
                armas=list(dict.fromkeys(armas_prof)),
                armaduras=list(dict.fromkeys(armaduras_prof)),
                ferramentas=list(dict.fromkeys(ferramentas)),
            ),
            inventario=inventario,
            maestrias=set(maestrias),
            concedidas=concedidas,
            origens=origens,
            iniciadas={m: v.talento for m, v in das_vagas.items() if v.talento},
            equipados=set(escolhas.equipados),
            cat=cat,
        )
    return Previa(
        derivados=derivados,
        erros=p.erros,
        pendencias=p.pendencias,
        inventario=inventario,
        pecas_de_ouro=ouro,
        vagas_magia=[
            VagaMagia(lista=v.lista, circulo=circulo, quantidade=v.quantidade, talento=v.talento)
            for circulo, vagas in enumerate((truques, preparadas))
            for v in vagas
        ],
    )


def _derivados(
    *,
    nivel: int,
    especie: Especie,
    classe: Classe,
    atributos: Atributos,
    talentos: list[str],
    estilos: set[str],
    escolhidas: dict[str, list[Opcao]],
    ids_opcoes: set[str],
    proficiencias: Proficiencias,
    inventario: list[ItemInventario],
    maestrias: set[str],
    concedidas: list[str],
    origens: dict[str, list[str]],
    iniciadas: dict[str, str],
    equipados: set[str],
    cat: Catalogo,
) -> Derivados:
    """Também marca em `inventario` o que começa equipado.

    Se `equipados` vier preenchido e tudo nele estiver no inventário, vale ele. Senão:
    a armadura e o escudo que entram na CA, o foco de conjuração e uma só arma, a de
    melhor ataque (no empate, as de Maestria e depois a ordem do inventário). Com
    escudo, a arma não pode ser de duas mãos.
    """
    valores = atributos.model_dump()
    mods = {nome: modificador(valor) for nome, valor in valores.items()}
    caracteristicas = [c for n in classe.niveis if n.nivel <= nivel for c in n.caracteristicas]
    ids_tracos = {t.id for t in especie.tracos}
    ids_caracteristicas = {c.id for c in caracteristicas}

    faces = classe.dado_de_vida.faces
    pv = max(1, faces + mods["constituicao"])
    pv += (nivel - 1) * max(1, faces // 2 + 1 + mods["constituicao"])
    if "anao-robustez" in ids_tracos:
        pv += nivel

    # CA: a melhor entre sem armadura e com a armadura do inventário.
    treinos = proficiencias.armaduras
    pecas = [
        (item, cat.armaduras[item.item_id])
        for item in inventario
        if item.item_id in cat.armaduras
        and TREINO_ARMADURA[cat.armaduras[item.item_id].categoria] in treinos
    ]
    ca = 10 + mods["destreza"]
    if "barbaro-defesa-sem-armadura" in ids_caracteristicas:
        ca += mods["constituicao"]
    vestida = None
    for item, armadura in pecas:
        if armadura.categoria == CategoriaArmadura.ESCUDO:
            continue
        valor = armadura.ca
        if armadura.soma_destreza:
            teto = armadura.maximo_destreza
            valor += mods["destreza"] if teto is None else min(mods["destreza"], teto)
        valor += 1 if "defesa" in estilos else 0
        if valor > ca:
            ca, vestida = valor, (item, armadura)
    # `equipados` vale só se tudo nele estiver no inventário; aí o escudo guardado não conta.
    escolhidos = equipados if equipados <= {i.item_id for i in inventario} else set()
    escudo = next((par for par in pecas if par[1].categoria == CategoriaArmadura.ESCUDO), None)
    if escudo and escolhidos and escudo[0].item_id not in escolhidos:
        escudo = None
    if escudo:
        ca += escudo[1].ca

    deslocamento = especie.deslocamento_metros
    if "elfo-silvestre" in ids_opcoes:
        deslocamento = 10.5
    if vestida and (minima := vestida[1].forca_minima) and valores["forca"] < minima:
        deslocamento -= 3

    foco = next(
        (
            i
            for i in inventario
            if (item := cat.itens.get(i.item_id or ""))
            and (item.categoria == CategoriaItem.FOCO or item.id == "grimorio")
        ),
        None,
    )
    # Na mão: ver a regra na docstring.
    ataques = _ataques(inventario, mods, proficiencias.armas, estilos, maestrias, classe, cat)
    no_inicio = {i.item_id for i in inventario}
    outras = [
        ItemInventario(item_id=a.id, nome=a.nome)
        for a in cat.armas.values()
        if a.id not in no_inicio
    ]
    ataques_outras = _ataques(outras, mods, proficiencias.armas, estilos, maestrias, classe, cat)
    if escolhidos:
        for item in inventario:
            item.equipado = item.item_id in escolhidos
    else:
        armas = [i for i in inventario if i.item_id in cat.armas]
        candidatas = [
            (ataque.bonus, item.item_id in maestrias, item)
            for item, ataque in zip(armas, ataques, strict=True)
            if not (
                escudo and PropriedadeArma.DUAS_MAOS in cat.armas[item.item_id or ""].propriedades
            )
        ]
        arma = max(candidatas, key=lambda c: c[:2])[2] if candidatas else None
        for item in (vestida and vestida[0], escudo and escudo[0], arma, foco):
            if item:
                item.equipado = True

    salvaguardas = {
        nome: mod + (BONUS_PROFICIENCIA if nome in classe.salvaguardas else 0)
        for nome, mod in mods.items()
    }
    pericias = {}
    for id_, pericia in cat.pericias.items():
        total = mods[pericia.atributo.value]
        total += BONUS_PROFICIENCIA if id_ in proficiencias.pericias else 0
        total += BONUS_PROFICIENCIA if id_ in proficiencias.especializacoes else 0
        if "taumaturgo" in ids_opcoes and id_ in ("arcanismo", "religiao"):
            total += max(1, mods["sabedoria"])
        pericias[id_] = total

    def conjuracao(atributo: Atributo) -> ConjuracaoDerivada:
        mod = mods[atributo.value] + BONUS_PROFICIENCIA
        return ConjuracaoDerivada(atributo=atributo, cd=8 + mod, bonus_ataque=mod)

    def escolhido(grupo: str) -> Atributo | None:
        return next((Atributo(o.id) for o in escolhidas.get(grupo, [])), None)

    # O atributo de cada fonte de magia, na ordem que define o principal.
    da_fonte = {"classe": classe.atributo_conjuracao} | {
        t: escolhido(f"{t}-atributo") for t in talentos if t.startswith("iniciado-em-magia-")
    }
    tem_magia_de_especie = any(t.magias for t in especie.tracos) or any(
        o.magias for t in especie.tracos for g in t.escolhas for o in g.opcoes
    )
    if tem_magia_de_especie:
        da_fonte["especie"] = next(
            (
                escolhido(g.id)
                for t in especie.tracos
                for g in t.escolhas
                if g.id.endswith("-atributo")
            ),
            None,
        )
    usados = list(dict.fromkeys(f for f in da_fonte.values() if f))

    # Magia que vem de duas fontes: vale a de melhor número.
    das_magias = {
        magia: conjuracao(max(atributos_dela, key=lambda a: mods[a.value]))
        for magia, fontes in origens.items()
        if (atributos_dela := [a for f in fontes if (a := da_fonte.get(f))])
    }

    usos = [
        UsoHabilidade(
            id=c.id,
            nome=(f"{cat.nome(c.magias[0])} sem gastar espaço" if c.magias else c.nome),
            **c.usos.model_dump(),
        )
        for c in [*caracteristicas, *especie.tracos]
        if c.usos
    ]
    if "gnomo-do-bosque" in ids_opcoes:
        # Falar com Animais de graça: usos iguais à proficiência (SRD p. 85).
        usos.append(
            UsoHabilidade(
                id="gnomo-do-bosque",
                nome=f"{cat.nome('falar-com-animais')} sem gastar espaço",
                maximo=BONUS_PROFICIENCIA,
                recupera=Recarga.DESCANSO_LONGO,
            )
        )
    usos += [
        UsoHabilidade(
            id=talento,
            nome=f"{cat.nome(magia)} sem gastar espaço",
            maximo=1,
            recupera=Recarga.DESCANSO_LONGO,
        )
        for magia, talento in iniciadas.items()
    ]

    principal = conjuracao(usados[0]) if usados else None
    # Quando toda magia usa o principal, o mapa não acrescenta nada.
    so_o_principal = all(das_magias.get(magia) == principal for magia in origens)

    do_nivel = [n for n in classe.niveis if n.nivel <= nivel][-1]
    return Derivados(
        atributos=atributos,
        modificadores=ValoresPorAtributo(**mods),
        bonus_proficiencia=BONUS_PROFICIENCIA,
        pv_maximo=pv,
        ca=ca,
        iniciativa=mods["destreza"] + (BONUS_PROFICIENCIA if "alerta" in talentos else 0),
        deslocamento_metros=deslocamento,
        salvaguardas=ValoresPorAtributo(**salvaguardas),
        pericias=pericias,
        percepcao_passiva=10 + pericias["percepcao"],
        ataques=ataques,
        ataques_outras_armas=ataques_outras,
        conjuracao=principal,
        outras_conjuracoes=[conjuracao(a) for a in usados[1:]],
        espacos_magia=do_nivel.espacos_magia,
        usos=usos,
        proficiencias=proficiencias,
        magias_concedidas=concedidas,
        conjuracao_das_magias=None if so_o_principal else das_magias,
    )
