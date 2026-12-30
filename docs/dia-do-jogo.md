# O dia do jogo

> **Documento do mestre: revela a história.** Se você vai jogar, não leia.

Este é o roteiro do computador e dos aparelhos. O roteiro da história é o
[aventura.md](aventura.md), que também aparece no painel do mestre.

**No dia, tudo funciona pelo Wi-Fi, sem internet.** Impressora não é necessária.

## O que você precisa

- O notebook do mestre, com o projeto já instalado (veja a [instalação](instalacao.md)) e o
  carregador.
- Um Wi-Fi em que o notebook e os celulares se enxerguem. **Não use Wi-Fi público ou dividido
  com desconhecidos:** o app usa HTTP, e a senha, os PINs e os tokens podem ser capturados.
- A TV e um cabo HDMI (o mais simples: o telão é uma janela do navegador arrastada para a TV).
- Os celulares dos jogadores, com bateria. Carregadores ou uma bateria portátil por perto.
- Dados de verdade (d4, d6, d8, d10, d12, d20), se tiver. Sem eles, o mestre libera o dado
  virtual.

## Dias antes

1. **Prepare a reserva sem Docker**, para o caso de o Docker não subir no dia. Faça isto
   **antes de ligar o link das fichas** (ou com ele desligado): o preparo tira o jogo do ar, e
   com o link ligado os jogadores ficariam sem acesso. Se o link já foi mandado, deixe para
   depois que todos terminarem e você o desligar.

   Precisa de uv, Node e pnpm instalados (veja [Sem Docker](instalacao.md#sem-docker)) e de
   internet nesta vez. Faça com a mesma versão do projeto que está no app, rodando na pasta:

   ```sh
   scripts/jogar.sh parar
   scripts/jogar.sh --sem-docker
   ```

   Quando aparecerem o endereço e o QR code, deu certo: aperte Ctrl+C, o que desliga a reserva.
   Depois disso ela sobe sem internet. **Ligue o jogo normal de novo** e confira que o painel
   (`http://localhost:3000/mestre`) abre:

   ```sh
   scripts/jogar.sh
   ```
2. Se os jogadores forem montar a ficha de casa, siga
   [fichas-antes-da-sessao.md](fichas-antes-da-sessao.md). Quando todos terminarem, faça um
   backup: painel, **Mesa e backup → Exportar tudo (ZIP)**, e guarde o arquivo fora do
   notebook.
3. **Entre as fichas e o jogo, não atualize o app.** O `jogar.sh` não atualiza sozinho: ele sobe
   o app que já está construído, mesmo que a pasta do projeto tenha mudado. Atualizar é só com
   `scripts/jogar.sh --atualizar` (precisa de internet). Se precisar mesmo, faça o backup ZIP
   antes e outro logo depois de atualizar: um backup de antes de uma mudança no banco não
   restaura na versão nova.

## Na véspera: ensaio de 20 minutos

Faça na mesa onde vão jogar, com a TV e pelo menos um celular.

1. Com o notebook na tomada e a internet funcionando, rode na pasta do projeto:

   ```sh
   scripts/jogar.sh
   ```

   Na primeira vez ele demora, porque constrói o app. Depois disso, sobe o que já está
   construído. Se você baixou uma versão nova do projeto e ainda não há fichas feitas, rode
   `scripts/jogar.sh --atualizar`.
2. Abra o painel (`http://localhost:3000/mestre`), a TV (o link do telão que apareceu no
   terminal) e um celular (o QR code). Entre com um nome de teste e escolha um herói pronto.
3. Envie as imagens em **Imagens** (a lista **Falta enviar** diz quais são; veja
   [imagens-necessarias.md](imagens-necessarias.md)). Sem imagem nenhuma o jogo também
   funciona.
4. Comece a sessão, mostre um cenário no telão, inicie um combate, aplique um dano. Confira se
   a TV e o celular mudam sozinhos.
5. **Teste sem internet:** tire o cabo de internet do roteador (o Wi-Fi continua ligado),
   aperte Ctrl+C na janela do `jogar.sh` e rode `scripts/jogar.sh` de novo, sem `--atualizar`.
   Ele sobe o app já construído, sem baixar nada. O celular tem de continuar abrindo.
6. **Teste de suspensão:** com o celular aberto na ficha, suspenda o notebook pelo menu, espere
   um minuto e acorde. Em menos de um minuto o celular e a TV têm de voltar sozinhos.
7. Volte a mesa ao começo: painel, **Mesa e backup → Zerar a sessão** (ou, no terminal,
   `scripts/jogar.sh zerar`). As fichas, os jogadores e as imagens ficam. Remova o jogador de
   teste na aba **Grupo**.
8. Se quiser uma reserva em papel ou em PDF, rode `scripts/imprimir.sh` (precisa de internet na
   primeira vez). Os PDFs ficam em `data/impressos/` e abrem no notebook mesmo sem impressora.

## Na hora

1. **Notebook na tomada e com a tampa aberta.**
2. Conecte o notebook no Wi-Fi da mesa e a TV no cabo HDMI (tela estendida).
3. Rode `scripts/jogar.sh`. Ele:
   - oferece desligar o link das fichas, se ainda estiver ligado;
   - copia os dados para `backups/`;
   - sobe o app que já está construído (não atualiza) e mostra o **endereço**, o **QR code**, a
     **senha do mestre** e o **link do telão**;
   - impede o computador de suspender. **Deixe essa janela aberta até o fim.**

   Se você ligou [só na rede local](instalacao.md#só-na-rede-local) (`SO_REDE_LOCAL=sim`), o app
   só responde no IP que o notebook tinha ao subir: conecte no Wi-Fi **antes** deste passo e, se
   trocar de rede, rode de novo. Isso não protege de quem está no mesmo Wi-Fi.
4. Abra o painel em `http://localhost:3000/mestre` e entre com a senha.
5. Abra o link do telão, leve a janela para a TV e toque em **Tela cheia**.
6. Cada jogador aponta a câmera para o QR code (do terminal ou da TV) e entra com o mesmo nome
   e PIN de antes. Quem é novo escolhe um nome e um PIN de 4 números.
7. Todos com a ficha pronta? Toque em **Começar a sessão**. Ela começa sempre na primeira
   sala, mesmo que você tenha aberto outra para reler o roteiro.

### Para lembrar durante o jogo

- **Tocar numa sala leva todos para ela.** Para ler adiante sem levar os jogadores, use o guia
  do mestre em PDF (`data/impressos/guia-do-mestre.pdf`, que o `scripts/imprimir.sh` cria) ou o
  [aventura.md](aventura.md).
- **Desfazer** (no alto do painel) volta a última ação. Um dano em vários alvos volta de uma vez.
- O telão vai para o combate sozinho quando a luta começa e volta ao cenário quando acaba.
- **Enfraquecer o cavaleiro:** na luta final, se o grupo estiver sofrendo ou usar o medalhão,
  abra a aba **Combate** e toque em **↓ Enfraquecer: Cavaleiro erguido**, na linha do
  cavaleiro.
- Personagem a 0 PV: o celular dele mostra o botão da salvaguarda contra a morte. Qualquer cura
  o levanta.

## Se algo der errado

### O celular não abre o endereço

1. O celular está no **mesmo Wi-Fi** do notebook? Desligue os dados móveis e qualquer VPN
   (no iPhone, também o "Retransmissão Privada do iCloud").
2. O endereço começa com `http://`, não `https://`.
3. O endereço mudou? Feche o `jogar.sh` (Ctrl+C) e rode de novo: ele mostra o atual.
4. **O Wi-Fi isola os aparelhos** (comum em rede de convidados, de condomínio ou de empresa):
   use a rede principal da casa, ou desligue "isolamento de clientes" (AP isolation) no
   roteador. Se não der, use um roteador reserva (não precisa de internet) ou o ponto de acesso
   de um celular, conectando nele o notebook e os jogadores. Teste antes.
5. **Firewall:** com Docker, as portas 3000 e 8000 normalmente já passam. Sem Docker, libere-as
   (troque `192.168.0` pelo começo do seu endereço):

   ```sh
   sudo ufw allow from 192.168.0.0/24 to any port 3000,8000 proto tcp
   ```

### O celular abre, mas mostra "Sem conexão"

Espere alguns segundos: ele volta sozinho. Se não voltar, recarregue a página. A ficha está no
notebook, não no celular.

### O servidor caiu ou o computador reiniciou

Se a janela do `jogar.sh` ainda está aberta, feche-a (Ctrl+C). Rode `scripts/jogar.sh` de novo.
Nada se perde: a sessão continua de onde estava, e celulares e telão voltam sozinhos. Com
`SO_REDE_LOCAL=sim`, faça isso sempre que o computador ligar antes de o Wi-Fi conectar.

### "O jogo já está aberto em outra janela"

Só uma janela do `jogar.sh` por vez. Use a que já está aberta, ou rode `scripts/jogar.sh parar`
antes de abrir outra.

### O notebook suspendeu

Abra a tampa e entre no computador. Celulares e telão voltam sozinhos em até um minuto. Se não
voltarem, recarregue a página deles. Confira se a janela do `jogar.sh` continua aberta.

### O Docker não sobe

Use a reserva, que roda o app direto no computador (preparada em **Dias antes**):

```sh
scripts/jogar.sh parar
scripts/jogar.sh --sem-docker
```

São os mesmos dados. Assim o jogo roda dentro dessa janela: **Ctrl+C ou fechá-la desliga o
jogo**. Para ligar de novo, o mesmo comando, com `--sem-docker`. Veja o item do firewall, acima.

**A reserva ignora `SO_REDE_LOCAL`:** o site e a API respondem em todas as redes do notebook, e
o script avisa ao subir.

### "A porta está em uso"

O jogo já está no ar em outra janela. Para recomeçar: `scripts/jogar.sh parar` e depois
`scripts/jogar.sh`.

### O telão pede um link novo

Use o link que o `jogar.sh` mostrou. Para vê-lo de novo, feche a janela dele (Ctrl+C) e rode
outra vez: é o mesmo link, e a TV aberta continua valendo.

O acesso vence 7 dias depois de aberto: se a TV ficou com o telão de um jogo anterior, abra o
link de novo nela. O mesmo vale para os celulares (nome e PIN) e para o painel (senha).

Evite **Mesa e backup → Gerar link do telão** no painel: ele cria outro link e desliga os telões
abertos com o anterior, e o `jogar.sh` seguinte cria mais um, desligando o do painel. Se usar,
abra depois na TV o link que aparecer no terminal.

### Um celular descarregou

Em outro celular, tablet ou no próprio notebook (numa janela anônima), abra o endereço e entre
com o **mesmo nome e PIN**: a ficha aparece como estava. Sem aparelho nenhum, abra o PDF da
ficha no notebook (`data/impressos/`) e anote os PV num papel.

### Alguém esqueceu o PIN

Painel, aba **Grupo**: redefina o PIN do jogador.

### Nada funciona: siga no papel

O jogo é de conversa e dados; o app ajuda, mas não é obrigatório.

- O roteiro: `data/impressos/guia-do-mestre.pdf` (ou [aventura.md](aventura.md)).
- As fichas: `data/impressos/ficha-*.pdf`, abertas no notebook ou impressas.
- Iniciativa e PV: uma folha de papel, no modelo da
  [folha-de-controle.md](folha-de-controle.md).
- Dados de verdade, ou um aplicativo de dados no celular.

Quando o app voltar, ajuste os PV pelo painel.

## Depois do jogo

1. No painel, **Encerrar** a sessão.
2. **Mesa e backup → Exportar tudo (ZIP)**, se quiser guardar as fichas.
3. Desligue: `scripts/jogar.sh parar`.

## Voltar a uma cópia anterior

Antes de subir, o `jogar.sh` copia a pasta `data/` para `backups/data-<data e hora>/` (ficam as
10 mais novas e a mais nova de cada um dos últimos 7 dias; se nada mudou, não cria outra). Para
voltar a uma delas, veja os nomes:

```sh
scripts/jogar.sh restaurar
```

Depois rode `scripts/jogar.sh restaurar` seguido do nome que você quer e, quando terminar,
`scripts/jogar.sh`. O comando pede confirmação, desliga o jogo e guarda os dados de agora numa
pasta `data-guardada-…`, ao lado; com um nome errado, não mexe em nada. Se a cópia for de antes
de uma atualização, volte também o código para a versão daquela época e suba com
`scripts/jogar.sh --atualizar`.
