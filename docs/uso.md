# Como usar

Para instalar, veja [instalacao.md](instalacao.md).

## No dia do jogo

```sh
scripts/jogar.sh
```

Copia os dados, sobe o app com Docker, mostra o endereço, o QR code, a senha do mestre e o link
do telão, e impede o computador de suspender. Ele sobe o app que já está construído: depois de
baixar uma versão nova do projeto, use `scripts/jogar.sh --atualizar`. Sem Docker:
`scripts/jogar.sh --sem-docker`. Para zerar a sessão mantendo fichas e imagens:
`scripts/jogar.sh zerar`. Para desligar: `scripts/jogar.sh parar`. Véspera, hora do jogo e
problemas: [dia-do-jogo.md](dia-do-jogo.md).

## Fichas preenchidas de casa

Dias antes da sessão, os jogadores podem montar a ficha por um link temporário na internet
(Tailscale Funnel, porta 8443), que só serve para isso:

```sh
scripts/acesso-externo.sh ligar      # e depois: estado, desligar
```

Passo a passo, mensagem para o grupo e problemas comuns:
[fichas-antes-da-sessao.md](fichas-antes-da-sessao.md). Precisa do app rodando com Docker.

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
[imagens-necessarias.md](imagens-necessarias.md)). O título de cada imagem aparece para os
jogadores. Sem imagem, as telas mostram o nome no lugar: a sessão funciona sem nenhuma.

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
