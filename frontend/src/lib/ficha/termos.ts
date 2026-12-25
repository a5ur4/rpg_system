/** Explicações em linguagem simples (resumo do guia do jogador, SRD 5.2.1). */
export const TERMOS: Record<string, [titulo: string, texto: string]> = {
  pv: ["PV (Pontos de Vida)", "Quanto dano você aguenta. A 0 PV você cai inconsciente."],
  "pv-temporarios": [
    "PV temporários",
    "Um escudo extra: o dano sai deles primeiro. Não se somam (fique com o maior) e somem num descanso longo.",
  ],
  ca: [
    "CA (Classe de Armadura)",
    "Quão difícil é acertar você. Um ataque precisa tirar este número ou mais.",
  ],
  iniciativa: [
    "Iniciativa",
    "No começo da luta, role d20 e some este número. Quem tira mais age primeiro.",
  ],
  deslocamento: ["Deslocamento", "Quantos metros você anda no seu turno."],
  proficiencia: [
    "Bônus de proficiência",
    "+2 no nível 2. É somado quando você usa algo em que é treinado.",
  ],
  "percepcao-passiva": [
    "Percepção passiva",
    "O que você nota sem procurar: 10 + seu bônus de Percepção.",
  ],
  atributo: [
    "Atributos",
    "Seis números que dizem no que você é bom. Cada um dá um modificador, que é o que você soma nos dados.",
  ],
  modificador: ["Modificador", "O bônus que vem de um atributo. É ele que entra nas rolagens."],
  pericia: ["Perícia", "Uma tarefa específica ligada a um atributo, como Furtividade."],
  especializacao: ["Especialização", "O bônus de proficiência conta em dobro naquela perícia."],
  salvaguarda: [
    "Salvaguarda",
    "Um teste para escapar de algo, como uma explosão ou um veneno. d20 + o bônus, contra a CD.",
  ],
  teste: [
    "Teste de atributo",
    "Quando algo pode dar errado: d20 + modificador + proficiência (se tiver). Igual ou acima da CD, você consegue.",
  ],
  ataque: [
    "Jogada de ataque",
    "d20 + o bônus do ataque. Se alcançar a CA do alvo, role o dano. 20 no dado é acerto crítico; 1 sempre erra.",
  ],
  critico: ["Acerto crítico", "Role os dados de dano duas vezes e some o modificador uma vez só."],
  cd: ["CD (Classe de Dificuldade)", "O número a alcançar: 10 é fácil, 15 é média, 20 é difícil."],
  cone: [
    "Cone",
    "Área em leque que sai de você na direção escolhida e se alarga: quanto mais longe, mais larga.",
  ],
  vantagem: ["Vantagem", "Role dois d20 e use o maior."],
  desvantagem: ["Desvantagem", "Role dois d20 e use o menor. Com vantagem junto, uma anula a outra."],
  inspiracao: [
    "Inspiração Heroica",
    "Gaste para rolar de novo um dado qualquer e ficar com o novo número. Você só guarda uma.",
  ],
  acao: ["Ação", "A coisa principal do seu turno: atacar, conjurar, correr, ajudar..."],
  "acao-bonus": [
    "Ação bônus",
    "Algo rápido, além da ação. Só existe se uma habilidade ou magia disser que usa ação bônus.",
  ],
  reacao: [
    "Reação",
    "Uma resposta rápida, até fora do seu turno. Uma por rodada: volta no começo do seu turno.",
  ],
  movimento: [
    "Movimento",
    "Ande até o seu deslocamento. Pode andar um pouco, agir e andar o resto.",
  ],
  atacar: ["Atacar", "Um ataque com arma ou desarmado."],
  "magia-acao": ["Magia", "Conjurar uma magia ou usar algo mágico."],
  disparada: ["Disparada", "Anda mais uma vez o seu deslocamento."],
  desengajar: ["Desengajar", "Sai de perto dos inimigos sem levar ataque de oportunidade."],
  esquivar: [
    "Esquivar",
    "Ataques contra você (de quem você vê) têm desvantagem, e você tem vantagem em salvaguardas de Destreza.",
  ],
  ajudar: [
    "Ajudar",
    "Um aliado ganha vantagem num teste (você perto e proficiente) ou no próximo ataque contra um inimigo a 1,5 m de você.",
  ],
  "esconder-se": [
    "Esconder-se",
    "Teste de Furtividade, precisa de 15 ou mais. Você precisa estar fora da vista: no breu, em névoa densa ou atrás de cobertura grande.",
  ],
  procurar: ["Procurar", "Notar algo (Sabedoria)."],
  estudar: ["Estudar", "Lembrar ou entender algo (Inteligência)."],
  influenciar: ["Influenciar", "Convencer, enganar ou intimidar."],
  preparar: [
    "Preparar",
    "“Quando ele abrir a porta, eu atiro”: você age depois, usando a reação.",
  ],
  "usar-objeto": ["Usar um Objeto", "Usar um item que exige atenção."],
  "ataque-oportunidade": [
    "Ataque de oportunidade",
    "Quando um inimigo que você vê sai do seu alcance andando, você pode gastar a reação para dar um golpe corpo a corpo.",
  ],
  truque: ["Truque", "Uma magia simples: use quantas vezes quiser."],
  "espaco-magia": [
    "Espaço de magia",
    "Como uma carga: cada magia de 1º círculo gasta um. Voltam num descanso longo. Só um por turno.",
  ],
  preparada: ["Magias preparadas", "As magias da sua lista do dia: só elas podem ser conjuradas."],
  grimorio: ["Grimório", "O livro onde o mago guarda as magias. Dele saem as preparadas."],
  concentracao: [
    "Concentração",
    "Algumas magias só duram enquanto você se concentra, e só uma por vez. Ao sofrer dano, faça salvaguarda de Constituição (CD 10, ou metade do dano se for mais) para não perdê-la.",
  ],
  ritual: ["Ritual", "Leva 10 minutos a mais e não gasta espaço de magia."],
  "ataque-magico": ["Ataque mágico", "d20 + o seu bônus de ataque mágico, contra a CA do alvo."],
  "cd-magia": ["CD das suas magias", "O número que o alvo precisa alcançar para resistir."],
  foco: ["Foco de conjuração", "Objeto que substitui os materiais sem preço das magias."],
  usos: ["Usos", "Quantas vezes dá para usar antes de descansar."],
  "dados-de-vida": [
    "Dados de Vida",
    "Um por nível. Num descanso curto, role e some o modificador de Constituição para recuperar PV.",
  ],
  "descanso-curto": ["Descanso curto", "Uma hora parado. Gaste Dados de Vida para recuperar PV."],
  "descanso-longo": [
    "Descanso longo",
    "Oito horas. Recupera todos os PV, Dados de Vida, espaços de magia e habilidades.",
  ],
  "testes-morte": [
    "Salvaguarda contra a morte",
    "A 0 PV, no começo de cada turno role um d20 puro: 10 ou mais é sucesso. Três sucessos estabilizam; três falhas matam. 20 levanta com 1 PV; 1 vale duas falhas.",
  ],
  estavel: ["Estável", "Desmaiado, mas fora de perigo."],
  condicao: ["Condição", "Um estado que atrapalha, como Caído ou Envenenado."],
  maestria: ["Maestria em Arma", "Um efeito extra ao usar certas armas."],
  talento: ["Talento", "Uma vantagem extra do personagem."],
  antecedente: ["Antecedente", "O que o personagem fazia antes de se aventurar."],
  especie: ["Espécie", "De que povo o personagem é: humano, elfo, anão..."],
  classe: ["Classe", "O que o personagem faz: guerreiro, mago..."],
  po: ["PO (peça de ouro)", "A moeda do jogo."],
};
