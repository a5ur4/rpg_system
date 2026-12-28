# Como contribuir

Obrigado pelo interesse. O projeto é em português: código, comentários, mensagens de commit,
issues e documentação. Contribuições ao código entram sob a [MIT](LICENSE); ao conteúdo, sob a
[CC BY 4.0](content/LICENSE) (os caminhos estão em [NOTICE.md](NOTICE.md)).

## Preparar o ambiente

Precisa de Linux, [uv](https://docs.astral.sh/uv/) 0.14 ou mais novo, Node 22 e
[pnpm](https://pnpm.io/) 12. Docker é opcional.

```sh
git clone https://github.com/a5ur4/rpg_system cripta
cd cripta
scripts/dev.sh
```

Isso instala as dependências, cria o banco em `data/` e sobe a API (porta 8000) e o site
(porta 3000) com recarga automática. Com Docker, veja
[Desenvolvimento](docs/instalacao.md#desenvolvimento).

Use só `uv` no backend e só `pnpm` no frontend.

## Verificar antes de enviar

```sh
scripts/check.sh
```

Roda o ruff, o Pyright (tipos do backend), o pytest (com as migrações), a validação do conteúdo,
a conferência dos arquivos gerados, o ESLint, os tipos do site, o Vitest e a construção do site.
É o mesmo que o CI roda.

Para os testes do portão, baixe antes a imagem: `docker pull nginx:1.30.9-alpine`. Os testes de
navegador (Playwright) ficam à parte: [Verificar](docs/instalacao.md#verificar). Rode-os quando
mudar uma tela.

## Estilo do código

- Siga o que está em volta. Nomes e comentários em português; o comentário explica o porquê.
- Python: ruff (linhas de até 100 colunas), tipos anotados, código assíncrono.
- TypeScript no modo estrito, ESLint e Tailwind.
- Os contratos são os schemas Pydantic em `backend/app/schemas`. Depois de mudar um, rode
  `cd frontend && pnpm gen:types`; não edite os tipos gerados à mão.
- Mudança de comportamento vem com teste.
- Leia [docs/arquitetura.md](docs/arquitetura.md). Duas regras não têm exceção: segredo do mestre
  não sai do servidor, e toda gravação passa por `escrita(db)`.
- Banco: mudou um modelo, crie uma migração (`cd backend && uv run alembic revision
  --autogenerate -m "descrição"`).

## Títulos de commits, issues e pull requests

Um padrão só para os três, o do
[Conventional Commits](https://www.conventionalcommits.org/pt-br/), em português:
`tipo(área): o que mudou`, em uma linha. No commit e no pull request, diga o efeito; na issue, o
erro ou o pedido.

- `feat`: algo novo para quem usa.
- `fix`: correção de um erro.
- `docs`: só documentação.
- `test`: só testes.
- `build`: dependências, imagens Docker e construção do app.
- `ci`: o que o GitHub roda a cada envio.
- `chore`: manutenção do repositório, sem mudar o app.
- `refactor`: reorganiza o código, sem mudar o comportamento.
- `perf`: deixa mais rápido ou mais leve.

A área é opcional, em minúsculas e sem acento; sem ela, fica `tipo: o que mudou`. Algumas já
usadas: `api`, `auth`, `imagens`, `tempo-real`, `painel`, `portao`, `telao`, `link-externo`,
`ficha`, `jogar`, `impressao`, `aventura`, `docker`, `deps` e `repo`.

Por exemplo:

- commit: `feat(painel): aviso, junto das salas, de quem vê a sala aberta`
- commit: `fix(link-externo): convite apagado no meio do pedido é recusado, sem erro 500`
- issue: `feat(docker): opção para publicar o site e a API só no endereço da rede local`
- pull request: `fix(imagens): o original enviado é guardado sem localização nem outros metadados`

## Ramos

Todo ramo sai de `main` e se chama `tipo/área-descrição`, em minúsculas, sem acento e com
hífens: `fix/imagens-metadados`. Sem área, `tipo/descrição`.

## Abrir uma issue

Use os modelos de **erro** ou **sugestão** e complete o título, que já vem com o tipo. Num erro,
diga o que você fez, o que esperava e o que aconteceu. **Não cole** senha do mestre, PIN, código
da sala, link do telão ou de fichas, endereço IP nem arquivos de `data/` e `backups/`. Falha de
segurança não vai em issue: veja [SECURITY.md](SECURITY.md).

Se o assunto revela a história, ponha `[spoiler]` logo depois do prefixo:
`fix(aventura): [spoiler] ...`.

## Abrir um pull request

Uma issue só é concluída por pull request: um para cada issue, com `Closes #n` no corpo (o
número da issue no lugar do `n`).

1. Para uma mudança grande, abra uma issue antes.
2. Crie um [ramo](#ramos) a partir de `main` e faça commits pequenos.
3. Rode `scripts/check.sh` e, se mudar uma tela, os testes de navegador.
4. Abra o pull request com o título no padrão e o modelo preenchido: o que muda, por quê e como
   você testou. Mudança visual vem com captura de tela, feita com dados de mentira.
5. Deixe o CI verde.

O repositório usa só **Rebase and merge**: cada commit entra na `main` como está, sem commit de
merge. Por isso cada commit do pull request segue o
[padrão de título](#títulos-de-commits-issues-e-pull-requests) e faz sentido sozinho; commits de
ajuste são reorganizados antes do merge. Em pull requests empilhados, depois do merge do de baixo,
o de cima precisa ser rebaseado sobre a `main`.

Nenhum pull request é incorporado sem a autorização explícita do mantenedor, e não se envia
commit direto para `main`.
