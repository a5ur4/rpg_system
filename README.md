# A Cripta do Último Juramento

One-shot de RPG medieval para iniciantes (D&D 5e, SRD 5.2.1), com uma aplicação web
para o celular dos jogadores, o notebook do mestre e um telão.

Há dois jeitos de rodar: **com Docker** (recomendado) ou direto no computador. Nos dois,
todos os aparelhos ficam no mesmo Wi-Fi e o banco fica em `data/`. Use um de cada vez.

## No dia do jogo

```sh
scripts/jogar.sh
```

Copia os dados, sobe o app com Docker, mostra o endereço, o QR code, a senha do mestre e o link
do telão, e impede o computador de suspender. Ele sobe o app que já está construído: depois de
baixar uma versão nova do projeto, use `scripts/jogar.sh --atualizar`. Sem Docker:
`scripts/jogar.sh --sem-docker`. Para zerar a sessão mantendo fichas e imagens:
`scripts/jogar.sh zerar`. Para desligar: `scripts/jogar.sh parar`. Véspera, hora do jogo e
problemas: [docs/dia-do-jogo.md](docs/dia-do-jogo.md).

## Instalação do zero

```sh
git clone ENDERECO-DO-REPOSITORIO cripta
cd cripta
scripts/jogar.sh
```

Precisa de Linux, `git`, `curl`, `python3` e Docker (ou, sem Docker, o que está em
[Sem Docker](#sem-docker)). Na primeira vez é preciso internet; depois, não.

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

### Fichas preenchidas de casa

Dias antes da sessão, os jogadores podem montar a ficha por um link temporário na internet
(Tailscale Funnel, porta 8443), que só serve para isso:

```sh
scripts/acesso-externo.sh ligar      # e depois: estado, desligar
```

Passo a passo, mensagem para o grupo e problemas comuns:
[docs/fichas-antes-da-sessao.md](docs/fichas-antes-da-sessao.md). Precisa do app rodando com
Docker.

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

## Telas do jogador

| Endereço | O que é |
|---|---|
| `/entrar` | código da sala, nome e PIN. O link do QR code é `/entrar?codigo=…` |
| `/jogador` | montar a ficha e, depois de terminada, jogar com ela |
| `/ajuda` | o guia do jogador |

## Painel do mestre e telão

No notebook do mestre, abra `/mestre` (há um link na primeira página) e entre com a senha do
mestre. Para o telão:

1. Use o link do telão que o `scripts/jogar.sh` mostra no terminal; ele é o mesmo a cada vez.
2. Abra o link no navegador da TV, ou numa janela levada para a TV, e toque em **Tela cheia**.

Sem o `jogar.sh`, gere o link no painel, em **Mesa e backup → Gerar link do telão**. Um link
novo desliga os telões abertos com o anterior, inclusive o do terminal; o `jogar.sh` seguinte
cria outro.

O telão só mostra: quem escolhe o que aparece é o painel, que tem ao lado uma prévia do que
está na TV.

Antes do jogo, envie as imagens em **Imagens** (a lista **Falta enviar** diz quais são; veja
[docs/imagens-necessarias.md](docs/imagens-necessarias.md)). O título de cada imagem aparece
para os jogadores. Sem imagem, as telas mostram o nome no lugar: a sessão funciona sem nenhuma.

## Material para imprimir (opcional)

```sh
scripts/imprimir.sh
```

Gera todos os PDFs (A4) em `data/impressos/`, com os números que estão no app. Pode rodar com o
app no ar, com ou sem Docker: trabalha numa cópia de `data/` e sobe uma API e um site próprios,
em portas livres e só nesta máquina. Precisa de `uv`, Node e `pnpm` neste computador (também
para quem usa Docker) e, na primeira vez, de internet para baixar o Chromium.

| Arquivo | Para quem | O que é |
|---|---|---|
| `guia-do-mestre.pdf` | mestre | mapa com segredos, roteiro, salas, NPCs, monstros, regras e a folha de controle |
| `controle-de-combate.pdf` | mestre | só a folha de iniciativa e PV (imprima cópias) |
| `mapa-mestre.pdf` · `mapa-jogadores.pdf` | mestre · mesa | o mapa da cripta, com e sem segredos |
| `recortes.pdf` | mestre | cartas do enigma, bilhetes do medalhão e marcadores de poção |
| `cartoes.pdf` | mesa | cartões de monstros e NPCs, sem segredos |
| `resumo-de-regras.pdf` | cada jogador | uma página |
| `ficha-pronta-*.pdf` | jogadores | os seis heróis prontos, duas páginas cada (frente e verso) |
| `ficha-<nome>-*.pdf` | jogadores | cada ficha finalizada no app; quem tem muita magia ganha uma terceira página, só das magias |
| `ficha-em-branco.pdf` | reserva | para preencher a lápis |
| `guia-do-jogador.pdf` | opcional | o guia completo |

Cada PDF só substitui o anterior se sair certo. Se algum falhar, os outros são gerados, o antigo
dele fica na pasta e o comando lista o que faltou e termina com erro.

Na ficha, a história muito longa sai cortada com "…" (o texto completo fica no app); números,
ataques, magias e habilidades nunca são cortados. Nos cartões de mesmo nome (as duas versões do
cavaleiro), dobre a aba de baixo para trás: ela diz ao mestre qual é qual.

Imprima em **A4, escala 100%**; os mapas saem deitados. Depois de mudar fichas, monstros ou o
roteiro, gere de novo. No app, o jogador tem **Imprimir a ficha** na aba Ficha; o mestre, o
mesmo botão na ficha de cada jogador e a lista **Material para imprimir** em Mesa e backup.
Esses documentos (endereços `/imprimir/…`) não abrem pelo link externo.

Os mapas ficam em `content/mapas/` e são desenhados por `cd frontend && pnpm gen:mapa`. No
painel, com uma sala aberta, **Usar o mapa da cripta que vem com o app** põe a versão dos
jogadores no telão, coberta até o mestre revelar.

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
| Testes do frontend | `cd frontend && pnpm lint && pnpm typecheck && pnpm test` |

Dependências só com `uv` (backend) e `pnpm` (frontend).

Como o projeto é organizado: [docs/arquitetura.md](docs/arquitetura.md).
Licença e atribuição: [NOTICE.md](NOTICE.md).
