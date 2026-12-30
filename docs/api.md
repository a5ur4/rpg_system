# API REST

Base: `http://<computador>:8000`. Corpos e respostas em JSON, com campos em `camelCase`
(tipos em `frontend/src/lib/api/tipos.ts`). O esquema completo está em `/docs` (Swagger)
com o servidor no ar. A sessão ao vivo (combate, dados, PV) usa o [WebSocket](#tempo-real-ws).

## Acesso e permissões

Entre em uma das rotas `/api/acesso/*` e mande o token em toda chamada:
`Authorization: Bearer <token>`. O login também grava um cookie `HttpOnly`
(`cripta_mestre`, `cripta_jogador` ou `cripta_telao`) que **só** serve para abrir arquivos
de imagem, para o `<img src>` funcionar. No frontend, o login precisa de
`fetch(..., { credentials: "include" })`.

| Quem | Como entra |
|---|---|
| Mestre | senha (`SENHA_MESTRE`) |
| Jogador | código da sala, nome e PIN de 4 dígitos. Nome novo cria o jogador; o mesmo nome e PIN voltam de outro aparelho |
| Telão | chave do link que o mestre gera; só leitura |

Sem token válido: `401`. Papel sem permissão, ou ficha de outro jogador: `403`. Após 5
erros em 5 minutos (senha e telão por IP, PIN por nome, código da sala com 10 por IP):
`429` com `Retry-After`. No banco ficam só os hashes dos tokens, dos PINs e da chave do
telão. A sala aceita até 12 jogadores.

**Prazo.** A sessão vale 7 dias contados do login (o mesmo prazo do cookie), para mestre,
jogador e telão; usar o app não renova. Vencida, responde `401` na API e nas imagens, e o
WebSocket fecha com `4401`: é entrar de novo (o telão abre o link outra vez). As sessões do
mestre também caem quando a senha muda (vale a partir do reinício do servidor), inclusive as
que voltarem com uma cópia antiga do banco.

## Erros

`{"detail": "mensagem em português"}`. Em `/finalizar`, `detail` é
`{"mensagem", "erros": [...], "pendencias": [...]}`, com itens `{"campo", "mensagem"}`.

| Código | Quando |
|---|---|
| 401, 403, 429 | acesso (acima) |
| 404 | não existe, ou imagem não revelada |
| 409 | conflito (já tem personagem, ficha finalizada, id repetido, mesa cheia, jogador com ficha) |
| 413 | imagem acima de 15 MB, pedido grande demais ou backup grande demais para restaurar |
| 422 | dados inválidos, imagem que não é PNG/JPG/WebP ou backup inválido |

## Rotas

M = mestre, J = jogador, T = telão. "J (própria)" = só a ficha do próprio jogador.

### Acesso

| Rota | Quem | O que faz |
|---|---|---|
| `GET /api/health` | todos, sem token | servidor e banco |
| `POST /api/acesso/mestre` | sem token | `{"senha"}` → `{"token", "papel"}` |
| `POST /api/acesso/jogador` | sem token | `{"codigo", "nome", "pin"}` → `{"token", "papel", "jogadorId", "nome"}` |
| `POST /api/acesso/telao` | sem token | `{"chave"}` → `{"token", "papel"}` |
| `GET /api/acesso` | M J T | quem sou |
| `DELETE /api/acesso` | M J T | sair |

O `nome` do jogador é guardado sem caracteres invisíveis, em NFC e sem espaços repetidos;
o limite de 80 caracteres vale depois disso, e acima de 1000 o texto é recusado sem ser
arrumado. O caractere NUL (U+0000) em qualquer texto é
recusado com `422` (no WebSocket, `sistema.erro`).

### Jogo

| Rota | Quem | O que faz |
|---|---|---|
| `GET /api/regras` | M J T | espécies, classes, antecedentes, talentos, perícias, magias, equipamento e métodos de atributo |
| `GET /api/sessao` | M J T | estado da sessão na visão do papel (`SessaoMestre`, `SessaoJogador`, `SessaoTelao`) |

### Personagens

| Rota | Quem | O que faz |
|---|---|---|
| `GET /api/personagens` | M: todas; J: a sua | fichas completas |
| `GET /api/personagens/grupo` | M J T | resumo de todos (sem escolhas) |
| `GET /api/personagens/prontos` | M J | personagens de `content/characters`, com os `derivados` calculados pelo app |
| `POST /api/personagens/previa` | M J | calcula `{"escolhas"}` sem salvar |
| `POST /api/personagens` | M J | cria: `{}`, `{"escolhas"}` ou `{"prontoId"}`. M pode mandar `jogadorId`. Um por jogador |
| `GET /api/personagens/{id}` | M, J (própria) | uma ficha |
| `PUT /api/personagens/{id}` | M, J (própria) | salva `{"escolhas"}`, mesmo incompletas. Só rascunho |
| `DELETE /api/personagens/{id}` | M, J (própria, rascunho) | apaga |
| `POST /api/personagens/{id}/finalizar` | M, J (própria) | confere tudo e cria o `estado` de jogo |
| `POST /api/personagens/{id}/reabrir` | M | volta a rascunho |
| `POST /api/personagens/{id}/retrato` | M, J (própria) | `multipart`, campo `arquivo`. Vale também com a ficha finalizada |
| `DELETE /api/personagens/{id}/retrato` | M, J (própria) | tira o retrato |

`PUT` e `POST` devolvem `{"personagem", "erros", "pendencias"}`. `erros` são escolhas
ilegais; `pendencias`, o que falta. Só `/finalizar` exige as duas listas vazias. Enquanto
faltam espécie, classe ou antecedente, o que pode vir deles não é acusado como erro.

Limites do que se manda em `escolhas` (`422` acima deles): `nome` com até 80 caracteres,
os outros textos com até 10.000, listas e `opcoes` com até 100 itens.

Ao finalizar, o `estado` começa com PV cheio, o inventário e o ouro do equipamento e, para
humanos, Inspiração Heroica. Se o mestre reabrir com a sessão fora de `preparacao`, o
estado de jogo (PV, inventário, gastos) é mantido ao finalizar de novo.

Começa equipado: a armadura e o escudo que entram na CA, o foco de conjuração e uma só arma,
a de melhor ataque (no empate, as de Maestria; com escudo, nunca de duas mãos). Se
`escolhas.equipados` trouxer ids de itens (os prontos trazem) e todos estiverem no
inventário, vale essa lista.

### Imagens

| Rota | Quem | O que faz |
|---|---|---|
| `POST /api/imagens` | M | `multipart`: `arquivo`, `tipo` (`cenario`, `personagem`, `monstro`, `npc`, `mapa`), `titulo` e, opcional, `id` de uma imagem esperada |
| `GET /api/imagens` | M | todas, com `revelada`, `associacoes`, `url` e `urlMiniatura` |
| `GET /api/imagens/esperadas` | M | o que `content/adventure/imagens.json` pede e se já foi enviado |
| `GET /api/imagens/visiveis` | M J T | as públicas (`id`, `tipo`, `titulo`, `url`) |
| `GET /api/imagens/{id}/arquivo` | M; J T só se pública | `?versao=otimizada` (padrão), `miniatura` ou `original` (só M) |
| `PATCH /api/imagens/{id}` | M | `{"titulo"?, "tipo"?}` |
| `PUT /api/imagens/{id}/arquivo` | M | troca o arquivo, mantendo o id; num mapa, as áreas reveladas voltam a ficar cobertas |
| `DELETE /api/imagens/{id}` | M | apaga arquivos, associações e referências |
| `PUT /api/imagens/{id}/revelada` | M | `{"revelada": true}` |
| `PUT /api/imagens/{id}/associacao` | M | `{"alvoTipo": "sala" \| "monstro" \| "npc" \| "personagem", "alvoId"}` |
| `DELETE /api/imagens/{id}/associacao?alvoTipo=&alvoId=` | M | desfaz |

Uma imagem é **pública** quando está em `imagensReveladas`, é a `imagemTelao` num modo que
a exibe (`cenario`, `imagem`, `mapa`), é retrato de um personagem ou é de um NPC revelado.
Cenário da sala e imagem de combatente só aparecem se a imagem já for pública. O `titulo`
vai para jogadores e telão: não entregue a surpresa nele.

A imagem enviada no lugar de uma esperada (`id` como `npc-cavaleiro-em-paz`) ganha um **id
público** opaco: é ele que jogador e telão veem em `ImagemPublica` e nas `url`, também em
`cenarioImagemId`, `imagemId` e `retratoImagemId` das visões deles. O mestre usa o `id`
interno; a rota do arquivo aceita os dois.

Envio: PNG, JPG ou WebP (conferido pelo conteúdo), até 15 MB e 50 megapixels. O servidor
gera o nome, guarda o original e cria a versão otimizada (até 1920 px) e a miniatura (até
320 px), em WebP e 8 bits por canal, em `data/uploads`. A orientação do EXIF é aplicada,
mesmo que o resto dele esteja estragado; se não der para ler a orientação, a imagem entra sem
girar. As `url` são relativas à API e mudam quando o arquivo é trocado.

Nenhuma das três versões guarda metadados: EXIF (com o GPS), XMP, IPTC, comentários e o que
vier depois do fim da imagem (a segunda foto de um MPO, o vídeo de uma foto com movimento) saem.
O perfil de cor fica. O original mantém o formato e não é recomprimido, salvo em dois casos:
quando o EXIF pede giro e quando tirar os metadados mudaria o desenho (um JPEG com bytes
estragados). Aí ele é regravado já em pé (JPEG com as mesmas tabelas de qualidade; uma
animação fica só com o primeiro quadro; se passasse de 15 MB, é reduzido). Imagens enviadas
antes desta regra, inclusive as que voltam de um backup, continuam como estavam: para
limpar uma, envie o arquivo de novo.

**Mapa** (`tipo: "mapa"`): jogador e telão só recebem as áreas que o mestre revelou
(`sessao.mapa`); o resto vem coberto pelo servidor. Sem área nenhuma, tudo coberto. A `url`
pública leva `&m=…`, que muda com as áreas e cobre o mapa mesmo para quem também tem o cookie
do mestre (telão aberto no notebook dele). O mestre, pela `url` de `ImagemMestre`, vê inteiro.

### Monstros e NPCs (só o mestre)

| Rota | O que faz |
|---|---|
| `GET /api/monstros` · `GET /api/monstros/{id}` | os de `content/` com as mudanças do mestre |
| `POST /api/monstros` | cria (`Monstro` com `id` novo) |
| `PUT /api/monstros/{id}` | edita; o arquivo original não muda |
| `DELETE /api/monstros/{id}` | apaga o criado, ou devolve o original editado ao que era |

O mesmo para `/api/npcs`.

### Ferramentas do mestre

| Rota | O que faz |
|---|---|
| `GET /api/mestre/sala-de-jogo` | `codigo` e `urlJogadores` (para o QR code) |
| `POST /api/mestre/telao-link` | link novo do telão; o anterior para de valer |
| `POST /api/mestre/zerar` | a mesa volta ao começo (`204`): saem sala atual, cartões, revelações, mapa, combate, cronômetro, registro, rolagens e desfazer, e os personagens voltam ao estado inicial. Ficam jogadores, PINs, fichas, retratos, imagens, monstros editados, código e link do telão |
| `GET /api/mestre/aventura` | a aventura completa, com os cenários associados |
| `GET /api/mestre/jogadores` | quem entrou e qual ficha tem |
| `PUT /api/mestre/jogadores/{id}/pin` | `{"pin"}`: redefine o PIN e desconecta os aparelhos |
| `DELETE /api/mestre/jogadores/{id}` | remove o jogador (ex.: nome digitado errado), desconecta os aparelhos e libera a vaga. Se ele tiver ficha, `409`; com `?apagarFicha=true`, apaga também a ficha, o retrato que ele enviou e as referências |
| `GET /api/mestre/telao` | o que o telão recebe agora (`SessaoTelao`), para a prévia do painel |
| `GET /api/mestre/celulares` | o cartão aberto nos celulares (`Destaque` ou `null`), para a prévia |
| `GET /api/mestre/roteiro` | `{"texto"}`: `docs/aventura.md` em Markdown (404 se o arquivo não está no computador) |
| `GET /api/mestre/impressos` | o que o material impresso do mestre usa além das rotas acima: regras do mestre, cartas do enigma, sussurros, os dois mapas em SVG e a iniciativa dos monstros |
| `POST /api/imagens/mapa-do-app` | cria a imagem `mapa-da-cripta` com o mapa dos jogadores que vem com o app (`409` se ela já existe) |
| `GET /api/telao/entrada` | **mestre e telão**: `codigo` e `urlJogadores`, para o QR code da tela de espera |
| `GET /api/mestre/backup` | baixa o ZIP com o banco (JSON) e as imagens |
| `POST /api/mestre/backup` | restaura: o corpo é o próprio ZIP. **Substitui tudo** |

Os links usam `ENDERECO_LAN` (fora do contêiner, detectado se faltar) e `PORTA_WEB`, e
apontam para as telas `/entrar?codigo=` e `/telao?chave=` do site.

O backup não leva tokens nem a senha do mestre. Depois de restaurar, o mestre segue
conectado (até o [prazo](#acesso-e-permissões) da sessão dele); jogadores entram de novo com o
mesmo PIN e o telão abre o link outra vez. Entra backup da mesma versão do banco e o da revisão
`0004` (a anterior aos cartões do telão).

Um arquivo de imagem que sumiu de `data/uploads` não impede o backup:

- a exportação traz, no cabeçalho `X-Imagens-Sem-Arquivo`, os ids (separados por vírgula)
  das imagens com alguma versão faltando. Sem o cabeçalho, está tudo lá;
- a restauração traz o resto e responde `{"registros", "arquivos", "imagensSemArquivo"}`,
  com `id` e `titulo` de cada imagem que ficou sem arquivo. O registro e as associações
  ficam: envie o arquivo de novo com `PUT /api/imagens/{id}/arquivo`.

A restauração apaga de `data/uploads` só os arquivos das imagens que deixaram de existir.
Um envio feito durante a restauração vale sobre o que foi restaurado; se o que ele ia mudar
não existe mais (ou a imagem esperada já está ocupada), responde `404`, `403` ou `409` e não
grava nada. A exportação responde `413` se o ZIP passar do que a restauração aceita (2 GB,
com até 50 MB de dados).

As escritas são atendidas uma de cada vez: se `salvar` e `finalizar` chegam juntos, o
segundo já encontra o resultado do primeiro (e pode receber `409` ou `422`).

```sh
# Remove um jogador criado por engano (com ficha, acrescente ?apagarFicha=true)
curl -s $API/api/mestre/jogadores -H "Authorization: Bearer $M"
curl -s -X DELETE $API/api/mestre/jogadores/ID -H "Authorization: Bearer $M"
```

## Acesso externo (fichas de casa)

Ligado por `scripts/acesso-externo.sh`. O navegador de fora fala com o portão (nginx, perfil
`externo` do compose), em um endereço só (`https://<computador>.ts.net:8443`) para site, API e
WebSocket. O portão põe em tudo o cabeçalho `X-Cripta-Portao` (segredo de
`data/externo/marca`) e o IP real em `X-Cripta-Ip`, por cima do que o navegador mandar.

No servidor, um pedido **com** a marca é de fora; com marca errada, `403`; sem marca, nada
muda. De fora:

- só as rotas abaixo; o resto é `404`, inclusive rota criada depois:
  `POST /api/acesso/jogador`, `GET|DELETE /api/acesso`, `GET /api/regras`,
  `GET /api/personagens/prontos`, `POST /api/personagens/previa`, `POST /api/personagens`,
  `PUT|DELETE /api/personagens/{id}`, `POST /api/personagens/{id}/finalizar`,
  `POST /api/personagens/{id}/retrato`, `GET /api/imagens/{id}/arquivo` e `/ws`;
- cookie `cripta_convite` válido e sessão em `preparacao`, senão `401` ou `403` com o
  cabeçalho `X-Cripta-Fora` (`sem-convite` ou `mesa-comecou`);
- `Origin`, quando vem, exatamente igual ao endereço do link, em qualquer método (senão
  `403`); para gravar, ele é obrigatório;
- só token de **jogador** (mestre e telão: `403`), cookies `Secure`;
- fichas vão como no primeiro dia (sem o que a mesa fez) e só com o retrato que o próprio
  jogador enviou; o arquivo de imagem, só o que ele enviou;
- no WebSocket, só `sistema.*`: nenhuma ação na mesa. O `sessao.estado` leva a própria ficha e,
  do grupo, nome, jogador, espécie e classe. Fechamento `4403`: o acesso externo acabou,
  recarregue a página.

| Rota | Quem | O que faz |
|---|---|---|
| `POST /api/externo/convite` | de fora, sem token | `{"convite"}` → cookie `cripta_convite` (`204`) |
| `GET /api/externo/conferir` | o portão | o convite do cookie vale? `204`, `401` ou `403` |
| `GET /api/mestre/externo` | M | `{ligado, expiraEm, endereco, encerrado, jogadores}`; `jogadores`: `{nome, ficha, heroi, ultimaEntrada}` de toda a mesa, `ficha` = `pronta`, `rascunho` ou `sem-ficha` (vazio se o link nunca foi ligado) |
| `DELETE /api/mestre/externo` | M | encerra o convite e desconecta quem está por fora |

No Wi-Fi as duas rotas `/api/externo/*` respondem `404`.

**Convite.** O link é `…/convite#CODIGO.SEGREDO`: o que vem depois do `#` não vai para o
servidor; a página o troca pelo cookie. Só o hash fica em `data/externo/convite.json`. Cada
`ligar` cria outro; vence sozinho (padrão: 7 dias); iniciar a sessão o encerra de vez, mesmo
que o começo seja desfeito. Entradas e recusas ficam em `data/externo/entradas.jsonl`, sem PIN
nem convite. Nada disso entra no backup.

**Limites de fora** (em 5 minutos, separados dos do Wi-Fi): 10 erros de código ou PIN por IP,
5 de PIN por IP e nome, 60 no total; 30 por nome em um dia (o mestre libera trocando o PIN).
Jogadores novos criados por fora: até 6 (`ligar --vagas`). No portão: 20 pedidos por segundo
(rajada de 120) e 30 conexões por IP, corpo de até 256 KB (16 MB no retrato).

## Tempo real (`/ws`)

`ws://<computador>:8000/ws`. Toda mensagem é JSON; os tipos são `EventoMestre`,
`EventoJogador`, `EventoTelao` (servidor) e `EventoCliente` (cliente).

```
cliente  → {"tipo": "sistema.autenticar", "dados": {"token": "..."}, "ref": "1"}
servidor → {"tipo": "sessao.estado", "seq": 1798000000001, "dados": {...}}
servidor → {"tipo": "acao.confirmada", "seq": 1798000000002, "dados": {"ref": "1"}}
```

1. Ao conectar chega `sistema.conectado` (`servidorEm` serve para acertar o relógio;
   `instancia` muda a cada vez que o servidor sobe).
2. Mande `sistema.autenticar` com o token do login. O papel vem do token. Antes disso, só
   `sistema.ping` funciona.
3. Chega `sessao.estado`, o estado completo do papel; depois, só o que mudar.
4. Cada ação é `{"tipo", "dados", "ref"?}` e termina em `acao.confirmada` ou `sistema.erro`
   (mensagem em português), com o mesmo `ref`. Os eventos da própria ação chegam antes.

**Limites da conexão**

- Mensagem de até 64 KiB (4 KiB pelo link externo). Acima disso o servidor fecha com `1009`
  (é o `--ws-max-size` do uvicorn; quem sobe o app de outro jeito recebe `sistema.erro`).
- Sem `sistema.autenticar` em 10 segundos, a conexão fecha com `1008`; `sistema.ping` não
  adia o prazo.
- Até 32 conexões sem login ao mesmo tempo (o Wi-Fi e o link externo contam à parte).
  Chegando mais uma, a que espera há mais tempo fecha com `1013`.
- `combate.iniciar` aceita até 100 `personagemIds` e `dados.rolar`, até 20 `resultados`.

**Regras para o cliente**

- `seq` cresce a cada mensagem (inclusive depois de reiniciar o servidor); há saltos.
- Ao reconectar, autentique de novo e **troque** o estado pelo `sessao.estado` recebido.
- Fechamento `4401`: o token não vale (prazo vencido, senha do mestre trocada, PIN
  redefinido, jogador removido, link novo do telão, saída): pare de tentar e entre de novo.
- **Qualquer outro fechamento: reconecte**, com espera crescente e um aviso na tela. Inclui
  `1012` (o servidor reiniciou), `1013`, `1011` e `1006` (a rede caiu ou mudou). O site
  espera 0,5, 1, 2, 4 e depois 8 segundos entre as tentativas, sem desistir.
- Celular que dormiu ou trocou de rede pode ter um WebSocket que parece aberto e está
  morto. Ao voltar (`visibilitychange`, `online`), mande `sistema.ping` e reconecte se nada
  chegar em poucos segundos.
- Sem resposta, uma ação enviada pode ou não ter sido gravada. Mande a ação com um `ref`
  que não se repita (nem depois de recarregar a página) e, depois de entrar de novo,
  pergunte: `sistema.conferir` com `{ref, instancia}` (a `instancia` de quando a ação saiu).
  A resposta é `acao.conferida` com `{ref, aplicada, mensagem}`. `aplicada: true` é gravada;
  `false` não foi (com o motivo, se houve recusa) e não será, mesmo que a mensagem chegue
  atrasada; `null` quer dizer que o servidor reiniciou: confira o `sessao.estado`.
- **Pergunte logo ao voltar: o servidor não guarda as respostas para sempre.** Cada token tem
  as 500 mais recentes, e cada jogador (ou o mestre, ou o telão), 1.000 somando os tokens; aí
  perde o token que mais guarda. Muitas perguntas ou entradas não apagam as de outra pessoa.
  A ação ainda sendo gravada nunca é esquecida. Por um `ref` esquecido a resposta é `false`,
  mesmo que a ação tenha entrado.
- Nada é enviado antes de estar gravado, e a ordem é a das gravações, venham elas do
  WebSocket ou da API REST. Um aparelho lento não atrasa os outros: é desconectado.

### Eventos do servidor

| `tipo` | Quem | `dados` e o que fazer |
|---|---|---|
| `sessao.estado` | todos | `Sessao…` completa: substitua o estado |
| `combate.atualizado` | todos | `rodada`, `turnoCombatenteId`, `iniciativa`: substitua os três |
| `personagem.atualizado` | M; J (própria) | `Personagem`: M troca em `grupo`; J troca `personagem` |
| `personagem.resumo` | J T | `PersonagemResumo`: troque em `grupo` (pelo `id`; se não houver, acrescente) |
| `rolagem.registrada` | todos | acrescente a `rolagens` |
| `registro.adicionado` | todos | acrescente a `registro` |
| `sala.atualizada` | todos | `{sala}`: `salaAtual` (M: também `salaAtualId`) |
| `telao.imagem` | J T | `{imagem}`: `imagemTelao` |
| `desfazer.atualizado` | M | `{acoes}`: `desfazer` |
| `acao.confirmada`, `acao.conferida`, `sistema.erro`, `sistema.pong`, `sistema.conectado` | todos | resposta |

O que não tem evento próprio (situação, modo do telão, revelados, dados virtuais,
cronômetro, algo que sumiu de uma lista) vem num `sessao.estado` completo.

### Ações

M = mestre, J = jogador (só o próprio personagem). O telão não age.

| `tipo` | Quem | `dados` |
|---|---|---|
| `sessao.iniciar` · `sessao.pausar` · `sessao.encerrar` | M | `{}` |
| `sessao.sala` | M | `{salaId}` (ou `null`) |
| `sessao.telao` | M | `{modo, imagemId?, alvo?}`; `cenario` sem `imagemId` usa o da sala; `imagem` pede `imagemId` ou `alvo` (ver [Cartões](#cartões)); `mapa` sem imagem mostra um substituto |
| `sessao.celulares` | M | `{alvo}` abre um cartão nos celulares; `{alvo: null}` fecha |
| `sessao.mapa` | M | `{imagemId, areas: [{x, y, largura, altura}]}`, frações de 0 a 1; a lista substitui a anterior |
| `sessao.dados-virtuais` | M | `{liberado, personagemId?}`; sem personagem vale para todos e apaga as exceções; `liberado: null` tira a exceção |
| `sessao.desfazer` | M | `{acaoId}`: o primeiro de `desfazer` |
| `revelar.pista` · `revelar.npc` · `revelar.imagem` | M | `{pistaId, revelada}`, `{npcId, revelado}`, `{imagemId, revelada}` |
| `personagem.dano` | M J | `{personagemId, valor, critico?, reduzMaximo?}`, já com resistências; `reduzMaximo` só M |
| `personagem.cura` · `personagem.pv-temporario` | M J | `{personagemId, valor}` |
| `personagem.pv` | M | `{personagemId, valor}`: acerta os PV (correção) |
| `personagem.reducao-maximo` | M | `{personagemId, valor}`: quanto o máximo de PV fica reduzido (0 restaura) |
| `personagem.ajuste-ca` | M J | `{personagemId, efeito, ativo, conjuradorId?, nome?, valor?, origem?}` (ver [CA](#ca-durante-a-sessão)) |
| `personagem.espaco-magia` | M J | `{personagemId, circulo, quantidade}` (+ gasta, − devolve) |
| `personagem.uso` | M J | `{personagemId, usoId, quantidade}` (+ gasta, − devolve) |
| `personagem.item` | M J | `{personagemId, nome, itemId?, quantidade, equipado?}`; `quantidade` soma ou tira |
| `personagem.ouro` | M J | `{personagemId, quantidade}` |
| `personagem.condicao` | M J | `{personagemId, condicaoId, ativa}` |
| `personagem.inspiracao` · `personagem.concentracao` | M J | `{personagemId, inspiracao}`, `{personagemId, magiaId}` |
| `personagem.teste-morte` | M J | `{personagemId, resultado}` (o d20; `null` rola no servidor) |
| `personagem.estabilizar` | M J | `{personagemId}` |
| `personagem.descanso` | M J | `{personagemId, tipo: "curto"\|"longo", resultados?, virtuais?}` (Dados de Vida) |
| `combate.iniciar` | M | `{encontroId?, monstros?: [{monstroId, quantidade, oculto}], personagemIds?}` |
| `combate.adicionar` | M | `{monstroId \| npcId \| personagemId, quantidade?, nome?, iniciativa?, oculto?, pvTemporario?}` |
| `combate.iniciativa` | M J | `{combatenteId, valor, modo?}` (total do dado; `null` rola, com `modo` `vantagem` ou `desvantagem` se for o caso). J só uma vez |
| `combate.desempate` | M | `{ids}`: todos, na ordem; só empatados mudam de lugar |
| `combate.proximo-turno` · `combate.encerrar` | M | `{}` |
| `combate.dano` | M | `{combatenteId, danos: [{valor, tipoDano?}], critico?, reduzMaximo?, lote?}` (`reduzMaximo` só em personagem; ver [Vários alvos](#vários-alvos)) |
| `combate.cura` · `combate.pv-temporario` | M | `{combatenteId, valor, lote?}` |
| `combate.condicao` | M | `{combatenteId, condicaoId, ativa, lote?}` |
| `combate.editar` | M | `{combatenteId, nome?, oculto?}` |
| `combate.trocar-bloco` | M | `{combatenteId, monstroId, mudarNome?, mudarImagem?}` (ver [Troca de bloco](#troca-de-bloco)) |
| `combate.remover` | M | `{combatenteId}` |
| `dados.rolar` | M J | `NovaRolagem`: `{dado, quantidade, modificador, modo, fonte, resultados, motivo, secreta}` |

Os tipos TypeScript pedem todos os campos; mande `null`, `0`, `[]` ou `false` no que não usar.

### O que o servidor aplica

- **0 PV**: Inconsciente e Caído, sem concentração. Dano que sobra igual ao máximo mata;
  dano a 0 PV conta uma falha (duas se crítico). Cura acorda e zera os testes (continua
  Caído). `testesContraMorte`: `sucessos: 3` é estável, `falhas: 3` é morto.
  Com 0 PV, o jogador não tira o próprio Inconsciente: só cura, 20 no teste contra a morte
  ou o mestre.
- **Exaustão**: −2 por nível na salvaguarda contra a morte e na iniciativa virtual (20 e 1
  no dado continuam valendo). Nas outras rolagens, o cliente manda o `modificador` já
  descontado. O **nível 6 mata** o personagem, e o registro avisa o mestre.
- **PV temporários**: saem primeiro, não se somam (o novo valor substitui) e não são
  curados. Somem no descanso longo. Em monstro, só o mestre vê e o `estado` não os conta.
- **Descanso curto**: gasta Dados de Vida (dado + Constituição, mínimo 1) e devolve os usos
  de `recuperaNoDescansoCurto`. **Longo**: PV, Dados de Vida, espaços e usos; −1 de
  Exaustão (cada nível é um item `exaustao` em `condicoes`). Os dois pedem 1 PV.
- **Dano em monstro**: imunidade, resistência e vulnerabilidade por tipo. Personagens não
  têm resistências na ficha: informe o dano já reduzido.
- **Combate**: criaturas iguais rolam uma iniciativa só (rolagem secreta). Derrotados e
  mortos perdem a vez; personagem caído não. Ids de combatente (`c-3`), pista (`p-1`) e NPC
  (`n-2`) são gerados pelo servidor.
- **Dados**: o padrão é o físico. Virtual só se o mestre liberar (o mestre sempre pode).
- **Desfazer**: as últimas 20 ações que mudaram a sessão, da mais nova para a mais antiga,
  com autor. Se outra ação entrou depois de o mestre olhar, o pedido é recusado com o nome
  dela. Rolagens continuam no histórico. Se o que a ação mudou já foi alterado pela API
  REST, ela sai da lista sem desfazer.
- <a id="vários-alvos"></a>**Vários alvos**: um toque do mestre em vários combatentes vira um
  envio por alvo, todos com o mesmo `lote` (letras e números, até 32). Envios seguidos com o
  mesmo `lote` contam como uma ação só no desfazer.
- **Telão no combate**: `combate.iniciar` passa o telão para `combate`; `combate.encerrar`, se
  ele ainda estiver lá, volta ao `cenario` da sala atual.
- **Preparação**: com a sessão em `preparacao`, jogador e telão recebem `salaAtual` nulo.
  `sessao.iniciar` a partir dela leva à primeira sala da aventura, qualquer que fosse a sala
  aberta (retomar uma sessão pausada ou encerrada não muda a sala). Desfazer esse começo não
  devolve um cenário ao telão: ele volta à espera.
- **Cronômetro** (`SessaoMestre.cronometro`): pausar ou encerrar para a contagem; com
  `contandoDesde`, some `agora − contandoDesde` ao total e à sala atual.
- **Textos**: nomes de combatente e de item perdem os espaços das pontas e precisam de ao
  menos um caractere visível (só espaços ou invisíveis: `sistema.erro`). Ficha com nome em
  branco, no combate, mantém o nome anterior.

### Cartões

`alvo` é `{"tipo", "id"}`: `cenario` (id da sala), `monstro`, `npc`, `personagem`, `pista` ou
`imagem`. A tela mostra o cartão mesmo sem imagem: a sessão funciona sem nenhuma.

- Jogador e telão recebem `destaque`: `{id, tipo, nome, texto, imagem}`, só com dados
  públicos (nome e aparência da criatura, texto da pista, título da imagem). O `id` é opaco e
  muda a cada vez que o mestre manda mostrar.
- No **telão** (`sessao.telao` com `modo: "imagem"`), a imagem do alvo é pública só enquanto
  o cartão está lá.
- Nos **celulares** (`sessao.celulares`), o que o cartão mostra fica revelado: a imagem vai
  para a galeria, o NPC para "quem vocês conheceram", a pista para as pistas. É um passo só no
  desfazer. **Fechar o cartão não esconde nada.** Esconder a imagem, a pista ou o NPC fecha o
  cartão, e revelar de novo não o reabre. Desfazer um cartão não traz o anterior de volta.
- O mestre vê o que mandou em `destaqueTelao` e `destaqueCelulares`; `GET /api/mestre/celulares`
  devolve o `destaque` exatamente como os jogadores o recebem (ou `null`).

### Redução do máximo de PV

O Dreno de Vida do wight diz: "o máximo de PV do alvo diminui no mesmo valor do dano
sofrido" (SRD 5.2.1, p. 341). O mestre marca `reduzMaximo` no dano a um personagem.

- **PV temporários não diminuem a redução.** O dano que eles absorvem também é dano sofrido
  (no SRD eles só são perdidos primeiro): com 25 PV cheios, 5 temporários e 8 de dano, o
  máximo cai 8 (para 17) e os PV ficam em 17, porque não passam dele. Abaixo do novo
  máximo (15 PV, por exemplo), caem só os 3 que os temporários não absorveram. Para aplicar
  outra coisa, acerte com `personagem.reducao-maximo`.
- Os PV atuais nunca passam do máximo em vigor. Cura, acerto de PV e descanso curto param
  nele; o **descanso longo** o devolve e enche os PV.
- **Máximo 0: o personagem morre** (SRD 5.2.1). Para trazê-lo de volta, restaure o máximo
  (`personagem.reducao-maximo`) e depois acerte os PV (`personagem.pv`).
- A ficha não muda: `derivados.pvMaximo` continua o original, a redução fica em
  `estado.reducaoPvMaximo`, e o máximo em vigor vai em `Personagem.pvMaximoEmVigor`,
  `PersonagemResumo.pvMaximo` e `CombatenteMestre.pvMaximo`.
- A morte instantânea por dano que sobra usa o máximo de antes daquele golpe.

### CA durante a sessão

`estado.ajustesCa` guarda o que está ligado, com `nome` e `origem`. A CA em vigor vai em
`Personagem.caEmVigor`, `PersonagemResumo.ca` e `CombatenteMestre.ca`; `derivados.ca` não
muda. Só uma CA base vale (a maior), e os bônus somam. O jogador liga e desliga no próprio
personagem; o mestre, em qualquer um. O app não gasta o espaço de magia: use
`personagem.espaco-magia`.

| `efeito` | Muda a CA | Acaba sozinho |
|---|---|---|
| `armadura-arcana` | base 13 + Destreza (+ escudo) | descanso longo (dura 8 h) ou ao equipar armadura; com armadura, é recusada |
| `escudo-da-fe` | +2 | com a concentração de quem conjurou; nos descansos |
| `escudo-arcano` | +5 (só quem conjura) | no começo do próximo turno dele, ao sair do combate, no fim do combate ou num descanso |
| `livre` | `valor`, de −10 a 10 (só M; ex.: cobertura +2) | nunca: o mestre desliga, pelo `nome` |

- `conjuradorId` é o personagem que conjurou (nulo: o próprio). Ligar o `escudo-da-fe`
  marca a concentração dele e tira o efeito do alvo anterior. O jogador que recebe a magia de
  outro só consegue ligá-la depois que o conjurador (ou o mestre) marcar a concentração em
  `escudo-da-fe`.
- `personagem.concentracao` com uma magia é um novo lançamento: o Escudo da Fé anterior
  desse conjurador acaba, mesmo que a magia seja a mesma.
- Incapacitado, ou uma condição que o inclui (atordoado, inconsciente, paralisado,
  petrificado), encerra a concentração (SRD 5.2.1) e, com ela, o Escudo da Fé no alvo. Até
  a condição sair, não dá para se concentrar de novo. `sessao.desfazer` volta atrás.
- O descanso curto do conjurador também encerra a concentração dele.
- Magia de NPC ou item: use o ajuste `livre`.

### Troca de bloco

`combate.trocar-bloco` troca o monstro de um combatente (ex.: `wight` →
`wight-enfraquecido`), com qualquer par de monstros, inclusive os do mestre.

- Ficam: id, posição e valor na iniciativa, turno, condições, PV temporários e `oculto`.
- PV atuais: o menor entre os atuais e o máximo do novo bloco. CA, ações, resistências e
  imunidades passam a ser as dele.
- **O estado nas telas nunca melhora com a troca** (60 de 82, "ferido", vira 45 de 45 e
  continua "ferido"). O mestre vê isso em `melhorEstadoPublico`; a marca some quando a
  criatura recupera PV.
- Jogador e telão não recebem o id nem o nome original do bloco. O nome e a imagem só mudam
  com `mudarNome` e `mudarImagem`; a imagem nova só aparece nas telas se já for pública
  (revele-a antes).
- `sessao.desfazer` volta ao bloco anterior.

### Nada inválido é gravado

Antes de cada `commit`, o servidor monta a visão dos três papéis com o estado novo. Se a
mudança deixaria alguma ilegível, nada é gravado: a ação responde `sistema.erro`, a rota
HTTP responde `422` (`detail`: "Nada foi gravado: …"), e ninguém é desconectado.

Se ainda assim houver algo ilegível no banco (versão antiga do app, arquivo mexido à mão),
o item fica fora das telas, o resto continua, e `SessaoMestre.avisos` diz o que é: **a tela
do mestre precisa mostrar esses avisos**. Para sair: `sessao.desfazer` ou `combate.encerrar`
(combate), ou apagar a ficha ilegível. Se `imagensReveladas`, o tempo por sala ou a pilha do
desfazer estiverem gravados com o tipo errado, só o que for válido é usado, e a próxima
gravação da coluna a conserta.

`scripts/simular_mesa.py` liga os 6 aparelhos num servidor temporário e mede a latência:
`cd backend && uv run python ../scripts/simular_mesa.py`.

## Cálculo da ficha

`app/ficha/calculo.py`, níveis 1 e 2. Convenções de `escolhas`:

- `opcoes[idDoGrupo]` guarda toda escolha de grupo (linhagem, estilo, talento do humano,
  especialização, atributo de magia, kit do soldado). `talentos` e `especializacoes` são
  opcionais e, se vierem, precisam bater com elas.
- `pericias` são só as da classe.
- `truques` e `magias` incluem os de Iniciado em Magia (e o truque extra do Taumaturgo).
  Os concedidos por espécie ou classe não entram: saem em `derivados.magiasConcedidas`.
- `derivados.ataques` tem um item por arma do equipamento inicial, sem bônus situacionais; a
  `observacao` os descreve. `derivados.ataquesOutrasArmas` traz as demais armas das regras,
  para a que entrar no inventário durante o jogo.
- `vagasMagia` (na prévia): quantas magias de cada lista a ficha escolhe, e de qual talento.
- `derivados.outrasConjuracoes`: magias de espécie ou talento com outro atributo.
- `derivados.conjuracaoDasMagias`: só quando alguma magia não usa `conjuracao`; traz atributo,
  CD e ataque de cada uma, pela fonte que a deu (classe, espécie ou talento). É o que a ficha
  e o papel mostram. Magia fora do mapa: falta escolher o atributo. Nulo: todas usam
  `conjuracao`.
- `usos[].recupera` é o descanso que devolve tudo; `recuperaNoDescansoCurto`, quantos voltam
  no curto (Fúria, Retomar o Fôlego, Canalizar Divindade).

## Exemplos

```sh
API=http://localhost:8000
json='Content-Type: application/json'

# Mestre entra e vê o código da sala
M=$(curl -s $API/api/acesso/mestre -H "$json" -d '{"senha":"SUA-SENHA"}' | jq -r .token)
curl -s $API/api/mestre/sala-de-jogo -H "Authorization: Bearer $M"

# Jogador entra e copia um personagem pronto
J=$(curl -s $API/api/acesso/jogador -H "$json" \
  -d '{"codigo":"ABC234","nome":"Ana","pin":"1234"}' | jq -r .token)
ID=$(curl -s $API/api/personagens -H "Authorization: Bearer $J" -H "$json" \
  -d '{"prontoId":"thalia"}' | jq -r .personagem.id)
curl -s -X POST $API/api/personagens/$ID/finalizar -H "Authorization: Bearer $J"

# Prévia sem salvar
curl -s $API/api/personagens/previa -H "Authorization: Bearer $J" -H "$json" \
  -d '{"escolhas":{"nome":"Grum","classeId":"barbaro"}}'

# Mestre envia um cenário e o revela
IMG=$(curl -s $API/api/imagens -H "Authorization: Bearer $M" \
  -F tipo=cenario -F titulo="A porta" -F arquivo=@porta.jpg | jq -r .id)
curl -s -X PUT $API/api/imagens/$IMG/revelada -H "Authorization: Bearer $M" -H "$json" \
  -d '{"revelada":true}'
curl -s $API/api/imagens/$IMG/arquivo -H "Authorization: Bearer $J" -o porta.webp

# Link do telão
curl -s -X POST $API/api/mestre/telao-link -H "Authorization: Bearer $M"

# Backup e restauração
curl -s $API/api/mestre/backup -H "Authorization: Bearer $M" -o backup.zip
curl -s $API/api/mestre/backup -H "Authorization: Bearer $M" \
  -H "Content-Type: application/zip" --data-binary @backup.zip
```
