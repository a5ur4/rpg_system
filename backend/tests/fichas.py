"""Fichas de teste (dados próprios) e um preenchedor de escolhas legais."""

from app.ficha.calculo import Catalogo, calcular
from app.schemas.personagem import EscolhasPersonagem


def _atributos(*valores: int) -> dict:
    nomes = ["forca", "destreza", "constituicao", "inteligencia", "sabedoria", "carisma"]
    return dict(zip(nomes, valores, strict=True))


def _ficha(especie, classe, antecedente, metodo, atributos, bonus, **resto) -> dict:
    return {
        "nome": f"Teste {classe}",
        "nivel": 2,
        "especieId": especie,
        "classeId": classe,
        "antecedenteId": antecedente,
        "metodoAtributos": metodo,
        "atributosBase": atributos,
        "bonusAntecedente": bonus,
        "opcoes": {},
        "equipamentoClasse": "a",
        "equipamentoAntecedente": "a",
    } | resto


FICHAS = {
    "barbaro": _ficha(
        "anao",
        "barbaro",
        "soldado",
        "compra-pontos",
        _atributos(15, 14, 15, 8, 10, 8),
        {"forca": 2, "constituicao": 1},
        pericias=["percepcao", "sobrevivencia"],
        maestriasArma=["machado-grande", "machadinha"],
        opcoes={"soldado-kit-de-jogo": ["kit-de-jogo-dados"]},
    ),
    "clerigo": _ficha(
        "gnomo",
        "clerigo",
        "acolito",
        "conjunto-padrao",
        _atributos(14, 8, 13, 10, 15, 12),
        {"sabedoria": 2, "inteligencia": 1},
        pericias=["medicina", "persuasao"],
        truques=["chama-sagrada", "orientacao", "luz", "taumaturgia", "remendar"],
        magias=[
            "bencao",
            "palavra-curativa",
            "raio-guiador",
            "escudo-da-fe",
            "comando",
            "curar-ferimentos",
        ],
        opcoes={
            "gnomo-linhagem": ["gnomo-do-bosque"],
            "gnomo-atributo": ["sabedoria"],
            "clerigo-ordem": ["protetor"],
            "iniciado-em-magia-clerigo-atributo": ["sabedoria"],
        },
    ),
    "guerreiro": _ficha(
        "golias",
        "guerreiro",
        "criminoso",
        "rolagem",
        _atributos(16, 12, 15, 10, 13, 9),
        {"destreza": 1, "constituicao": 1, "inteligencia": 1},
        pericias=["percepcao", "atletismo"],
        maestriasArma=["espada-grande", "mangual", "azagaia"],
        opcoes={"golias-dom": ["queimadura-de-fogo"], "guerreiro-estilo": ["defesa"]},
    ),
    "ladino": _ficha(
        "tiferino",
        "ladino",
        "sabio",
        "compra-pontos",
        _atributos(8, 15, 14, 13, 12, 10),
        {"constituicao": 1, "inteligencia": 1, "sabedoria": 1},
        tamanho="pequeno",
        pericias=["percepcao", "acrobacia", "furtividade", "prestidigitacao"],
        maestriasArma=["adaga", "arco-curto"],
        truques=["luz", "maos-magicas"],
        magias=["armadura-arcana"],
        opcoes={
            "tiferino-legado": ["legado-infernal"],
            "tiferino-atributo": ["carisma"],
            "iniciado-em-magia-mago-atributo": ["inteligencia"],
            "ladino-especializacao": ["furtividade", "percepcao"],
        },
    ),
    "mago": _ficha(
        "elfo",
        "mago",
        "acolito",
        "conjunto-padrao",
        _atributos(8, 14, 13, 15, 12, 10),
        {"inteligencia": 2, "sabedoria": 1},
        pericias=["arcanismo", "investigacao"],
        truques=["raio-de-fogo", "luz", "maos-magicas", "orientacao", "chama-sagrada"],
        magias=[
            "misseis-magicos",
            "escudo-arcano",
            "armadura-arcana",
            "sono",
            "graxa",
            "curar-ferimentos",
        ],
        grimorio=[
            "misseis-magicos",
            "escudo-arcano",
            "armadura-arcana",
            "sono",
            "graxa",
            "queda-suave",
            "detectar-magia",
            "maos-flamejantes",
        ],
        opcoes={
            "elfo-linhagem": ["drow"],
            "elfo-atributo": ["inteligencia"],
            "elfo-sentidos-pericia": ["percepcao"],
            "iniciado-em-magia-clerigo-atributo": ["sabedoria"],
            "mago-especializacao": ["arcanismo"],
        },
    ),
    "patrulheiro": _ficha(
        "draconato",
        "patrulheiro",
        "criminoso",
        "compra-pontos",
        _atributos(10, 15, 14, 8, 15, 8),
        {"destreza": 2, "constituicao": 1},
        pericias=["natureza", "percepcao", "sobrevivencia"],
        maestriasArma=["arco-longo", "cimitarra"],
        truques=["orientacao", "fagulha-estelar"],
        magias=["curar-ferimentos", "bom-fruto", "salto"],
        opcoes={
            "draconato-ancestral": ["dragao-vermelho"],
            "patrulheiro-estilo": ["guerreiro-druidico"],
            "patrulheiro-especializacao": ["percepcao"],
        },
    ),
    "guerreiro-nivel-1": _ficha(
        "humano",
        "guerreiro",
        "sabio",
        "conjunto-padrao",
        _atributos(8, 15, 14, 10, 13, 12),
        {"constituicao": 2, "inteligencia": 1},
        nivel=1,
        tamanho="medio",
        equipamentoClasse="b",
        pericias=["acrobacia", "intimidacao"],
        maestriasArma=["arco-longo", "cimitarra", "espada-curta"],
        truques=["luz", "maos-magicas"],
        magias=["armadura-arcana"],
        opcoes={
            "humano-pericia": ["persuasao"],
            "humano-talento": ["habilidoso"],
            "habilidoso-proficiencia": ["kit-de-herbalismo", "natureza", "medicina"],
            "guerreiro-estilo": ["arqueria"],
            "iniciado-em-magia-mago-atributo": ["inteligencia"],
        },
    ),
}


def escolhas_completas(
    catalogo: Catalogo,
    especie: str,
    classe: str,
    antecedente: str,
    nivel: int = 2,
    opcoes: dict | None = None,
) -> dict:
    """Preenche o que faltar, tentando candidatos até o cálculo não reclamar."""
    dados = _ficha(
        especie,
        classe,
        antecedente,
        "conjunto-padrao",
        _atributos(15, 14, 13, 12, 10, 8),
        dict.fromkeys([a.value for a in catalogo.antecedentes[antecedente].atributos], 1),
        nivel=nivel,
        tamanho=catalogo.especies[especie].tamanhos[0].value,
    )
    dados["pericias"] = []
    dados["maestriasArma"] = []
    dados["truques"] = []
    dados["magias"] = []
    dados["grimorio"] = []
    dados["opcoes"] = {grupo: list(ids) for grupo, ids in (opcoes or {}).items()}

    def calculo():
        return calcular(EscolhasPersonagem.model_validate(dados), catalogo)

    for _ in range(200):
        resultado = calculo()
        if not resultado.pendencias:
            break
        # Especialização por último: depende de já ter a proficiência.
        campo = min(
            (p.campo for p in resultado.pendencias), key=lambda c: c.endswith("-especializacao")
        )
        if campo.startswith("opcoes."):
            grupo = campo.removeprefix("opcoes.")
            lista = dados["opcoes"].setdefault(grupo, [])
            candidatos = [o.id for o in catalogo.grupos[grupo].opcoes]
        else:
            lista = dados[campo]
            colecao = {
                "pericias": catalogo.pericias,
                "maestriasArma": catalogo.armas,
                "truques": catalogo.magias,
                "magias": catalogo.magias,
                "grimorio": catalogo.magias,
            }[campo]
            candidatos = list(colecao)
        antes = len(resultado.erros)
        for candidato in candidatos:
            if candidato in lista:
                continue
            lista.append(candidato)
            if len(calculo().erros) == antes:
                break
            lista.pop()
        else:
            raise AssertionError(f"sem candidato para {campo} em {especie}/{classe}")
    return dados


CLASSES = ["barbaro", "clerigo", "guerreiro", "ladino", "mago", "patrulheiro"]


def outros_atributos(catalogo: Catalogo, classe: str, especie: str = "tiferino") -> dict:
    """Ficha com magias de espécie e de talento, cada uma com um atributo diferente.

    Tiferino (legado infernal, Carisma) acólito (Iniciado em Magia de Clérigo, Inteligência;
    Sabedoria para o mago). O humano troca a magia de espécie pelo segundo Iniciado em Magia
    (Mago, Carisma). O talento prepara Curar Ferimentos, que soma o modificador.
    """
    talento = "sabedoria" if classe == "mago" else "inteligencia"
    opcoes = {"iniciado-em-magia-clerigo-atributo": [talento]}
    if especie == "tiferino":
        opcoes |= {"tiferino-legado": ["legado-infernal"], "tiferino-atributo": ["carisma"]}
    else:
        opcoes |= {
            "humano-talento": ["iniciado-em-magia-mago"],
            "iniciado-em-magia-mago-atributo": ["carisma"],
        }
    dados = escolhas_completas(catalogo, especie, classe, "acolito", opcoes=opcoes)

    def limpa() -> bool:
        r = calcular(EscolhasPersonagem.model_validate(dados), catalogo)
        return not (r.erros or r.pendencias)

    # As primeiras magias ficam com a classe: a última da lista é a do talento.
    magias = dados["magias"]
    if "curar-ferimentos" in magias:
        magias.remove("curar-ferimentos")
        magias.append("curar-ferimentos")
    else:
        for i in reversed(range(len(magias))):
            antiga = magias.pop(i)
            magias.append("curar-ferimentos")
            if limpa():
                break
            magias.pop()
            magias.insert(i, antiga)
    assert "curar-ferimentos" in magias and limpa(), (classe, especie, magias)
    return dados


def todas_com_outros_atributos(catalogo: Catalogo) -> dict[str, dict]:
    humano = outros_atributos(catalogo, "barbaro", "humano")
    fichas = {classe: outros_atributos(catalogo, classe) for classe in CLASSES}
    return fichas | {"barbaro-dois-talentos": humano}
