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

## Mensagens de commit

[Conventional Commits](https://www.conventionalcommits.org/pt-br/) em português:
`tipo(área): o que mudou`, em uma linha, dizendo o efeito.

- Tipos: `feat`, `fix`, `docs`, `test`, `build`, `ci`, `chore`, `refactor` e `perf`.
- A área é opcional, em minúsculas e sem acento: `painel`, `portao`, `telao`, `link-externo`...

Por exemplo:

- `feat(painel): aviso, junto das salas, de quem vê a sala aberta`
- `fix(link-externo): convite apagado no meio do pedido é recusado, sem erro 500`

## Abrir uma issue

Use os modelos de **erro** ou **sugestão**. Num erro, diga o que você fez, o que esperava e o
que aconteceu. **Não cole** senha do mestre, PIN, código da sala, link do telão ou de fichas,
endereço IP nem arquivos de `data/` e `backups/`. Falha de segurança não vai em issue: veja
[SECURITY.md](SECURITY.md).

Se o assunto revela a história, comece o título com `[spoiler]`.

## Abrir um pull request

1. Para uma mudança grande, abra uma issue antes.
2. Crie um ramo a partir de `main` e faça commits pequenos.
3. Rode `scripts/check.sh`.
4. Abra o PR preenchendo o modelo: o que muda, por quê e como você testou. Mudança visual vem
   com captura de tela, feita com dados de mentira.
