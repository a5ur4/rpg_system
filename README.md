# A Cripta do Último Juramento

**Português** · [English](README.en.md)

[![CI](https://github.com/a5ur4/rpg_system/actions/workflows/ci.yml/badge.svg)](https://github.com/a5ur4/rpg_system/actions/workflows/ci.yml)
[![Licença: MIT e CC BY 4.0](https://img.shields.io/badge/licen%C3%A7a-MIT%20%7C%20CC%20BY%204.0-blue)](#licença)

Uma aventura de RPG de uma sessão para iniciantes (D&D 5e, SRD 5.2.1), em português, com um app
web que acompanha a mesa: os jogadores usam o celular, o mestre usa o notebook e uma TV faz de
telão. Tudo roda no computador do mestre, pelo Wi-Fi, sem internet no dia do jogo.

> **Vai jogar esta aventura? Há spoilers.** Você pode ler o
> [guia do jogador](docs/guia-do-jogador.md), o [resumo de regras](docs/resumo-de-regras.md) e os
> [personagens](docs/personagens.md). O resto de `docs/`, além de `content/`, é do mestre.

## Telas

As capturas usam uma aventura de demonstração, para não entregar a história.

**Painel do mestre**

![Painel do mestre: salas, texto para ler em voz alta, combate e prévia do telão](docs/imagens/painel.png)

**Telão**

![Telão mostrando a ordem de iniciativa de um combate](docs/imagens/telao.png)

**Celular do jogador**

<img src="docs/imagens/celular.png" alt="Celular do jogador em combate: PV, CA e o que dá para fazer agora" width="320">

## Recursos

- **Ficha no celular:** montar do zero ou escolher um herói pronto, com o cálculo feito pelo
  servidor; na sessão, PV, magias, itens, condições e dados (físicos ou virtuais).
- **Painel do mestre:** roteiro por sala, combate com iniciativa, dano em vários alvos, desfazer,
  cronômetro, monstros e NPCs editáveis.
- **Telão:** cenários, imagens, mapa revelado por área e a ordem do combate.
- **Tempo real:** o que muda num aparelho aparece nos outros, e a conexão volta sozinha.
- **Para a mesa:** backup em um arquivo ZIP, fichas e material do mestre em PDF, e um link
  temporário para os jogadores montarem a ficha de casa.

## Stack

| Parte | Tecnologias |
|---|---|
| API | Python 3.14, FastAPI assíncrono, SQLAlchemy 2, Alembic, Pydantic, SQLite (testes também em PostgreSQL), uv |
| Site | Next.js, React, TypeScript, Tailwind CSS, pnpm |
| Tempo real | WebSocket nativo |
| Execução | Docker Compose; nginx no link externo |
| Testes | pytest, ruff, Pyright, Vitest, Playwright |

## Arquitetura

```mermaid
flowchart LR
    subgraph mesa["Wi-Fi da mesa"]
        aparelhos["Celulares, notebook do mestre e telão"]
    end
    subgraph casa["De casa, antes do jogo"]
        jogador["Jogador montando a ficha"]
    end
    subgraph computador["Computador do mestre"]
        portao["Portão (nginx)"]
        site["Site (Next.js)"]
        api["API (FastAPI)"]
        dados[("data/: SQLite e imagens")]
        conteudo["content/: regras e aventura"]
    end
    aparelhos -- "páginas" --> site
    aparelhos -- "HTTP e WebSocket" --> api
    jogador -- "HTTPS pelo Tailscale Funnel" --> portao
    portao --> site
    portao --> api
    api --> dados
    api --> conteudo
```

## Decisões técnicas

- [**Os segredos são filtrados no servidor.**](docs/arquitetura.md#regra-principal-o-servidor-filtra-segredos-antes-de-enviar)
  Jogadores e telão nunca recebem um dado só do mestre: os tipos públicos são separados dos tipos
  do mestre, e os testes conferem.
- [**Tempo real por diferença de visões.**](docs/arquitetura.md#eventos-em-tempo-real)
  Ninguém publica evento à mão: depois de cada gravação, a visão de cada papel é montada de novo,
  comparada com a anterior e só a diferença é enviada.
- [**Escrita única.**](docs/arquitetura.md#escritas) Toda gravação passa por uma trava, para dois
  pedidos ao mesmo tempo não desfazerem um o trabalho do outro.
- [**Um portão para o acesso externo.**](docs/arquitetura.md#acesso-externo) Só ele é publicado na
  internet, e o que não está na lista não passa, nele e no servidor.

## Como rodar

Precisa de Linux, `git`, `curl`, `python3` (3.11 ou mais novo), Docker com o plugin Compose e o
seu usuário no grupo `docker`. O computador precisa estar ligado a uma rede.

```sh
git clone https://github.com/a5ur4/rpg_system cripta
cd cripta
scripts/jogar.sh
```

O terminal mostra o endereço, o QR code para os celulares, a senha do mestre e o link do telão.
O painel fica em `http://localhost:3000/mestre`. Para desligar: `scripts/jogar.sh parar`.

Sem Docker, em modo de desenvolvimento, com [uv](https://docs.astral.sh/uv/) 0.14, Node 22 e
[pnpm](https://pnpm.io/) 12:

```sh
scripts/dev.sh
```

Mais: [instalação](docs/instalacao.md), [como usar](docs/uso.md) e
[o dia do jogo](docs/dia-do-jogo.md).

## Como testar

Com uv, Node 22 e pnpm 12, sem precisar de Docker:

```sh
scripts/check.sh
```

Os testes do portão precisam da imagem do nginx (`docker pull nginx:1.30.9-alpine`); sem ela, são
pulados. Os testes de navegador ficam à parte: veja [Verificar](docs/instalacao.md#verificar).

## Estrutura de pastas

| Pasta | O que há |
|---|---|
| `backend/` | API, tempo real, migrações e testes |
| `frontend/` | site, testes de componente e de navegador |
| `content/` | regras, aventura, personagens, monstros, NPCs e mapas (**spoilers**) |
| `docs/` | instalação, uso, arquitetura, API e documentos da aventura (**spoilers**: quem vai jogar só lê os três do aviso no começo) |
| `portao/` | nginx do link externo |
| `scripts/` | subir, parar, copiar, imprimir e verificar |
| `data/` | banco e imagens enviadas (fora do git) |

Como contribuir: [CONTRIBUTING.md](CONTRIBUTING.md). Segurança: [SECURITY.md](SECURITY.md).
Mudanças: [CHANGELOG.md](CHANGELOG.md).

## Licença

- **Código:** [MIT](LICENSE).
- **Conteúdo** (aventura, personagens, textos, mapas e documentos de regras), de Pedro Moreira:
  [CC BY 4.0](content/LICENSE). Os caminhos de cada licença estão em [NOTICE.md](NOTICE.md).
- **Exceção:** os nomes Costa da Espada, Reinos Esquecidos, Águas Profundas e Estrada do
  Comércio são da Wizards of the Coast e não entram em nenhuma das duas: veja
  [NOTICE.md](NOTICE.md).
- Inclui material do SRD 5.2.1, sob CC BY 4.0, com a atribuição em [NOTICE.md](NOTICE.md).

Material de fã não oficial, sem aprovação nem endosso da Wizards of the Coast.
