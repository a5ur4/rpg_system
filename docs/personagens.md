# Personagens prontos

Seis heróis de nível 2 para **A Cripta do Último Juramento** (D&D 5e, SRD 5.2.1). Cada
jogador escolhe um e, se quiser, muda nome, aparência e personalidade. As fichas completas
estão em `content/characters/<id>.json`. Este arquivo não revela nada da aventura.

## Resumo

| Personagem | Espécie e classe | Antecedente | Para jogar | PV | CA | Papel |
|---|---|---|---|---|---|---|
| Grusha Quebra-Pedra (`grusha`) | Orc, Bárbaro | Soldado | Fácil | 25 | 14 | Aguenta pancada e bate forte |
| Rhaskar (`rhaskar`) | Draconato, Guerreiro | Soldado | Fácil | 20 | 17 | Armadura pesada e sopro de fogo |
| Dora Lumeferro (`dora`) | Anã, Clérigo | Acólito | Média | 19 | 16 | Cura e protege |
| Nico Pé-de-Gato (`nico`) | Halfling, Ladino | Criminoso | Média | 17 | 14 | Armadilhas, fechaduras e furtividade |
| Thalia Folha-Cinzenta (`thalia`) | Elfa silvestre, Patrulheiro | Criminoso | Média | 20 | 15 | Arco, rastros e um pouco de cura |
| Íris Valdarena (`iris`) | Humana, Mago | Sábio | Difícil | 14 | 12 (15) | Magia e saber antigo |

A CA entre parênteses vale com Armadura Arcana ativa.

## Grupo sugerido para 4 jogadores

**Rhaskar, Dora, Nico e Íris.** Uma linha de frente resistente, uma curandeira, um
explorador e uma maga: cada um tem um momento claro para brilhar. Dê Íris a quem gosta de
ler regras, e Rhaskar a quem está mais inseguro.

- **Todos muito iniciantes e com vontade de lutar:** Grusha, Rhaskar, Dora e Thalia.
- **Mais conversa e exploração:** Grusha, Dora, Nico e Íris.

### Qualquer combinação de 4 funciona

Ficam de fora só 2 dos 6, então todo grupo tem:

- pelo menos **um** entre Grusha, Rhaskar e Dora para ficar na frente;
- pelo menos **um** conjurador (Dora, Thalia ou Íris);
- pelo menos **três** treinados em Percepção (todos menos Dora são);
- fonte de luz e ataque à distância (arma, arremesso ou truque).

O grupo sem Dora e sem Thalia não tem magia de cura. Ele conta com Retomar o Fôlego de
Rhaskar, os kits de curandeiro de Grusha e Rhaskar (estabilizam um caído sem teste), o
descanso curto com Dados de Vida e as poções que a aventura entrega. O mestre deve lembrar
esse grupo de descansar quando puder. O grupo sem Dora e sem Íris não tem ninguém treinado
em Religião; nenhuma pista essencial da aventura depende de um teste.

## As fichas em poucas linhas

Traços, aparência e as opções de "No seu turno, normalmente você..." estão também no JSON
(`escolhas.detalhes`).

### Grusha Quebra-Pedra — orc bárbara (fácil)

*Veterana orc de riso alto que se joga na frente para que ninguém mais precise apanhar.*

- **Papel:** linha de frente.
- **Traços:** fala alto e ri primeiro; divide a comida antes de perguntarem; odeia esperar.
- **Por que entrou:** passou uma noite em Pedravau ouvindo unhas na porta e uma criança
  chorando, e não quer que isso dure mais uma noite.
- **Vínculo:** Dora costurou seu braço e não cobrou; ninguém encosta nela. Sem Dora, Grusha
  usa a atadura que ganhou e quer voltar inteira para agradecer.
- **No seu turno, normalmente você...**
  1. entra em Fúria (ação bônus) e ataca com o machado: d20+5, dano 1d12+5;
  2. precisa acertar e usa Ataque Imprudente: dois d20, fica o maior (até o começo do seu
     próximo turno, os inimigos também ganham vantagem contra você);
  3. arremessa uma machadinha a até 6 m: d20+5, dano 1d6+3 (1d6+5 em Fúria).
- **Aparência:** orc alta, ombros largos, pele verde-acinzentada, presas curtas, cabelo
  negro raspado dos lados e trançado no alto, cicatriz na sobrancelha esquerda, faixas de
  couro no peito, lenço vermelho de soldado no braço, machado grande e machadinhas.

### Rhaskar — draconato guerreiro (fácil)

*Draconato dourado, soldado disciplinado que leva a própria palavra a sério.*

- **Papel:** linha de frente, a maior CA do grupo.
- **Traços:** cumpre o que promete; pensa em formação; adora histórias de batalhas antigas.
- **Por que entrou:** o túmulo de um cavaleiro que morreu em serviço foi violado, e um
  soldado precisa consertar isso.
- **Vínculo:** dividiu a fogueira do exército com Grusha e os dois apostam quem derruba mais
  inimigos. Sem Grusha, ele deve a ela uma aposta antiga e quer pagá-la com uma boa história.
- **No seu turno, normalmente você...**
  1. ataca com a espada grande: d20+5, dano 2d6+3 (errando, ainda causa 3);
  2. troca o ataque pelo Sopro de fogo: salvaguarda de Destreza CD 12, 1d10 em área;
  3. usa Retomar o Fôlego (ação bônus, 1d10+2 PV) ou Surto de Ação (uma ação a mais).
- **Aparência:** draconato alto de escamas douradas foscas, chifres curtos, olhos âmbar,
  cota de malha com faixa azul desbotada, espada grande nas costas, mangual e azagaias.

### Dora Lumeferro — anã clériga (média)

*Sacerdotisa anã prática e paciente, que cuida dos vivos e põe os mortos para descansar.*

- **Papel:** cura e proteção; segura a linha com o escudo.
- **Traços:** não esquece um nome; resmunga enquanto cura; fala dos mortos com respeito.
- **Por que entrou:** sua fé ensina que quem foi sepultado merece descanso.
- **Vínculo:** discute fé contra livros com Íris e nenhuma admite que gosta. Sem Íris, leva
  um caderno em branco que ela deu para anotar tudo o que houver na cripta.
- **No seu turno, normalmente você...**
  1. usa Chama Sagrada (18 m): salvaguarda de Destreza CD 13 ou 1d8, sem gastar nada;
  2. cura de longe com Palavra Curativa (ação bônus): 2d4+3 PV, gasta um espaço; a ação
     ainda pode ser um truque, mas não outra magia com espaço;
  3. expulsa mortos-vivos próximos com Canalizar Divindade (gasta a ação e 1 uso): salvaguarda
     de Sabedoria CD 13.
- **Aparência:** anã robusta de meia-idade, pele morena, tranças cor de cobre com fios
  brancos, camisão de malha, tabardo cinza, escudo com uma balança, maça e amuleto de prata.

### Nico Pé-de-Gato — halfling ladino (média)

*Ladrão de fala mansa que enxerga a armadilha antes dos outros e jura que mudou de vida.*

- **Papel:** explorador.
- **Traços:** mente por esporte; mexe em tudo; finge não se importar e volta para buscar.
- **Por que entrou:** cinquenta peças de ouro, e a curiosidade sobre quem roubaria um morto.
- **Vínculo:** Rhaskar o livrou de uma surra por um furto que, por acaso, ele não cometeu.
  Sem Rhaskar, Nico quer fazer algo honesto para contar a ele depois.
- **No seu turno, normalmente você...**
  1. atira num inimigo que tem um aliado ao lado: d20+5, 1d6+3 mais 1d6 de Ataque Furtivo;
  2. depois de atacar, esconde-se com a ação bônus (d20+7, precisa de 15 ou mais);
  3. cercado, desengaja com a ação bônus e ainda usa sua ação.
- **Aparência:** halfling franzino de uns 90 cm, cachos castanhos, sardas, meio sorriso,
  couro escuro, capa verde-musgo com capuz, arco curto, adagas, estojo de gazuas, descalço.

### Thalia Folha-Cinzenta — elfa patrulheira (média)

*Caçadora que viveu de caça proibida e conhece cada trilha das colinas.*

- **Papel:** atiradora e batedora, com um pouco de cura.
- **Traços:** fala pouco; confia mais em bichos que em autoridades; deixa comida para quem
  vier depois.
- **Por que entrou:** os bichos fugiram do morro; sem sossego não há caça, e a paga garante
  o inverno.
- **Vínculo:** fez com Nico um serviço sobre o qual ninguém pergunta, e ele lhe deve a
  metade. Sem Nico, ela guarda uma moeda que ele esqueceu e pretende cobrar o resto.
- **No seu turno, normalmente você...**
  1. marca o inimigo mais perigoso (ação bônus) e atira: d20+7, 1d8+3 mais 1d6;
  2. com a marca feita, continua atirando de longe (45 m sem desvantagem);
  3. toca um amigo caído e usa Curar Ferimentos: 2d8+2 PV, gasta um espaço de magia.
- **Aparência:** elfa esguia de pele oliva, cabelo cinza-esverdeado curto, olhos
  verde-claros, couro batido marrom, capa cor de folha seca, arco longo de teixo, cimitarra,
  raminho de visco na gola.

### Íris Valdarena — humana maga (difícil)

*Jovem estudiosa que leu muito sobre aventuras e agora está dentro de uma.*

- **Papel:** magia à distância, controle e saber antigo.
- **Traços:** corrige datas na pior hora; anota tudo; fica corajosa diante do novo.
- **Por que entrou:** coleciona há anos versões da lenda do Cavaleiro do Vau.
- **Vínculo:** Thalia a guiou quando se perdeu nas colinas. Sem Thalia, o mapa que ela
  rabiscou está no grimório, e Íris quer devolvê-lo com anotações.
- **No seu turno, normalmente você...**
  1. antes de entrar na cripta, lança Armadura Arcana sem gastar espaço: CA 12 → 15;
  2. usa Raio de Fogo (36 m): d20+5, 1d10, sem gastar nada;
  3. gasta um espaço em Mísseis Mágicos: três dardos de 1d4+1 que não erram;
  4. usa Mãos Flamejantes (CD 13, 3d6) sem amigos no cone, e guarda a reação para o Escudo
     Arcano.
- **Aparência:** humana jovem, cabelo preto preso com um lápis de carvão, óculos redondos de
  latão, túnica azul-escura manchada de tinta, bordão de freixo, grimório preso ao peito.

Íris começa com **Inspiração Heroica** (traço humano Engenhoso, após o descanso longo).

## Contas

Regras usadas em todos:

- modificador = (atributo − 10) ÷ 2, arredondado para baixo; proficiência = +2 (nível 2);
- salvaguarda e perícia = modificador, +2 se proficiente, +4 com Especialização;
- ataque com arma = modificador + 2; dano = dado + modificador;
- CD de magia = 8 + modificador + 2; ataque mágico = modificador + 2;
- Percepção Passiva = 10 + Percepção;
- PV = máximo do dado no nível 1 + média fixa no nível 2, com Constituição nos dois níveis;
- atributos pelo conjunto padrão (15, 14, 13, 12, 10, 8) e bônus +2/+1 do antecedente.

Nas tabelas de perícias, **P** é proficiente e **E** é Especialização. Atributos na ordem
For, Des, Con, Int, Sab, Car.

### Grusha

- **Atributos:** base 14, 13, 15, 8, 12, 10; Soldado +2 For, +1 Con → **16, 13, 16, 8, 12,
  10**; modificadores +3, +1, +3, −1, +1, +0.
- **PV:** (12+3) + (7+3) = **25**.
- **CA:** Defesa sem Armadura 10 + 1 (Des) + 3 (Con) = **14**.
- **Iniciativa:** +1. **Deslocamento:** 9 m.
- **Salvaguardas:** For 3+2=5, Des 1, Con 3+2=5, Int −1, Sab 1, Car 0. Vantagem em Des pelo
  Sentido de Perigo.
- **Perícias:** Atletismo P 3+2=5, Intimidação P 0+2=2 (Soldado); Percepção P 1+2=3,
  Sobrevivência P 1+2=3 (classe). Demais = modificador: Acrobacia, Prestidigitação e
  Furtividade +1; Lidar com Animais, Intuição e Medicina +1; Arcanismo, História,
  Investigação, Natureza e Religião −1; Enganação, Atuação e Persuasão 0.
- **Passiva:** 10+3 = **13**.
- **Ataques:** machado grande, machadinha e lança 3+2=+5, dano +3 (1d12, 1d6, 1d6); arco
  curto 1+2=+3, 1d6+1. Fúria soma +2 ao dano com Força, fora da ficha base.
- **Usos:** Fúria 2 (recupera 1 no descanso curto); Surto de Adrenalina 2 (= proficiência);
  Resistência Implacável 1.
- **Proficiências:** armas simples e marciais (classe); armaduras leves, médias e escudos
  (classe); kit de jogo: dados (Soldado); perícias como acima, sem Especialização.
- **Trespassar:** uma vez por turno, contra um segundo inimigo a até 1,5 m do primeiro e no
  seu alcance. O segundo golpe não soma o mod. de Força (1d12); o +2 da Fúria continua
  (1d12+2).
- **Inventário:** classe A (machado grande, 4 machadinhas, pacote de aventureiro, 15 PO) +
  Soldado A (lança, arco curto, 20 flechas, aljava, kit de dados, kit de curandeiro, roupas,
  14 PO) = **29 PO**.

### Rhaskar

- **Atributos:** base 15, 14, 13, 8, 10, 12; Soldado +2 For, +1 Con → **17, 14, 14, 8, 10,
  12**; modificadores +3, +2, +2, −1, +0, +1.
- **PV:** (10+2) + (6+2) = **20**.
- **CA:** cota de malha 16 + 1 (estilo Defesa) = **17**. Força 17 ≥ 13: sem perda de
  deslocamento. Desvantagem em Furtividade.
- **Iniciativa:** +2. **Deslocamento:** 9 m.
- **Salvaguardas:** For 5, Des 2, Con 4, Int −1, Sab 0, Car 1.
- **Perícias:** Atletismo P 5, Intimidação P 1+2=3 (Soldado); Percepção P 0+2=2, História P
  −1+2=1 (classe). Demais = modificador: Acrobacia, Prestidigitação e Furtividade +2;
  Enganação, Atuação e Persuasão +1; Lidar com Animais, Intuição, Medicina e Sobrevivência
  0; Arcanismo, Investigação, Natureza e Religião −1.
- **Passiva:** 10+2 = **12**.
- **Ataques:** armas de Força +5, dano +3 (espada grande 2d6, mangual 1d8, azagaia e lança
  1d6); arco curto 2+2=+4, 1d6+2.
- **Sopro:** CD 8+2 (Con)+2 = **12**, 1d10 de fogo (dragão de ouro).
- **Usos:** Retomar o Fôlego 2 (recupera 1 no descanso curto); Surto de Ação 1; Sopro 2.
- **Proficiências:** armas simples e marciais; armaduras leves, médias, pesadas e escudos
  (classe); kit de jogo: baralho (Soldado); perícias como acima, sem Especialização.
- **Inventário:** classe A (cota de malha, espada grande, mangual, 8 azagaias, pacote de
  masmorra, 4 PO) + Soldado A (com baralho, 14 PO) = **18 PO**.

### Dora

- **Atributos:** base 13, 12, 14, 8, 15, 10; Acólito +2 Sab, +1 Car → **13, 12, 14, 8, 17,
  11**; modificadores +1, +1, +2, −1, +3, +0.
- **PV:** (8+2) + (5+2) = 17, +2 (Robustez Anã) = **19**.
- **CA:** camisão de malha 13 + 1 (Des, máx. 2) + 2 (escudo) = **16**.
- **Iniciativa:** +1. **Deslocamento:** 9 m.
- **Salvaguardas:** For 1, Des 1, Con 2, Int −1, Sab 3+2=5, Car 0+2=2.
- **Perícias:** Intuição P 5 (Acólito); Religião P −1+2+3 (Taumaturgo) = 4 (Acólito);
  Medicina P 5, Persuasão P 0+2=2 (classe). Arcanismo −1+3 (Taumaturgo) = 2. Demais =
  modificador: Lidar com Animais, Percepção e Sobrevivência +3; Acrobacia, Atletismo,
  Prestidigitação e Furtividade +1; Enganação, Intimidação e Atuação 0; História,
  Investigação e Natureza −1.
- **Passiva:** 10+3 = **13**.
- **Ataques:** maça 1+2=+3, 1d6+1.
- **Magia:** Sabedoria, CD 8+3+2 = **13**, ataque 3+2 = **+5**; 3 espaços de 1º círculo.
- **Truques (6):** 3 da classe (Chama Sagrada, Orientação, Poupar os Moribundos), 1 do
  Taumaturgo (Taumaturgia) e 2 de Iniciado em Magia (Luz, Remendar).
- **Preparadas:** 5 da classe (Bênção, Palavra Curativa, Raio Guiador, Escudo da Fé,
  Comando) + Curar Ferimentos (Iniciado em Magia, sempre preparada). Cura: 2d8+3 e 2d4+3.
- **Usos:** Canalizar Divindade 2 (recupera 1 no descanso curto); Ligação com Pedra 2;
  Curar Ferimentos grátis 1. Centelha Divina: 1d8+3.
- **Proficiências:** armas simples; armaduras leves, médias e escudos (classe; Taumaturgo
  não acrescenta nenhuma); suprimentos de calígrafo (Acólito); perícias como acima.
- **Inventário:** classe A (camisão, escudo, maça, símbolo, pacote de sacerdote, 7 PO) +
  Acólito A (suprimentos de calígrafo, livro, símbolo, 10 pergaminhos, túnica, 8 PO) =
  **15 PO**.

### Nico

- **Atributos:** base 8, 15, 13, 12, 14, 10; Criminoso +2 Des, +1 Con → **8, 17, 14, 12,
  14, 10**; modificadores −1, +3, +2, +1, +2, +0.
- **PV:** (8+2) + (5+2) = **17**.
- **CA:** couro 11 + 3 = **14**.
- **Iniciativa:** 3 + 2 (Alerta) = **+5**. **Deslocamento:** 9 m.
- **Salvaguardas:** For −1, Des 3+2=5, Con 2, Int 1+2=3, Sab 2, Car 0.
- **Perícias:** Furtividade E 3+4=7 e Prestidigitação P 5 (Criminoso); Percepção E 2+4=6,
  Acrobacia P 5, Intuição P 4, Investigação P 3 (classe). Demais = modificador: Lidar com
  Animais, Medicina e Sobrevivência +2; Arcanismo, História, Natureza e Religião +1;
  Enganação, Intimidação, Atuação e Persuasão 0; Atletismo −1.
- **Passiva:** 10+6 = **16**.
- **Ataques:** Destreza 3+2=+5; espada curta e arco curto 1d6+3, adaga 1d4+3; Ataque
  Furtivo 1d6. Ferramentas de ladrão: +5.
- **Usos:** nenhum.
- **Proficiências:** armas simples e marciais com Acuidade ou Leve; armaduras leves
  (classe); ferramentas de ladrão (classe e Criminoso, contam uma vez); Especialização em
  Furtividade e Percepção.
- **Inventário:** classe A (couro, 2 adagas, espada curta, arco curto, 20 flechas, aljava,
  ferramentas, pacote de assaltante, 8 PO) + Criminoso A (2 adagas, ferramentas, pé de
  cabra, 2 bolsas, roupas, 16 PO) = **24 PO**.

### Thalia

- **Atributos:** base 12, 15, 13, 8, 14, 10; Criminoso +2 Des, +1 Con → **12, 17, 14, 8,
  14, 10**; modificadores +1, +3, +2, −1, +2, +0.
- **PV:** (10+2) + (6+2) = **20**.
- **CA:** couro batido 12 + 3 = **15**.
- **Iniciativa:** 3 + 2 (Alerta) = **+5**. **Deslocamento:** 10,5 m (elfo silvestre).
- **Salvaguardas:** For 1+2=3, Des 3+2=5, Con 2, Int −1, Sab 2, Car 0.
- **Perícias:** Furtividade P 5 e Prestidigitação P 5 (Criminoso); Percepção E 2+4=6
  (Sentidos Aguçados + Explorador Hábil); Sobrevivência P 4, Intuição P 4, Natureza P −1+2=1
  (classe). Demais = modificador: Acrobacia +3; Lidar com Animais e Medicina +2; Atletismo
  +1; Enganação, Intimidação, Atuação e Persuasão 0; Arcanismo, História, Investigação e
  Religião −1.
- **Passiva:** 10+6 = **16**.
- **Ataques:** arco longo 3+2+2 (Arqueria) = **+7**, 1d8+3; cimitarra e espada curta +5,
  1d6+3; adaga +5, 1d4+3 (Arqueria não vale para arma corpo a corpo arremessada).
- **Magia:** Sabedoria, CD 8+2+2 = **12**, ataque **+4**; 2 espaços de 1º círculo.
- **Preparadas (3):** Curar Ferimentos (2d8+2), Bom Fruto, Salto. Marca do Caçador está
  sempre preparada e não conta. Truque do elfo: Artifício Druídico.
- **Usos:** Marca do Caçador grátis 2.
- **Proficiências:** armas simples e marciais; armaduras leves, médias e escudos (classe);
  ferramentas de ladrão (Criminoso); Especialização em Percepção.
- **Magias concedidas:** Artifício Druídico (elfo silvestre) e Marca do Caçador (Inimigo
  Favorito).
- **Inventário:** classe A (couro batido, cimitarra, espada curta, arco longo, 20 flechas,
  aljava, visco, pacote de aventureiro, 7 PO) + Criminoso A (16 PO) = **23 PO**.

### Íris

- **Atributos:** base 8, 14, 13, 15, 12, 10; Sábio +2 Int, +1 Con → **8, 14, 14, 17, 12,
  10**; modificadores −1, +2, +2, +3, +1, +0.
- **PV:** (6+2) + (4+2) = **14**.
- **CA:** sem armadura 10 + 2 = **12**; com Armadura Arcana 13 + 2 = 15.
- **Iniciativa:** 2 + 2 (Alerta) = **+4**. **Deslocamento:** 9 m.
- **Salvaguardas:** For −1, Des 2, Con 2, Int 3+2=5, Sab 1+2=3, Car 0.
- **Perícias:** Arcanismo P 5, História P 5 (Sábio); Religião E 3+4=7, Investigação P 5
  (classe e Estudioso); Percepção P 1+2=3 (humano). Demais = modificador: Natureza +3;
  Acrobacia, Prestidigitação e Furtividade +2; Lidar com Animais, Intuição, Medicina e
  Sobrevivência +1; Enganação, Intimidação, Atuação e Persuasão 0; Atletismo −1.
- **Passiva:** 10+3 = **13**.
- **Ataques:** bordão −1+2=+1, 1d6−1; adaga (Acuidade, Des) 2+2=+4, 1d4+2.
- **Magia:** Inteligência, CD 8+3+2 = **13**, ataque 3+2 = **+5**; 3 espaços de 1º círculo.
- **Truques (5):** 3 da classe (Raio de Fogo, Luz, Mãos Mágicas) e 2 de Iniciado em Magia
  (Raio de Gelo, Ilusão Menor).
- **Grimório (8):** Mísseis Mágicos, Escudo Arcano, Mãos Flamejantes, Queda Suave, Onda
  Trovejante, Detectar Magia, Compreender Idiomas, Graxa.
- **Preparadas:** 5 do grimório (as cinco primeiras) + Armadura Arcana (Iniciado em Magia,
  fora do grimório). Detectar Magia e Compreender Idiomas podem ser ritual sem preparar.
- **Usos:** Recuperação Arcana 1; Armadura Arcana grátis 1.
- **Proficiências:** armas simples (classe); nenhuma armadura; suprimentos de calígrafo
  (Sábio); Especialização em Religião.
- **Inventário:** classe A (2 adagas, bordão, túnica, grimório, pacote de estudioso, 5 PO) +
  Sábio A (bordão, suprimentos de calígrafo, livro, 8 pergaminhos, túnica, 8 PO) =
  **13 PO**.

## Como o JSON foi preenchido

Para comparar com a calculadora do app:

- `escolhas.pericias` tem só as perícias da classe; as do antecedente e da espécie vêm dele
  e de `escolhas.opcoes`.
- `escolhas.talentos` lista todos os talentos (antecedente, humano e estilo de luta).
- `escolhas.truques` tem os da classe (mais o do Taumaturgo) e os de Iniciado em Magia; os
  truques de espécie vêm da opção escolhida.
- `escolhas.magias` tem as preparadas da classe e, por último, a de Iniciado em Magia.
- `derivados.ataques` tem um item por tipo de arma no inventário, sem bônus situacionais
  (Fúria, Ataque Furtivo, Marca do Caçador) e com o dano de uma mão. Truques não entram.
- `derivados.ca` não inclui magias ativas.
- `derivados.usos` inclui a conjuração grátis de Iniciado em Magia, com o id do talento,
  embora o talento não tenha campo `usos` nas regras. A da Marca do Caçador usa o id da
  característica Inimigo Favorito.
- Fúria, Canalizar Divindade e Retomar o Fôlego recuperam 1 uso no descanso curto e todos
  no longo: `recupera` é `descanso-longo` e `recuperaNoDescansoCurto` é 1.
- `derivados.proficiencias` junta o que vem da classe, do antecedente, da espécie e das
  opções escolhidas, sem repetir; armas, armaduras e ferramentas usam o texto das regras.
- `derivados.magiasConcedidas` tem os truques e magias sempre preparadas que a ficha ganha
  sem escolher. As magias de Iniciado em Magia são escolhidas e ficam só em `escolhas`.
- `derivados.outrasConjuracoes` fica vazio: nos seis, as magias de espécie e de talento usam
  o mesmo atributo da classe.
