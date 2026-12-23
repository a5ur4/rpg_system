# Arquitetura

FastAPI (um único processo) com SQLAlchemy 2 assíncrono e SQLite; Next.js (App Router)
com TypeScript e Tailwind. Tempo real por WebSocket nativo.

## Regra principal: o servidor filtra segredos antes de enviar

Jogadores e telão nunca recebem um dado só do mestre, nem escondido na tela. O
navegador não filtra nada: se chegou ao aparelho, considere que o jogador viu.

- Monstro, NPC e sala separam `publico` e `mestre`. Para jogador e telão vai só `publico`.
- PV, CA e estatísticas de monstro, rolagens secretas, registro `mestre`, combatentes
  `oculto` e imagens não reveladas não saem para jogador nem telão.
- Os tipos públicos não herdam dos tipos do mestre (nem o contrário). Passar um objeto
  do mestre onde se espera um público é erro de validação, e `tests/test_segredos.py`
  garante que os eventos públicos não alcançam nenhum tipo do mestre.
- Ao montar a versão pública, copie os campos um a um. Não despeje o objeto do mestre.
- O tipo não filtra o **conteúdo**: cabe ao servidor não pôr segredo em `nome`, `texto`
  ou `condicoes`, e remover combatentes ocultos e itens `mestre` das listas.
- Ids de sala, monstro e NPC podem entregar a surpresa. As visões públicas não os levam.

## Pastas

| Pasta | O que há |
|---|---|
| `backend/app/schemas` | Contratos Pydantic, a única fonte da verdade |
| `backend/app/models` | Tabelas (as colunas JSON guardam objetos dos schemas) |
| `backend/app/db` | Engine e sessão assíncronos |
| `backend/app/api` | Rotas HTTP (hoje só `GET /api/health`) |
| `backend/app/realtime` | WebSocket `/ws` (hoje só saudação e ping) |
| `backend/app/content` | Carga e validação de `content/` |
| `backend/alembic` | Migrações. Nenhuma tabela é criada fora delas |
| `frontend/src/app` | Telas |
| `frontend/src/lib/api` | Tipos gerados. Não edite à mão |
| `content/` | Regras, aventura, personagens, monstros e NPCs |
| `data/` | Banco e imagens enviadas (fora do git) |

## Contratos

No Python os campos são `snake_case`; no JSON (API, WebSocket e `content/`),
`camelCase`. Campo desconhecido é erro. Ids são em kebab-case. Textos em pt-BR, com o
nome em inglês em `nomeOriginal`. Distâncias em metros (1,5 m = 5 pés).

| Módulo | Contratos |
|---|---|
| `regras.py` | Espécie, classe (características por nível), antecedente, talento, perícia, magia, arma, maestria, armadura, item, condição, glossário, métodos de atributos |
| `personagem.py` | `escolhas` (do jogador), `derivados` (calculados) e `estado` (da sessão) |
| `criaturas.py` | Monstro e NPC, com `publico` e `mestre` |
| `aventura.py` | Aventura e salas, com `publico` e `mestre` |
| `imagem.py` | Imagem (`arquivo` é só o nome) e imagem pública (com `url`) |
| `sessao.py` | Sessão nas três visões, combate, rolagens e registro |
| `eventos.py` | Mensagens do WebSocket |

Depois de mudar um schema, rode `cd frontend && pnpm gen:types` e faça commit do
arquivo gerado. `scripts/check.sh` falha se ele estiver desatualizado.

Para marcar que um campo aponta para outra entidade, use os tipos `IdEspecie`,
`IdMonstro` etc. de `base.py`: a validação de conteúdo confere a referência sozinha.

### Rolagens

`fonte` é `fisico` (o padrão) ou `virtual`; dados d4, d6, d8, d10, d12, d20 e d100.
Em `NovaRolagem`, o dado físico informa os `resultados`; no virtual o servidor sorteia.

Regra única, validada pelos schemas (`NovaRolagem`, `Rolagem` e `RolagemPublica`):

| `modo` | Dado e `quantidade` | `resultados` | `total` |
|---|---|---|---|
| `normal` | qualquer dado, 1 a 20 | um por dado | soma + `modificador` |
| `vantagem` | só `d20`, `quantidade` 1 | os **dois** d20 rolados | o maior + `modificador` |
| `desvantagem` | só `d20`, `quantidade` 1 | os **dois** d20 rolados | o menor + `modificador` |

`quantidade` conta os dados que entram no `total`, por isso continua 1 com vantagem.
Vale igual para dado físico (o jogador informa os dois) e virtual (o servidor sorteia
os dois).

### Datas

Toda data dos contratos tem fuso. Nas tabelas, use `app.db.tipos.DataHoraUTC` (nunca
`DateTime` direto): o SQLite descarta o fuso, e esse tipo grava em UTC, devolve com fuso e
recusa data sem fuso.

## Conteúdo

| Arquivo | Formato |
|---|---|
| `content/rules/{especies,classes,antecedentes,talentos,pericias,magias,armas,armaduras,itens,condicoes,maestrias,glossario}.json` | lista |
| `content/rules/atributos.json` | objeto |
| `content/adventure/aventura.json` | objeto, com as salas dentro |
| `content/adventure/imagens.json` | lista de imagens esperadas |
| `content/{characters,monsters,npcs}/<id>.json` | um objeto por arquivo, com o nome igual ao `id` |

Markdown pode ficar em qualquer pasta. JSON com outro nome ou em outro lugar é erro.
Os tipos precisam bater (`"10"` não vale como número). Os ids não se repetem em cada
coleção (itens, armas e armaduras contam como uma só). Os arquivos atuais são
**exemplos mínimos**, sem conferência com o SRD, para serem substituídos.

`app.content.carregar.carregar_conteudo(pasta)` devolve o conteúdo e a lista de
problemas; o comando `uv run python -m app.content.validate` usa a mesma função.

## Eventos em tempo real

Envelope: `{"tipo": "...", "dados": {...}}`. Cada papel tem o seu tipo de união:
`EventoMestre`, `EventoJogador` e `EventoTelao` (servidor → cliente) e `EventoCliente`.

| `tipo` | Mestre | Jogador | Telão |
|---|---|---|---|
| `sistema.conectado`, `sistema.pong`, `sistema.erro` | sim | sim | sim |
| `sessao.estado` | `SessaoMestre` | `SessaoJogador` | `SessaoTelao` |
| `telao.imagem` | imagem pública | imagem pública | imagem pública |
| `sala.atualizada` | `Sala` | `SalaPublico` | `SalaPublico` |
| `combate.atualizado` | com PV, CA e ocultos | sem eles | sem eles |
| `rolagem.registrada` | `Rolagem` | `RolagemPublica` | `RolagemPublica` |
| `registro.adicionado` | `RegistroEvento` | `RegistroPublico` | `RegistroPublico` |
| `personagem.atualizado` | qualquer ficha | só a própria | não recebe |
| `personagem.resumo` | não recebe | `PersonagemResumo` | `PersonagemResumo` |

Cliente → servidor: `sistema.ping`.

No turno de uma criatura oculta, `turnoCombatenteId` vai nulo para jogador e telão.

Ainda não há autenticação nem papéis no `/ws`. Antes de enviar qualquer evento além
dos de sistema, o servidor precisa identificar o papel da conexão, sem confiar no que
o cliente declara.

## Rede local

Os servidores escutam em `0.0.0.0`. O navegador monta o endereço da API com o host da
própria página e a porta de `NEXT_PUBLIC_API_PORT` (8000). CORS e a origem do
WebSocket aceitam IPs privados e `*.local` (`CORS_ORIGIN_REGEX` muda isso). No modo de
desenvolvimento, o Next libera as mesmas faixas em `allowedDevOrigins`.
