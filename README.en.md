# A Cripta do Último Juramento (The Crypt of the Last Oath)

[Português](README.md) · **English**

[![CI](https://github.com/a5ur4/rpg_system/actions/workflows/ci.yml/badge.svg)](https://github.com/a5ur4/rpg_system/actions/workflows/ci.yml)
[![License: MIT and CC BY 4.0](https://img.shields.io/badge/license-MIT%20%7C%20CC%20BY%204.0-blue)](#license)

A one-shot tabletop RPG adventure for beginners (D&D 5e, SRD 5.2.1) with a companion web app
for the table: players use their phones, the game master uses a laptop and a TV is the shared
screen. Everything runs on the game master's computer over Wi-Fi, with no internet needed on game
day.

**The interface and the game content are in Portuguese (Brazil).**

> **Going to play this adventure? Spoilers ahead.** You may read the
> [player's guide](docs/guia-do-jogador.md), the [rules summary](docs/resumo-de-regras.md) and the
> [characters](docs/personagens.md). The rest of `docs/`, as well as `content/`, is for the game
> master.

## Screens

The screenshots use a demo adventure, so they do not give the story away.

**Game master panel**

![Game master panel: rooms, read-aloud text, combat and a preview of the TV](docs/imagens/painel.png)

**Shared screen (TV)**

![Shared screen showing the initiative order of a fight](docs/imagens/telao.png)

**Player's phone**

<img src="docs/imagens/celular.png" alt="Player's phone during a fight: hit points, armor class and what can be done now" width="320">

## Features

- **Character sheet on the phone:** build from scratch or pick a ready-made hero, with the server
  doing the math; during the session, hit points, spells, items, conditions and dice (physical or
  virtual).
- **Game master panel:** script per room, combat with initiative, damage on several targets, undo,
  timer, editable monsters and NPCs.
- **Shared screen:** scenery, images, a map revealed area by area and the combat order.
- **Real-time updates:** a change on one device shows up on the others, and connections recover by
  themselves.
- **For the table:** backup as a single ZIP file, character sheets and game master material as
  PDF, and a temporary link so players can build their characters from home.

## Stack

| Part | Technologies |
|---|---|
| API | Python 3.14, async FastAPI, SQLAlchemy 2, Alembic, Pydantic, SQLite (tests also run on PostgreSQL), uv |
| Web | Next.js, React, TypeScript, Tailwind CSS, pnpm |
| Real time | Native WebSocket |
| Running | Docker Compose; nginx for the external link |
| Tests | pytest, ruff, Pyright, Vitest, Playwright |

## Architecture

```mermaid
flowchart LR
    subgraph table["Table Wi-Fi"]
        devices["Phones, game master laptop and TV"]
    end
    subgraph home["From home, before the game"]
        player["Player building a character"]
    end
    subgraph computer["Game master's computer"]
        gate["Gate (nginx)"]
        web["Web (Next.js)"]
        api["API (FastAPI)"]
        data[("data/: SQLite and images")]
        content["content/: rules and adventure"]
    end
    devices -- "pages" --> web
    devices -- "HTTP and WebSocket" --> api
    player -- "HTTPS through Tailscale Funnel" --> gate
    gate --> web
    gate --> api
    api --> data
    api --> content
```

## Design decisions

The technical documentation is in Portuguese.

- [**Secrets are filtered on the server.**](docs/arquitetura.md#regra-principal-o-servidor-filtra-segredos-antes-de-enviar)
  Players and the TV never receive game-master-only data: public types are separate from the game
  master types, and tests check it.
- [**Real-time updates by diffing views.**](docs/arquitetura.md#eventos-em-tempo-real) Nobody
  publishes events by hand: after each write, the view for each role is rebuilt, compared with the
  previous one and only the difference is sent.
- [**A single writer.**](docs/arquitetura.md#escritas) Every write goes through one lock, so two
  simultaneous requests cannot undo each other.
- [**A gate for outside access.**](docs/arquitetura.md#acesso-externo) It is the only thing
  published to the internet, and anything not on the allowlist is blocked, both at the gate and on
  the server.

## Running it

You need Linux, `git`, `curl`, `python3` (3.11 or newer), Docker with the Compose plugin and your
user in the `docker` group. The computer must be connected to a network.

```sh
git clone https://github.com/a5ur4/rpg_system cripta
cd cripta
scripts/jogar.sh
```

The terminal shows the address, a QR code for the phones, the game master password and the TV
link. The panel is at `http://localhost:3000/mestre`. To shut it down: `scripts/jogar.sh parar`.

Without Docker, in development mode, with [uv](https://docs.astral.sh/uv/) 0.14, Node 22 and
[pnpm](https://pnpm.io/) 12:

```sh
scripts/dev.sh
```

More (in Portuguese): [installation](docs/instalacao.md), [usage](docs/uso.md) and
[game day](docs/dia-do-jogo.md).

## Testing

With uv, Node 22 and pnpm 12, no Docker required:

```sh
scripts/check.sh
```

The gate tests need the nginx image (`docker pull nginx:1.30.9-alpine`) and are skipped without
it. Browser tests run separately: see [Verificar](docs/instalacao.md#verificar).

## Folders

| Folder | Contents |
|---|---|
| `backend/` | API, real-time layer, migrations and tests |
| `frontend/` | web app, component and browser tests |
| `content/` | rules, adventure, characters, monsters, NPCs and maps (**spoilers**) |
| `docs/` | installation, usage, architecture, API and adventure documents (**spoilers**: players read only the three named in the warning at the top) |
| `portao/` | nginx for the external link |
| `scripts/` | start, stop, back up, print and check |
| `data/` | database and uploaded images (not in git) |

Contributing: [CONTRIBUTING.md](CONTRIBUTING.md). Security: [SECURITY.md](SECURITY.md).
Changes: [CHANGELOG.md](CHANGELOG.md).

## License

- **Code:** [MIT](LICENSE).
- **Content** (adventure, characters, texts, maps and rules documents), by Pedro Moreira:
  [CC BY 4.0](content/LICENSE). [NOTICE.md](NOTICE.md) lists which paths follow each license.
- **Exception:** the names Costa da Espada (Sword Coast), Reinos Esquecidos (Forgotten Realms),
  Águas Profundas (Waterdeep) and Estrada do Comércio (Trade Way) belong to Wizards of the Coast
  and are not covered by either license: see [NOTICE.md](NOTICE.md).
- Includes material from the SRD 5.2.1, under CC BY 4.0, with the attribution in
  [NOTICE.md](NOTICE.md).

Unofficial fan material, not approved or endorsed by Wizards of the Coast.
