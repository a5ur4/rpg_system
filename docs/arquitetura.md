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
| `backend/app/api` | Rotas HTTP (ver [`api.md`](api.md)) |
| `backend/app/servicos` | Visões por papel, imagens, backup, acesso e remoção |
| `backend/app/ficha` | Cálculo das fichas |
| `backend/app/realtime` | WebSocket `/ws`: ações da mesa e transmissão |
| `backend/app/content` | Carga e validação de `content/` |
| `backend/alembic` | Migrações. Nenhuma tabela é criada fora delas |
| `frontend/src/app` | Telas |
| `frontend/src/lib/api` | Tipos gerados. Não edite à mão |
| `content/` | Regras, aventura, personagens, monstros e NPCs |
| `data/` | Banco e imagens enviadas (fora do git) |

## Escritas

Dois pedidos ao mesmo tempo podem ler o mesmo estado e um desfazer o outro (salvar a
ficha enquanto ela é finalizada, revelar duas imagens de uma vez). Por isso **todo código
que grava** (rota HTTP ou mensagem do WebSocket) faz a leitura, a conferência, a gravação
e o `commit` dentro de `app.db.escrita.escrita`:

```python
async with escrita(db):
    sala = await sala_de_jogo(db)
    sala.imagens_reveladas = [*sala.imagens_reveladas, imagem_id]
    await db.commit()
```

- É uma trava só por app, em memória: vale porque o servidor é um processo único.
  `SELECT ... FOR UPDATE` não serve, o SQLite o ignora.
- Ao entrar, a sessão esquece o que já tinha lido e devolve a conexão **antes** de esperar a
  vez: quem está com a trava precisa de outras (conferência e tempo real), e uma fila de
  pedidos segurando conexões esgotaria o pool. Releia dentro do bloco o que for usar; um
  objeto carregado antes não é gravado.
- Não é reentrante: funções chamadas de dentro do bloco não abrem outro.
- Deixe fora o que demora e não depende do banco (processar imagem, receber arquivo) e
  apague arquivos só depois do `commit`.
- Por isso há arquivos em `data/uploads` ainda sem registro (um envio no meio do caminho).
  Apague só o que era de um registro removido, nunca "o que o banco não conhece".
- Ao sair do bloco sem erro, o tempo real transmite o que mudou (ver "Eventos em tempo
  real"): grave sempre por aqui, ou as telas não ficam sabendo.
- Só leitura não precisa da trava. A exceção é a entrada no tempo real: nada pode mudar entre
  montar o estado e passar a receber. Ela usa `escrita(db, so_leitura=True)`, que não
  retransmite; num bloco que grava, não use.
- O que dá para recusar sem a trava (um token que não vale) é recusado antes dela, e
  conferido de novo lá dentro: pode ter mudado durante a espera.
- Apagar imagem ou ficha passa por `app.servicos.remocao`, que limpa as referências.
- Cada `commit` dentro do bloco passa antes por `app.servicos.conferencia`: se o estado novo
  deixar alguma visão ilegível, levanta `EstadoInvalido` e nada é gravado. Custa cerca de
  20 ms por gravação com a mesa cheia.
- A leitura das visões é tolerante, item a item (`app.servicos.visao.ler`): o que já está
  gravado e não passa mais no contrato fica de fora e vira aviso para o mestre. Campo novo
  que leia JSON do banco segue a mesma regra.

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

### Sessão

`situacao` (`preparacao`, o padrão, `em-andamento`, `pausada` ou `encerrada`) vai para os
três papéis. O que muda de um papel para outro:

| Dado | Mestre | Jogador | Telão |
|---|---|---|---|
| Vida de monstro e NPC no combate | `pvAtual`, `pvMaximo`, `pvTemporario`, `ca` | `estado` | `estado` |
| Imagens reveladas | `imagensReveladas` (ids) | `imagensReveladas` (`ImagemPublica`) | igual ao jogador |
| Pistas reveladas | `pistasReveladas`: `id`, `pistaId` | `pistas`: `id`, `texto` | igual ao jogador |
| NPCs revelados | `npcsRevelados`: `id`, `npcId` | `npcs`: `id`, `nome`, `aparencia`, `imagem` | igual ao jogador |
| Dados virtuais | `dadosVirtuais`: `todos` e `porJogador` | `dadosVirtuais`: sim ou não | não recebe |
| Modo do telão | `modoTelao` | não recebe | `modo` |

- **Estado aproximado**: `ileso`, `ferido`, `muito-ferido` ou `derrotado`. É obrigatório
  para monstro e NPC em `CombatentePublico`. Os limites de PV de cada um são regra do
  servidor, não do contrato. Depois de uma troca de bloco, ele não fica melhor que antes.
- **Dados virtuais**: vêm desligados. Vale `porJogador[id do personagem]`, se houver;
  senão, `todos`. O servidor resolve isso e manda a cada jogador só o booleano dele.
- **Revelados**: o `id` público é o que o mestre gravou em `pistasReveladas` e
  `npcsRevelados`. Use um opaco ("p-1", "n-1"), nunca o id da pista ou do NPC.
- **Telão**: `modo` é `espera` (o padrão), `cenario`, `imagem`, `mapa` ou `combate`.
  `imagemTelao` é a imagem exibida em `cenario`, `imagem` e `mapa`. O que o telão mostra
  sem imagem vem em `destaque`. As áreas reveladas do mapa ficam em `SessaoMestre.areasMapa`,
  e o servidor cobre o resto da imagem antes de enviar (ver `docs/api.md`).

Esses campos chegam em `sessao.estado`; não há evento próprio para cada um. O mestre ainda
tem `cronometro`, `desfazer` e `avisos` (o que está gravado e não pôde ser lido).

### Personagens, monstros e NPCs

- `escolhas.magias` são as magias preparadas; `escolhas.grimorio`, as do grimório do mago.
  Quantidade e legalidade ficam com o cálculo da ficha.
- `Acao.danos` é uma lista de `{dano, tipoDano}`, um item por tipo do mesmo acerto.
- `nomeOriginal` e `mestre.paginaSrd` de monstro são opcionais (monstro criado pelo
  mestre). Em `content/`, só podem faltar quando há `mestre.adaptacao`.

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
coleção (itens, armas e armaduras contam como uma só; as pistas, somando todas as salas).

`app.content.carregar.carregar_conteudo(pasta)` devolve o conteúdo e a lista de
problemas; o comando `uv run python -m app.content.validate` usa a mesma função.

## Eventos em tempo real

Protocolo, eventos e ações: [`api.md`](api.md#tempo-real-ws). Cada papel tem o seu tipo de
união (`EventoMestre`, `EventoJogador`, `EventoTelao`); o cliente manda `EventoCliente`
(`app/schemas/acoes.py`).

| Peça | Papel |
|---|---|
| `realtime/websocket.py` | conexão, autenticação pela primeira mensagem, respostas |
| `realtime/acoes*.py` e `mesa.py` | o que cada ação faz, quem pode e o desfazer |
| `realtime/transmissao.py` | fila por aparelho, `seq` e a diferença entre visões |
| `servicos/regras_mesa.py` | regras do SRD (funções puras) |

Ninguém publica evento à mão: ao fim de cada `escrita(db)` (menos as `so_leitura`), ainda com
a trava, a visão de cada papel é montada de novo (`servicos/visao.py`) e comparada com a
última enviada. Assim, uma rota REST nova já aparece nas telas, e o filtro de segredos fica
num lugar só. As visões não podem depender da hora atual.

No turno de uma criatura oculta, `turnoCombatenteId` vai nulo para jogador e telão.

## Rede local

Os servidores escutam em `0.0.0.0`. O navegador monta o endereço da API com o host da
própria página e a porta de `NEXT_PUBLIC_API_PORT` (8000). CORS e a origem do
WebSocket aceitam IPs privados e `*.local` (`CORS_ORIGIN_REGEX` muda isso). No modo de
desenvolvimento, o Next libera as mesmas faixas em `allowedDevOrigins`.

Com Docker, `SO_REDE_LOCAL=sim` faz `scripts/docker.sh` incluir `compose.rede-local.yaml`, que
publica as duas portas só no IP da rede e em `127.0.0.1`. Dentro dos contêineres nada muda.

## Acesso externo

Para os jogadores montarem a ficha de casa, `scripts/acesso-externo.sh` publica **só o portão**
(`portao/`, nginx em `127.0.0.1:8480`) pelo Tailscale Funnel. As portas 3000 e 8000 nunca são
publicadas. São duas trancas com a mesma regra, "o que não está na lista não passa":

| Onde | O que faz |
|---|---|
| `portao/nginx.conf.template` | lista de métodos e caminhos; recusa pedido sem o IP em `X-Forwarded-For` (o Funnel sempre o põe, apagando o do visitante); pergunta ao servidor se o convite vale antes de entregar qualquer arquivo; limites por IP; cabeçalhos |
| `app/api/portao.py` | marca do portão, lista de rotas da API, convite, origem e fim do acesso |
| `app/servicos/externo.py` | formato de `data/externo/` (também escrito por `scripts/acesso_externo.py`) |
| `app/servicos/visao.py` (`visao_de_fora`) | o que um jogador de fora recebe, montado campo a campo |

Rota nova que o jogador precise de casa entra nas duas listas (`LIBERADAS` e o `map` do
nginx); os testes (`test_externo.py`, `test_portao.py`) percorrem todas as rotas e falham se
passar algo fora delas. O site escolhe o modo pelo protocolo (`lib/enderecos.ts`): `http` é o
Wi-Fi, com duas portas; `https` é o link externo, com uma só.

Os arquivos do site saem inteiros para quem tem o convite, inclusive os das telas do mestre:
não escreva nome, texto ou id da aventura no código do frontend.

