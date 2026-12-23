# A Cripta do Último Juramento

One-shot de RPG medieval para iniciantes (D&D 5e, SRD 5.2.1), com uma aplicação web
para o celular dos jogadores, o notebook do mestre e um telão.

## Requisitos

- [uv](https://docs.astral.sh/uv/) 0.14 ou mais novo (ele baixa o Python 3.14 se faltar)
- Node 22 e [pnpm](https://pnpm.io/) 12
- Linux, com todos os aparelhos no mesmo Wi-Fi

## Rodar

```sh
scripts/dev.sh
```

Instala as dependências, aplica as migrações e sobe a API (porta 8000) e o site
(porta 3000). O script mostra o endereço que os celulares devem abrir. Se não abrirem,
libere as duas portas no firewall do computador.

A configuração é opcional: veja `.env.example`.

## Verificar

```sh
scripts/check.sh
```

## Comandos úteis

| O quê | Comando |
|---|---|
| Instalar dependências | `cd backend && uv sync` · `cd frontend && pnpm install` |
| Criar ou atualizar o banco | `cd backend && uv run alembic upgrade head` |
| Nova migração | `cd backend && uv run alembic revision --autogenerate -m "descrição"` |
| Validar o conteúdo do jogo | `cd backend && uv run python -m app.content.validate` |
| Gerar os tipos TypeScript | `cd frontend && pnpm gen:types` |
| Testes do backend | `cd backend && uv run pytest && uv run ruff check .` |
| Testes do frontend | `cd frontend && pnpm lint && pnpm typecheck && pnpm test` |

Dependências só com `uv` (backend) e `pnpm` (frontend).

Como o projeto é organizado: [docs/arquitetura.md](docs/arquitetura.md).
Licença e atribuição: [NOTICE.md](NOTICE.md).
