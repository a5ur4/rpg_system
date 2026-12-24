# A Cripta do Último Juramento

One-shot de RPG medieval para iniciantes (D&D 5e, SRD 5.2.1), com uma aplicação web
para o celular dos jogadores, o notebook do mestre e um telão.

Há dois jeitos de rodar: **com Docker** (recomendado) ou direto no computador. Nos dois,
todos os aparelhos ficam no mesmo Wi-Fi e o banco fica em `data/`. Use um de cada vez.

## Com Docker (recomendado)

Requisitos: Linux, Docker com o plugin Compose e o seu usuário no grupo `docker`.

```sh
scripts/docker.sh up -d --build
```

Constrói as imagens, aplica as migrações e sobe a API (porta 8000) e o site (porta 3000).
O script mostra o endereço que os celulares devem abrir. Se não abrirem, libere as duas
portas no firewall do computador.

| O quê | Comando |
|---|---|
| Ver se está tudo no ar | `scripts/docker.sh ps` |
| Ler os registros | `scripts/docker.sh logs -f` |
| Parar (o banco e as imagens continuam em `data/`) | `scripts/docker.sh down` |
| Subir de novo, sem internet | `scripts/docker.sh up -d` |

**Antes do dia do jogo**, construa com internet. Depois disso, suba sem `--build`: assim
nada é baixado. Os contêineres voltam sozinhos se caírem ou se o computador reiniciar, até
você rodar `down`.

O `scripts/docker.sh` é o `docker compose` com duas informações que o contêiner não
descobre sozinho: o IP do computador na rede (`ENDERECO_LAN`, o do Wi-Fi) e o seu usuário,
que fica dono dos arquivos de `data/`. `docker compose up --build` também funciona, com o
usuário 1000 e sem `ENDERECO_LAN`. Se o IP do computador mudar, rode
`scripts/docker.sh up -d` de novo.

### Desenvolvimento

```sh
scripts/docker.sh -f compose.yaml -f compose.dev.yaml up --build
```

Editar `backend/` ou `frontend/src/` recarrega sozinho. Para dependências novas ou outros
arquivos do frontend, rode o mesmo comando de novo. Depois, volte ao uso real com
`scripts/docker.sh up -d`.

### Conferir no PostgreSQL

Opcional: o jogo usa SQLite. Este comando sobe um PostgreSQL descartável, sem porta na
rede, aplica as migrações, roda os testes e encerra:

```sh
scripts/docker.sh --profile postgres up --build --exit-code-from testes-postgres postgres testes-postgres
```

## Sem Docker

Requisitos:

- [uv](https://docs.astral.sh/uv/) 0.14 ou mais novo (ele baixa o Python 3.14 se faltar)
- Node 22 e [pnpm](https://pnpm.io/) 12
- Linux

```sh
scripts/dev.sh
```

Instala as dependências, aplica as migrações e sobe a API e o site nas mesmas portas, em
modo de desenvolvimento.

## Configuração

É opcional: veja `.env.example`. As portas são variáveis de ambiente, por exemplo
`PORTA_API=8001 PORTA_WEB=3001 scripts/docker.sh up -d --build`.

## Senha do mestre e backup

A senha é `SENHA_MESTRE` no `.env`. Sem ela, o servidor gera uma no primeiro início e a
mostra no terminal: sem Docker, grava no `.env`; com Docker, em `data/senha-mestre.txt`
(veja com `scripts/docker.sh logs backend`). O código da sala aparece no mesmo lugar.

O mestre baixa e restaura tudo (banco e imagens) em um arquivo ZIP pela API: veja
[docs/api.md](docs/api.md). O arquivo tem os hashes dos PINs; guarde-o com cuidado.

## Verificar

```sh
scripts/check.sh
```

Não precisa de Docker.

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
