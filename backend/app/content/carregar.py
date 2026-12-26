"""Carrega `content/`, valida cada JSON e confere os ids referenciados."""

import json
import types
from collections.abc import Iterator
from dataclasses import dataclass, field
from pathlib import Path
from typing import Annotated, TypeAliasType, Union, get_args, get_origin

from pydantic import BaseModel, TypeAdapter, ValidationError

from app.schemas.aventura import Aventura
from app.schemas.base import Ref
from app.schemas.criaturas import Monstro, Npc
from app.schemas.imagem import Imagem
from app.schemas.personagem import Personagem
from app.schemas.regras import (
    Antecedente,
    Arma,
    Armadura,
    Classe,
    Condicao,
    Especie,
    Item,
    Maestria,
    Magia,
    MetodosAtributos,
    Pericia,
    Talento,
    TermoGlossario,
)

# Arquivo -> (coleção, modelo de cada elemento da lista)
LISTAS: dict[str, tuple[str, type[BaseModel]]] = {
    "rules/especies.json": ("especies", Especie),
    "rules/classes.json": ("classes", Classe),
    "rules/antecedentes.json": ("antecedentes", Antecedente),
    "rules/talentos.json": ("talentos", Talento),
    "rules/pericias.json": ("pericias", Pericia),
    "rules/magias.json": ("magias", Magia),
    "rules/armas.json": ("armas", Arma),
    "rules/armaduras.json": ("armaduras", Armadura),
    "rules/itens.json": ("itens", Item),
    "rules/condicoes.json": ("condicoes", Condicao),
    "rules/maestrias.json": ("maestrias", Maestria),
    "rules/glossario.json": ("glossario", TermoGlossario),
    "adventure/imagens.json": ("imagens", Imagem),
}
# Arquivo -> (coleção, modelo do objeto único)
OBJETOS: dict[str, tuple[str, type[BaseModel]]] = {
    "rules/atributos.json": ("atributos", MetodosAtributos),
    "adventure/aventura.json": ("aventura", Aventura),
}
# Pasta com um objeto por arquivo, chamado `<id>.json`
PASTAS: dict[str, tuple[str, type[BaseModel]]] = {
    "characters": ("personagens", Personagem),
    "monsters": ("monstros", Monstro),
    "npcs": ("npcs", Npc),
}
# Coleções que dividem o mesmo espaço de ids
MESMOS_IDS = {"itens": "equipamento", "armas": "equipamento", "armaduras": "equipamento"}

MENSAGENS = {"missing": "campo obrigatório ausente", "extra_forbidden": "campo desconhecido"}


@dataclass(frozen=True)
class Problema:
    arquivo: str
    campo: str
    mensagem: str

    def __str__(self) -> str:
        return f"{self.arquivo}: {self.campo or '(arquivo)'}: {self.mensagem}"


@dataclass(frozen=True)
class Entrada:
    arquivo: str
    campo: str
    """Caminho do objeto dentro do arquivo ("[0]" em listas)."""
    objeto: BaseModel


@dataclass
class Conteudo:
    colecoes: dict[str, list[Entrada]] = field(default_factory=dict)
    arquivos: int = 0

    def objetos(self, colecao: str) -> list:
        return [entrada.objeto for entrada in self.colecoes.get(colecao, [])]


def _caminho(partes: tuple[int | str, ...]) -> str:
    texto = "".join(f"[{p}]" if isinstance(p, int) else f".{p}" for p in partes)
    return texto.lstrip(".")


def _ler[T](caminho: Path, nome: str, tipo: type[T], problemas: list[Problema]) -> T | None:
    try:
        texto = caminho.read_text(encoding="utf-8")
        json.loads(texto)
    except json.JSONDecodeError as erro:
        local = f"linha {erro.lineno}, coluna {erro.colno}"
        problemas.append(Problema(nome, local, f"JSON inválido: {erro.msg}"))
        return None
    except (OSError, UnicodeDecodeError) as erro:
        problemas.append(Problema(nome, "", f"não foi possível ler: {erro}"))
        return None
    try:
        return TypeAdapter(tipo).validate_json(texto, strict=True, by_alias=True, by_name=False)
    except ValidationError as erro:
        for item in erro.errors():
            mensagem = MENSAGENS.get(item["type"], item["msg"])
            problemas.append(Problema(nome, _caminho(item["loc"]), mensagem))
        return None


def _referencias(valor: object, anotacao: object, campo: str) -> Iterator[tuple[str, str, Ref]]:
    """Percorre o valor junto com o tipo e devolve (campo, id, Ref) de cada referência."""
    while isinstance(anotacao, TypeAliasType):
        anotacao = anotacao.__value__
    origem = get_origin(anotacao)
    if origem is Annotated:
        base, *metadados = get_args(anotacao)
        for marca in metadados:
            if isinstance(marca, Ref) and isinstance(valor, str):
                yield campo, valor, marca
        yield from _referencias(valor, base, campo)
    elif isinstance(valor, BaseModel):
        for nome, info in type(valor).model_fields.items():
            tipo = info.annotation
            if info.metadata:
                tipo = Annotated[tipo, *info.metadata]
            filho = f"{campo}.{info.alias or nome}".lstrip(".")
            yield from _referencias(getattr(valor, nome), tipo, filho)
    elif origem in (Union, types.UnionType):
        opcoes = [a for a in get_args(anotacao) if a is not type(None)]
        if valor is not None and len(opcoes) == 1:
            yield from _referencias(valor, opcoes[0], campo)
    elif isinstance(valor, list):
        for indice, item in enumerate(valor):
            yield from _referencias(item, get_args(anotacao)[0], f"{campo}[{indice}]")
    elif isinstance(valor, dict):
        tipo_chave, tipo_valor = get_args(anotacao)
        for chave, item in valor.items():
            yield from _referencias(chave, tipo_chave, f"{campo}.{chave}")
            yield from _referencias(item, tipo_valor, f"{campo}.{chave}")


def _conferir_ids(conteudo: Conteudo, problemas: list[Problema]) -> None:
    ids: dict[str, set[str]] = {}
    vistos: dict[tuple[str, str], str] = {}

    def registrar(colecao: str, id_: str, arquivo: str, campo: str) -> None:
        chave = (MESMOS_IDS.get(colecao, colecao), id_)
        if chave in vistos:
            problemas.append(Problema(arquivo, campo, f'id "{id_}" já usado em {vistos[chave]}'))
        vistos.setdefault(chave, arquivo)
        ids.setdefault(colecao, set()).add(id_)

    for colecao, entradas in conteudo.colecoes.items():
        for entrada in entradas:
            prefixo = f"{entrada.campo}." if entrada.campo else ""
            if id_ := getattr(entrada.objeto, "id", None):
                registrar(colecao, id_, entrada.arquivo, f"{prefixo}id")
            if isinstance(entrada.objeto, Aventura):
                for i, sala in enumerate(entrada.objeto.salas):
                    campo = f"{prefixo}salas[{i}]"
                    registrar("salas", sala.id, entrada.arquivo, f"{campo}.id")
                    for j, pista in enumerate(sala.mestre.pistas):
                        onde = f"{campo}.mestre.pistas[{j}].id"
                        registrar("pistas", pista.id, entrada.arquivo, onde)

    for entradas in conteudo.colecoes.values():
        for entrada in entradas:
            for campo, id_, ref in _referencias(
                entrada.objeto, type(entrada.objeto), entrada.campo
            ):
                if not any(id_ in ids.get(colecao, ()) for colecao in ref.colecoes):
                    onde = " ou ".join(ref.colecoes)
                    mensagem = f'id "{id_}" não existe em {onde}'
                    problemas.append(Problema(entrada.arquivo, campo, mensagem))


def _conferir_origem(conteudo: Conteudo, problemas: list[Problema]) -> None:
    """Monstro de `content/` que não é adaptação nossa precisa dizer de onde veio no SRD."""
    for entrada in conteudo.colecoes.get("monstros", []):
        monstro = entrada.objeto
        assert isinstance(monstro, Monstro)  # a coleção só recebe o que `_ler` validou
        if monstro.mestre.adaptacao is not None:
            continue
        origem = {
            "nomeOriginal": monstro.nome_original,
            "mestre.paginaSrd": monstro.mestre.pagina_srd,
        }
        for campo, valor in origem.items():
            if valor is None:
                mensagem = "obrigatório para monstro do SRD que não é adaptação"
                problemas.append(Problema(entrada.arquivo, campo, mensagem))


def carregar_conteudo(raiz: Path) -> tuple[Conteudo, list[Problema]]:
    conteudo = Conteudo()
    problemas: list[Problema] = []
    if not raiz.is_dir():
        return conteudo, [Problema(str(raiz), "", "pasta de conteúdo não encontrada")]

    for caminho in sorted(raiz.rglob("*.json")):
        relativo = caminho.relative_to(raiz)
        chave = relativo.as_posix()
        nome = f"{raiz.name}/{chave}"
        conteudo.arquivos += 1
        em_pasta = len(relativo.parts) == 2 and relativo.parts[0] in PASTAS
        if chave in LISTAS:
            colecao, modelo = LISTAS[chave]
            lista = _ler(caminho, nome, list[modelo], problemas)
            entradas = [Entrada(nome, f"[{i}]", item) for i, item in enumerate(lista or [])]
        elif chave in OBJETOS or em_pasta:
            colecao, modelo = PASTAS[relativo.parts[0]] if em_pasta else OBJETOS[chave]
            objeto = _ler(caminho, nome, modelo, problemas)
            entradas = [] if objeto is None else [Entrada(nome, "", objeto)]
            if em_pasta and objeto is not None:
                assert isinstance(objeto, Personagem | Monstro | Npc)  # os modelos de PASTAS
                if objeto.id != caminho.stem:
                    mensagem = f'o arquivo deve se chamar "{objeto.id}.json"'
                    problemas.append(Problema(nome, "id", mensagem))
        else:
            problemas.append(Problema(nome, "", "arquivo JSON não reconhecido nesta pasta"))
            continue
        conteudo.colecoes.setdefault(colecao, []).extend(entradas)

    # Com arquivo inválido os ids dele faltam, e as referências gerariam ruído.
    if not problemas:
        _conferir_ids(conteudo, problemas)
    _conferir_origem(conteudo, problemas)
    return conteudo, problemas
