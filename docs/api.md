# API REST

Base: `http://<computador>:8000`. Corpos e respostas em JSON, com campos em `camelCase`
(tipos em `frontend/src/lib/api/tipos.ts`). O esquema completo está em `/docs` (Swagger)
com o servidor no ar. O tempo real (WebSocket) ainda não tem eventos de jogo.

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

## Erros

`{"detail": "mensagem em português"}`. Em `/finalizar`, `detail` é
`{"mensagem", "erros": [...], "pendencias": [...]}`, com itens `{"campo", "mensagem"}`.

| Código | Quando |
|---|---|
| 401, 403, 429 | acesso (acima) |
| 404 | não existe, ou imagem não revelada |
| 409 | conflito (já tem personagem, ficha finalizada, id repetido, mesa cheia, jogador com ficha) |
| 413 | imagem acima de 15 MB ou pedido grande demais |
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

Ao finalizar, o `estado` começa com PV cheio, o inventário e o ouro do equipamento e, para
humanos, Inspiração Heroica. Se o mestre reabrir com a sessão fora de `preparacao`, o
estado de jogo (PV, inventário, gastos) é mantido ao finalizar de novo.

### Imagens

| Rota | Quem | O que faz |
|---|---|---|
| `POST /api/imagens` | M | `multipart`: `arquivo`, `tipo` (`cenario`, `personagem`, `monstro`, `npc`, `mapa`), `titulo` e, opcional, `id` de uma imagem esperada |
| `GET /api/imagens` | M | todas, com `revelada`, `associacoes`, `url` e `urlMiniatura` |
| `GET /api/imagens/esperadas` | M | o que `content/adventure/imagens.json` pede e se já foi enviado |
| `GET /api/imagens/visiveis` | M J T | as públicas (`id`, `tipo`, `titulo`, `url`) |
| `GET /api/imagens/{id}/arquivo` | M; J T só se pública | `?versao=otimizada` (padrão), `miniatura` ou `original` (só M) |
| `PATCH /api/imagens/{id}` | M | `{"titulo"?, "tipo"?}` |
| `PUT /api/imagens/{id}/arquivo` | M | troca o arquivo, mantendo o id |
| `DELETE /api/imagens/{id}` | M | apaga arquivos, associações e referências |
| `PUT /api/imagens/{id}/revelada` | M | `{"revelada": true}` |
| `PUT /api/imagens/{id}/associacao` | M | `{"alvoTipo": "sala" \| "monstro" \| "npc" \| "personagem", "alvoId"}` |
| `DELETE /api/imagens/{id}/associacao?alvoTipo=&alvoId=` | M | desfaz |

Uma imagem é **pública** quando está em `imagensReveladas`, é a `imagemTelao` num modo que
a exibe (`cenario`, `imagem`, `mapa`), é retrato de um personagem ou é de um NPC revelado.
Cenário da sala e imagem de combatente só aparecem se a imagem já for pública. O `id` e o
`titulo` vão para jogadores e telão: não entregue a surpresa neles.

Envio: PNG, JPG ou WebP (conferido pelo conteúdo), até 15 MB e 50 megapixels. O servidor
gera o nome, guarda o original e cria a versão otimizada (até 1920 px) e a miniatura (até
320 px), em WebP, 8 bits por canal e sem metadados, em `data/uploads`. A orientação do EXIF
é aplicada; se o EXIF estiver ilegível, a imagem entra sem girar. As `url` são relativas à
API e mudam quando o arquivo é trocado.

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
| `GET /api/mestre/aventura` | a aventura completa, com os cenários associados |
| `GET /api/mestre/jogadores` | quem entrou e qual ficha tem |
| `PUT /api/mestre/jogadores/{id}/pin` | `{"pin"}`: redefine o PIN e desconecta os aparelhos |
| `DELETE /api/mestre/jogadores/{id}` | remove o jogador (ex.: nome digitado errado), desconecta os aparelhos e libera a vaga. Se ele tiver ficha, `409`; com `?apagarFicha=true`, apaga também a ficha, o retrato que ele enviou e as referências |
| `GET /api/mestre/backup` | baixa o ZIP com o banco (JSON) e as imagens |
| `POST /api/mestre/backup` | restaura: o corpo é o próprio ZIP. **Substitui tudo** |

Os links usam `ENDERECO_LAN` (fora do contêiner, detectado se faltar) e `PORTA_WEB`, e
apontam para as telas `/entrar?codigo=` e `/telao?chave=` do site.

O backup não leva tokens nem a senha do mestre. Depois de restaurar, o mestre segue
conectado; jogadores entram de novo com o mesmo PIN e o telão abre o link outra vez. Só
entra backup da mesma versão do banco.

As escritas são atendidas uma de cada vez: se `salvar` e `finalizar` chegam juntos, o
segundo já encontra o resultado do primeiro (e pode receber `409` ou `422`).

```sh
# Remove um jogador criado por engano (com ficha, acrescente ?apagarFicha=true)
curl -s $API/api/mestre/jogadores -H "Authorization: Bearer $M"
curl -s -X DELETE $API/api/mestre/jogadores/ID -H "Authorization: Bearer $M"
```

## Cálculo da ficha

`app/ficha/calculo.py`, níveis 1 e 2. Convenções de `escolhas`:

- `opcoes[idDoGrupo]` guarda toda escolha de grupo (linhagem, estilo, talento do humano,
  especialização, atributo de magia, kit do soldado). `talentos` e `especializacoes` são
  opcionais e, se vierem, precisam bater com elas.
- `pericias` são só as da classe.
- `truques` e `magias` incluem os de Iniciado em Magia (e o truque extra do Taumaturgo).
  Os concedidos por espécie ou classe não entram: saem em `derivados.magiasConcedidas`.
- `derivados.ataques` tem um item por arma do inventário, sem bônus situacionais; a
  `observacao` os descreve.
- `derivados.outrasConjuracoes`: magias de espécie ou talento com outro atributo.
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
