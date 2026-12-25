# Fichas preenchidas de casa (link temporário)

Dias antes da sessão, os jogadores montam a ficha pelo celular, de casa, por um link que você
liga e desliga. Ninguém instala nada. **No dia do jogo, tudo continua só pelo Wi-Fi.**

Pelo link dá para entrar, montar a ficha, mandar o retrato, ver a própria ficha e ler o guia.
Não dá para ver nada da aventura, nem rolar dados, nem abrir o painel do mestre ou o telão.

## Antes, uma vez

1. O app precisa estar numa versão com este recurso. Se você atualizou o código agora:

   ```sh
   scripts/docker.sh up -d --build
   ```

2. O computador precisa estar com internet e com o Tailscale conectado, na sua conta (a que já
   libera o Funnel). Só a porta **8443** é usada. O que você já publica na 443 não é tocado.

## Ligar

```sh
scripts/acesso-externo.sh ligar
```

O script confere o app, o Tailscale e a sessão (precisa estar em preparação), sobe o "portão"
e mostra o comando que vai tirar o endereço para a internet:

```
sudo tailscale funnel --bg --https=8443 http://127.0.0.1:8480
```

Responda `s` e digite a sua senha do computador. No fim ele testa o endereço, mostra o link e
pergunta se deve impedir o notebook de suspender.

- O link vale **7 dias**. Para outro prazo: `ligar --dias 3`.
- Por fora entram até **6 jogadores novos**. Para mudar: `ligar --vagas 4`.
- **Cada vez que você liga, o link muda e o anterior para de valer.** Se ligar de novo, mande o
  link novo para o grupo. Quem já tinha entrado continua com o mesmo nome, PIN e ficha.
- Para ver os comandos sem executar nada: `ligar --simular`.

**Com o notebook desligado, suspenso ou sem internet, o link não abre.** Deixe-o na tomada e
com a tampa aberta enquanto o pessoal preenche.

Se você aceitar impedir a suspensão:

- **Não guarde o notebook fechado na mochila.** Ele pode continuar ligado lá dentro, esquentando
  e gastando a bateria.
- **Só `scripts/acesso-externo.sh desligar` libera a suspensão** (ou o prazo do link acabar, ou
  reiniciar o computador). Encerrar o link pelo painel ou começar a sessão **não** libera.

## Mensagem para mandar no grupo

Troque `LINK` pelo link que o script mostrou:

> Pessoal, dá para montar o personagem antes do jogo! Abra este link no celular:
> LINK
>
> 1. Digite o seu nome (o seu, não o do personagem) e invente um PIN de 4 números. **Anote o
>    PIN**: no dia do jogo você entra com o mesmo nome e PIN.
> 2. Escolha um herói pronto (5 minutos) ou crie do zero (uns 20 minutos). Salva sozinho.
> 3. No fim, toque em "Começar a jogar" (herói pronto) ou em "Terminar a ficha" (criado do
>    zero) e confirme em "Terminar".
>
> Não repasse o link. Ele para de funcionar em uma semana ou quando o jogo começar.

## Acompanhar

```sh
scripts/acesso-externo.sh estado
```

Mostra até quando o link vale, se está publicado e, de cada jogador da mesa, **quem falta
terminar** (sem ficha ou em rascunho), quem já terminou e quando entrou pelo link. No painel do
mestre, em **Mesa e backup → Fichas de casa**, aparece o mesmo resumo e o botão **Encerrar o
link agora**, que faz o convite parar de valer na hora.

Quem ainda nem abriu o link não aparece na lista: compare com os nomes do seu grupo.

Para conferir as fichas, abra o painel, aba **Grupo**. Para mudar uma ficha terminada, o mestre
a reabre, e o jogador edita pelo link (enquanto valer) ou pelo Wi-Fi.

## Desligar

```sh
scripts/acesso-externo.sh desligar
```

Encerra o convite, tira **só** a porta 8443 da internet (pede `sudo` de novo), para o portão e
libera a suspensão. Funciona mesmo com o app parado. Ele só termina com **"Desligado"** se a 8443
tiver saído da internet; se disser **"Ainda NÃO está tudo desligado"**, faça o que a mensagem
pede e rode de novo.

Desligue quando todos terminarem. Se esquecer: o convite vence sozinho no prazo, e **iniciar a
sessão encerra o link na hora** (quem estiver por fora vê "a mesa começou, use o Wi-Fi"). Mesmo
assim, rode `desligar` para tirar o endereço da internet.

> Nunca use `tailscale funnel reset` nem `tailscale serve reset`: apagam tudo o que você
> publica pelo Tailscale, inclusive a porta 443.

## Depois que todos terminarem

- **Faça um backup**: painel, **Mesa e backup → Exportar tudo (ZIP)**. As fichas feitas de casa
  estão no seu computador, em `data/`.
- **Não atualize o app entre as fichas e o jogo sem esse backup.** Se precisar atualizar, use
  `scripts/docker.sh up -d --build`. Antes de construir, ele também copia `data/` para
  `backups/data-<data e hora>/` e mostra onde ficou; se a cópia falhar, nada é atualizado. Ficam
  as 10 cópias mais novas e a mais nova de cada um dos últimos 7 dias. `docker compose up`
  direto **não** faz essa cópia.

## Problemas comuns

| O que acontece | O que fazer |
|---|---|
| O celular mostra "Convite necessário" | O link está incompleto, é antigo ou venceu. Mande o link inteiro de novo; se ligou outra vez, mande o novo. |
| "Este convite não vale mais" | O mesmo: mande o link atual (`ligar` gera um novo). |
| "A mesa começou: use o Wi-Fi" | A sessão foi iniciada. Se foi só um teste, desfaça no painel e rode `ligar` de novo. |
| O link não abre | Notebook suspenso, desligado ou sem internet. Na primeira vez, o nome pode levar até 10 minutos para funcionar fora da sua rede. |
| "Sem resposta agora" | O app está parado ou reiniciando: `scripts/docker.sh ps` e `scripts/docker.sh up -d`. |
| "Muitas tentativas erradas" | Espere 5 minutos. Os erros de uma pessoa não bloqueiam as outras, a não ser que estejam na mesma internet. |
| "Muitos PINs errados com este nome" | Depois de 30 PINs errados, o nome fica trancado pelo link por **24 horas**. Para liberar na hora, redefina o PIN no painel, aba **Grupo**, e avise o jogador. No Wi-Fi o nome continua entrando. |
| "As vagas pelo link acabaram" | Remova um jogador criado por engano (painel, aba Grupo) ou rode `ligar --vagas 8`. |
| Alguém esqueceu o PIN | Painel, aba **Grupo**: redefina o PIN do jogador. |
| "O app no ar é de antes do link externo" | Atualize: `scripts/docker.sh up -d --build`. |
| "A porta 8443 do Tailscale já serve outra coisa" | Veja `tailscale serve status`. O script não mexe no que não é dele. |
| "A porta 8480 desta máquina está em uso" | `PORTA_PORTAO=8481 scripts/acesso-externo.sh ligar`. A porta fica anotada: `estado` e `desligar` a usam sozinhos. |
| "A 8443 ainda aponta para o portão na porta …" | Rode `desligar` antes de ligar com outra porta. |
| "Ainda NÃO está tudo desligado" | Confira com `tailscale funnel status`. Se a 8443 ainda estiver lá e for o link das fichas: `sudo tailscale funnel --https=8443 off`. |
| O computador reiniciou | O link volta sozinho e continua o mesmo, mas a suspensão deixa de ser impedida: ajuste a energia do notebook ou rode `ligar` de novo (link novo). |

Para saber se funciona de fora de verdade, abra o link num celular **com o Wi-Fi desligado**.
