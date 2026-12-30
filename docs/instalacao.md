# Instalação

Há dois jeitos de rodar: **com Docker** (recomendado) ou direto no computador. Nos dois,
todos os aparelhos ficam no mesmo Wi-Fi e o banco fica em `data/`. Use um de cada vez.

Depois de instalado: [como usar](uso.md) e [o dia do jogo](dia-do-jogo.md).

## Instalação do zero

```sh
git clone https://github.com/a5ur4/rpg_system cripta
cd cripta
scripts/jogar.sh
```

Precisa de Linux, `git`, `curl`, `python3` (3.11 ou mais novo) e Docker (ou, sem Docker, o que
está em [Sem Docker](#sem-docker)). Na primeira vez é preciso internet; depois, não.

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
que fica dono dos arquivos de `data/`. `docker compose up` direto não é recomendado: usa o
usuário 1000, não copia `data/` antes de atualizar e, sem `ENDERECO_LAN`, os links dos
jogadores e do telão saem com `localhost` e não abrem nos celulares. Se o IP do computador mudar, rode
`scripts/docker.sh up -d` de novo.

### Só na rede local

Sem configurar nada, o site e a API respondem em todas as redes do computador: Wi-Fi, cabo,
VPN, Tailscale. Para publicá-los só no endereço da rede local, ponha no `.env`:

```sh
SO_REDE_LOCAL=sim
```

e rode `scripts/docker.sh up -d` (ou `scripts/jogar.sh`). As portas passam a ficar em dois
endereços: o IP da rede local, para os celulares, e `127.0.0.1`, para o painel em
`http://localhost:3000/mestre`. O IP é o do Wi-Fi ou, sem ele, o do cabo; com `ENDERECO_LAN`
preenchida, é o dela, que aí precisa ser um IP e não um nome. Confira na coluna `PORTS` de
`scripts/docker.sh ps`.

**Não use o app em Wi-Fi público ou compartilhado com desconhecidos, nem com a opção ligada.**
Com ela, o app deixa de responder nos endereços das outras redes do computador (cabo, VPN), mas
isso não é um firewall: dessas redes ainda pode dar para chegar ao IP da rede local. E ela não
impede que alguém no mesmo Wi-Fi capture a senha do mestre, os PINs e os tokens: o app usa HTTP.

- As portas ficam presas ao IP que o computador tinha quando o app subiu. **Mudou de rede, ou
  ligou o computador antes de o Wi-Fi conectar? Rode o script de novo.** Sem esse IP, os
  contêineres podem não voltar sozinhos, e aí nem `localhost` abre.
- Só vale com Docker e pelos scripts (`docker.sh` e `jogar.sh`). `docker compose` direto não a
  aplica e volta a abrir as portas em todas as redes; `scripts/dev.sh` e
  `scripts/jogar.sh --sem-docker` também ficam em todas.
- Ligou ou desligou a opção? Quem aplica é o `up -d`: `start` e `restart` mantêm as portas que
  os contêineres já tinham.
- Também vale como variável de ambiente, que prevalece sobre o `.env`, mas só naquele comando.
  Para deixar ligada, use o `.env`.
- Com um valor que não seja `sim` ou `nao`, ou sem achar o IP, o script para e nada sobe.
- Precisa do Docker Compose 2.24.4 ou mais novo.

### Atualizar para uma versão nova

Atualize sempre com `scripts/docker.sh up -d --build`. Antes de construir, o script copia
`data/` para `backups/data-<data e hora>/` e mostra onde ficou, mesmo que o banco não mude;
se a cópia falhar (disco cheio, por exemplo), nada é atualizado. Sem `--build`, ele só copia
quando o banco vai mudar de versão. Se nada mudou desde a última cópia, não cria outra. Das
cópias que ele cria, ficam as 10 mais novas e a mais nova de cada um dos últimos 7 dias em que
houve cópia: o que mais houver em `backups/` não é tocado. A cópia tem a senha do mestre e os
hashes dos PINs.

Para voltar à versão anterior: `scripts/jogar.sh restaurar` (lista as cópias; com o nome de
uma, volta a ela e guarda os dados de agora), volte o código e suba com
`scripts/jogar.sh --atualizar`.

### Desenvolvimento

```sh
scripts/docker.sh -f compose.yaml -f compose.dev.yaml up --build
```

Editar `backend/app/` ou `frontend/src/` recarrega sozinho. Para dependências novas ou outros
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

É opcional: veja [`.env.example`](../.env.example). As portas são variáveis de ambiente, por
exemplo `PORTA_API=8001 PORTA_WEB=3001 scripts/docker.sh up -d --build`.

## Senha do mestre e backup

A senha é `SENHA_MESTRE` no `.env`. Sem ela, o servidor gera uma no primeiro início e a
mostra no terminal: sem Docker, grava no `.env`; com Docker, em `data/senha-mestre.txt`
(veja com `scripts/docker.sh logs backend`). O código da sala aparece no mesmo lugar.

Para trocar a senha, mude `SENHA_MESTRE` e reinicie o app (com Docker,
`scripts/docker.sh up -d`): o painel aberto com a senha antiga pede a nova. Todo login
(mestre, jogadores e telão) vence 7 dias depois de feito.

O mestre baixa e restaura tudo (banco e imagens) em um arquivo ZIP. O painel tem os botões, em
**Mesa e backup**: **Exportar tudo (ZIP)** e **Restaurar**. O mesmo pode ser feito pela API: veja
[api.md](api.md). O arquivo tem os hashes dos PINs; guarde-o com cuidado.

## Verificar

```sh
scripts/check.sh
```

Não precisa de Docker.

Os testes de navegador (Playwright) ficam à parte, porque precisam baixar um navegador:

```sh
cd frontend
pnpm exec playwright install chromium   # uma vez, com internet
pnpm e2e
```

Sobem uma API e um site próprios (portas 8717, 8718 e 3717), com um banco temporário: não
tocam em `data/`. Rode sem outro `next dev` aberto nesta pasta. As capturas das telas ficam em
`frontend/test-results/capturas/`.

`e2e/ensaio.spec.ts` joga a sessão inteira (mestre, telão e 4 jogadores). Contra um app já no
ar, com banco de teste e a senha do mestre `senha-e2e`: `E2E_JA_NO_AR=1 E2E_PORTA_WEB=…
E2E_PORTA_API=… E2E_REINICIAR="docker restart <contêiner da API>" pnpm exec playwright test
ensaio`. Nunca contra o app com as fichas de verdade: o teste apaga jogadores e imagens.

No fim, `pnpm e2e` testa também o link externo (`pnpm e2e:externo`, portas 8727 a 8743 e
3727): constrói o site, sobe o portão num contêiner descartável e simula o HTTPS do Funnel.
Esses testes, e os do portão no backend, precisam do Docker com a imagem do portão já baixada
(`docker pull nginx:1.30.9-alpine`); sem ela, são pulados.

## Comandos úteis

| O quê | Comando |
|---|---|
| Instalar dependências | `cd backend && uv sync` · `cd frontend && pnpm install` |
| Criar ou atualizar o banco | `cd backend && uv run alembic upgrade head` |
| Nova migração | `cd backend && uv run alembic revision --autogenerate -m "descrição"` |
| Teste de estabilidade (30 min, 6 conexões) | `cd backend && uv run python ../scripts/estabilidade.py` |
| Validar o conteúdo do jogo | `cd backend && uv run python -m app.content.validate` |
| Gerar os tipos TypeScript | `cd frontend && pnpm gen:types` |
| Copiar o guia do jogador, o resumo e a atribuição para o app | `cd frontend && pnpm gen:guia` |
| Redesenhar os mapas da cripta | `cd frontend && pnpm gen:mapa` |
| Testes do backend | `cd backend && uv run pytest && uv run ruff check .` |
| Tipos do backend | `cd backend && uv run pyright` |
| Testes do frontend | `cd frontend && pnpm lint && pnpm typecheck && pnpm test` |

Dependências só com `uv` (backend) e `pnpm` (frontend).

Como o projeto é organizado: [arquitetura.md](arquitetura.md).
