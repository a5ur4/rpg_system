/* Gerado dos schemas Pydantic (backend/app/schemas). Não edite: rode `pnpm gen:types`. */

export type Id = string;
export type Papel = "mestre" | "jogador" | "telao";
export type Texto = string;
export type Atributo = "forca" | "destreza" | "constituicao" | "inteligencia" | "sabedoria" | "carisma";
export type IdEquipamento = string;
export type IdMagia = string;
export type PaginaSrd = number;
export type IdPericia = string;
export type IdTalento = string;
export type CategoriaArma = "simples" | "marcial";
export type Dados = string;
export type IdMaestria = string;
export type PropriedadeArma =
  "acuidade" | "alcance" | "arremesso" | "duas-maos" | "leve" | "municao" | "pesada" | "recarga" | "versatil";
export type TipoDano =
  | "acido"
  | "contundente"
  | "cortante"
  | "eletrico"
  | "energia"
  | "fogo"
  | "frio"
  | "necrotico"
  | "perfurante"
  | "psiquico"
  | "radiante"
  | "trovejante"
  | "veneno";
export type CategoriaArmadura = "leve" | "media" | "pesada" | "escudo";
export type TipoAlvo = "sala" | "monstro" | "npc" | "personagem";
export type DificuldadeEncontro = "baixa" | "moderada" | "alta";
export type IdMonstro = string;
export type IdNpc = string;
export type IdSala = string;
export type IdImagem = string;
export type Dado = "d4" | "d6" | "d8" | "d10" | "d12" | "d20" | "d100";
export type Recarga = "descanso-curto" | "descanso-longo";
export type Nivel = number;
export type NomeDeEntrada = string;
export type Pin = string;
export type Tamanho = "miudo" | "pequeno" | "medio" | "grande" | "enorme" | "imenso";
export type EventoJogador =
  | Conectado
  | Pong
  | Erro
  | ImagemTelao
  | EstadoJogador
  | SalaAtualizadaPublica
  | CombateAtualizadoPublico
  | RolagemRegistradaPublica
  | RegistroAdicionadoPublico
  | PersonagemAtualizado
  | PersonagemResumoAtualizado;
export type TipoImagem = "cenario" | "personagem" | "monstro" | "npc" | "mapa";
export type TituloImagem = string;
export type IdClasse = string;
export type IdCondicao = string;
export type IdEspecie = string;
export type NomeJogador = string;
export type NaoNegativo = number;
/**
 * O que jogador e telão sabem da vida de um monstro ou NPC, no lugar dos PV.
 */
export type EstadoCriatura = "ileso" | "ferido" | "muito-ferido" | "derrotado";
export type TipoCombatente = "personagem" | "monstro" | "npc";
export type Valor = number;
export type IdAntecedente = string;
export type ValorBase = number;
export type Dificuldade = "facil" | "media" | "dificil";
export type IdArma = string;
export type MetodoAtributos = "conjunto-padrao" | "compra-pontos" | "rolagem";
export type FonteRolagem = "fisico" | "virtual";
export type ModoRolagem = "normal" | "vantagem" | "desvantagem";
export type Quantidade = number;
export type SituacaoSessao = "preparacao" | "em-andamento" | "pausada" | "encerrada";
export type EventoMestre =
  | Conectado
  | Pong
  | Erro
  | ImagemTelao
  | EstadoMestre
  | SalaAtualizadaMestre
  | CombateAtualizadoMestre
  | RolagemRegistradaMestre
  | RegistroAdicionadoMestre
  | PersonagemAtualizado;
export type ModoTelao = "espera" | "cenario" | "imagem" | "mapa" | "combate";
export type IdPista = string;
export type Visibilidade = "publico" | "mestre";
export type EventoTelao =
  | Conectado
  | Pong
  | Erro
  | ImagemTelao
  | EstadoTelao
  | SalaAtualizadaPublica
  | CombateAtualizadoPublico
  | RolagemRegistradaPublica
  | RegistroAdicionadoPublico
  | PersonagemResumoAtualizado;
export type NomeArquivo = string;
export type CategoriaItem = "equipamento" | "ferramenta" | "pocao" | "municao" | "pacote" | "foco";
export type Circulo = number;
/**
 * Listas de magia do SRD usadas aqui. A de druida não é uma classe jogável.
 */
export type ListaMagia = "clerigo" | "druida" | "mago" | "patrulheiro";
export type Componente = "v" | "s" | "m";
export type NivelDesafio = string;
export type CategoriaTalento = "origem" | "geral" | "estilo-de-luta" | "dadiva-epica";

/**
 * Raiz que referencia tudo o que o frontend precisa conhecer.
 */
export interface Contratos {
  acesso: Acesso;
  antecedente: Antecedente;
  arma: Arma;
  armadura: Armadura;
  associacao: Associacao;
  aventura: Aventura;
  classe: Classe;
  condicao: Condicao;
  entradaJogador: EntradaJogador;
  entradaMestre: EntradaMestre;
  entradaTelao: EntradaTelao;
  especie: Especie;
  eventoCliente: EventoCliente;
  eventoJogador: EventoJogador;
  eventoMestre: EventoMestre;
  eventoTelao: EventoTelao;
  fichaRecusada: FichaRecusada;
  fichaSalva: FichaSalva;
  identidade: Identidade;
  imagem: Imagem;
  imagemEsperada: ImagemEsperada;
  imagemMestre: ImagemMestre;
  item: Item;
  jogador: Jogador;
  linkTelao: LinkTelao;
  maestria: Maestria;
  magia: Magia;
  metodosAtributos: MetodosAtributos;
  monstro: Monstro;
  mudancaImagem: MudancaImagem;
  novaRolagem: NovaRolagem;
  novoPersonagem: NovoPersonagem;
  novoPin: NovoPin;
  npc: Npc;
  pedidoPrevia: PedidoPrevia;
  pericia: Pericia;
  personagem: Personagem;
  personagemResumo: PersonagemResumo;
  previa: Previa;
  regras: Regras;
  resumoBackup: ResumoBackup;
  revelacao: Revelacao;
  salaDeJogo: SalaDeJogo;
  saude: Saude;
  talento: Talento;
  termoGlossario: TermoGlossario;
}
export interface Acesso {
  jogadorId: Id | null;
  nome: string | null;
  papel: Papel;
  token: Texto;
}
export interface Antecedente {
  /**
   * @minItems 3
   * @maxItems 3
   */
  atributos: Atributo[];
  descricao: Texto;
  equipamento: OpcaoEquipamento[];
  escolhas: GrupoEscolha[];
  ferramenta: Texto;
  id: Id;
  nome: Texto;
  nomeOriginal: Texto;
  paginaSrd: PaginaSrd;
  /**
   * @minItems 2
   * @maxItems 2
   */
  pericias: IdPericia[];
  resumo: Texto;
  talentoId: IdTalento;
}
export interface OpcaoEquipamento {
  id: Id;
  itens: ItemQuantidade[];
  pecasDeOuro: number;
}
export interface ItemQuantidade {
  itemId: IdEquipamento;
  quantidade: number;
}
/**
 * Escolha dentro de uma característica, traço ou talento (ex.: linhagem élfica).
 */
export interface GrupoEscolha {
  id: Id;
  nome: Texto;
  /**
   * @minItems 1
   */
  opcoes: Opcao[];
  quantidade: number;
}
export interface Opcao {
  descricao: Texto;
  id: Id;
  magias: IdMagia[];
  nome: Texto;
  nomeOriginal: Texto;
  paginaSrd: PaginaSrd;
  resumo: Texto;
}
export interface Arma {
  aDistancia: boolean;
  alcance: AlcanceArma | null;
  categoria: CategoriaArma;
  custoPo: number;
  dano: Dados;
  danoVersatil: Dados | null;
  descricao: Texto;
  id: Id;
  maestriaId: IdMaestria;
  nome: Texto;
  nomeOriginal: Texto;
  paginaSrd: PaginaSrd;
  pesoKg: number;
  propriedades: PropriedadeArma[];
  resumo: Texto;
  tipoDano: TipoDano;
}
export interface AlcanceArma {
  longoMetros: number;
  normalMetros: number;
}
export interface Armadura {
  ca: number;
  categoria: CategoriaArmadura;
  custoPo: number;
  descricao: Texto;
  desvantagemFurtividade: boolean;
  forcaMinima: number | null;
  id: Id;
  maximoDestreza: number | null;
  nome: Texto;
  nomeOriginal: Texto;
  paginaSrd: PaginaSrd;
  pesoKg: number;
  resumo: Texto;
  somaDestreza: boolean;
}
export interface Associacao {
  alvoId: Id;
  alvoTipo: TipoAlvo;
}
export interface Aventura {
  id: Id;
  nome: Texto;
  notasMestre: string;
  premissa: Texto;
  /**
   * @minItems 1
   */
  salas: Sala[];
}
export interface Sala {
  id: Id;
  mestre: SalaMestre;
  publico: SalaPublico;
}
export interface SalaMestre {
  descricao: Texto;
  encontros: Encontro[];
  notas: string;
  pistas: Pista[];
  saidas: Saida[];
  seTravar: string;
  tempoMinutos: number;
  testes: Teste[];
}
export interface Encontro {
  descricao: Texto;
  dificuldade: DificuldadeEncontro | null;
  id: Id;
  monstros: MonstroEncontro[];
  nome: Texto;
  npcs: IdNpc[];
  opcional: boolean;
  saidaSemCombate: string;
}
export interface MonstroEncontro {
  monstroId: IdMonstro;
  quantidade: number;
}
export interface Pista {
  /**
   * @minItems 1
   */
  comoObter: Texto[];
  essencial: boolean;
  id: Id;
  texto: Texto;
}
export interface Saida {
  descricao: Texto;
  salaId: IdSala;
}
export interface Teste {
  atributo: Atributo;
  cd: number;
  descricao: Texto;
  falha: string;
  periciaId: IdPericia | null;
  sucesso: Texto;
}
export interface SalaPublico {
  cenarioImagemId: IdImagem | null;
  nome: Texto;
  textoLeitura: Texto;
}
export interface Classe {
  atributoConjuracao: Atributo | null;
  /**
   * @minItems 1
   */
  atributosPrimarios: Atributo[];
  dadoDeVida: Dado;
  descricao: Texto;
  equipamentoInicial: OpcaoEquipamento[];
  id: Id;
  /**
   * @minItems 1
   */
  niveis: NivelClasse[];
  nome: Texto;
  nomeOriginal: Texto;
  paginaSrd: PaginaSrd;
  pericias: EscolhaPericias;
  proficienciasArmaduras: Texto[];
  proficienciasArmas: Texto[];
  proficienciasFerramentas: Texto[];
  resumo: Texto;
  /**
   * @minItems 2
   * @maxItems 2
   */
  salvaguardas: Atributo[];
}
export interface NivelClasse {
  caracteristicas: Caracteristica[];
  espacosMagia: EspacoMagia[];
  maestriasArma: number;
  magiasGrimorio: number;
  magiasPreparadas: number;
  nivel: Nivel;
  truques: number;
}
export interface Caracteristica {
  descricao: Texto;
  escolhas: GrupoEscolha[];
  id: Id;
  magias: IdMagia[];
  nome: Texto;
  nomeOriginal: Texto;
  paginaSrd: PaginaSrd;
  resumo: Texto;
  usos: Usos | null;
}
export interface Usos {
  maximo: number;
  recupera: Recarga;
  recuperaNoDescansoCurto: number | null;
}
export interface EspacoMagia {
  circulo: number;
  total: number;
}
export interface EscolhaPericias {
  /**
   * @minItems 1
   */
  opcoes: IdPericia[];
  quantidade: number;
}
export interface Condicao {
  descricao: Texto;
  id: Id;
  nome: Texto;
  nomeOriginal: Texto;
  paginaSrd: PaginaSrd;
  resumo: Texto;
}
export interface EntradaJogador {
  codigo: string;
  nome: NomeDeEntrada;
  pin: Pin;
}
export interface EntradaMestre {
  senha: string;
}
export interface EntradaTelao {
  chave: string;
}
export interface Especie {
  descricao: Texto;
  deslocamentoMetros: number;
  id: Id;
  nome: Texto;
  nomeOriginal: Texto;
  paginaSrd: PaginaSrd;
  resumo: Texto;
  /**
   * @minItems 1
   */
  tamanhos: Tamanho[];
  tracos: Caracteristica[];
  visaoNoEscuroMetros: number;
}
export interface EventoCliente {
  dados: Vazio;
  tipo: "sistema.ping";
}
export interface Vazio {}
export interface Conectado {
  dados: DadosConectado;
  tipo: "sistema.conectado";
}
export interface DadosConectado {
  mensagem: Texto;
  servidorEm: string;
}
export interface Pong {
  dados: Vazio;
  tipo: "sistema.pong";
}
export interface Erro {
  dados: DadosErro;
  tipo: "sistema.erro";
}
export interface DadosErro {
  mensagem: Texto;
}
export interface ImagemTelao {
  dados: DadosImagemTelao;
  tipo: "telao.imagem";
}
export interface DadosImagemTelao {
  imagem: ImagemPublica | null;
}
/**
 * Imagem já revelada: sem o nome do arquivo em disco.
 */
export interface ImagemPublica {
  id: Id;
  tipo: TipoImagem;
  titulo: TituloImagem;
  url: Texto;
}
export interface EstadoJogador {
  dados: SessaoJogador;
  tipo: "sessao.estado";
}
export interface SessaoJogador {
  dadosVirtuais: boolean;
  grupo: PersonagemResumo[];
  id: Id;
  imagemTelao: ImagemPublica | null;
  imagensReveladas: ImagemPublica[];
  iniciativa: CombatentePublico[];
  npcs: NpcPublico[];
  personagem: Personagem | null;
  pistas: PistaPublica[];
  registro: RegistroPublico[];
  rodada: number;
  rolagens: RolagemPublica[];
  salaAtual: SalaPublico | null;
  situacao: SituacaoSessao;
  turnoCombatenteId: Id | null;
}
/**
 * O que os outros jogadores e o telão veem de um personagem.
 */
export interface PersonagemResumo {
  ca: number | null;
  classeId: IdClasse | null;
  condicoes: IdCondicao[];
  especieId: IdEspecie | null;
  id: Id;
  inspiracao: boolean;
  jogador: NomeJogador | null;
  nome: string;
  pvAtual: NaoNegativo | null;
  pvMaximo: NaoNegativo | null;
  retratoImagemId: IdImagem | null;
}
export interface CombatentePublico {
  condicoes: IdCondicao[];
  estado: EstadoCriatura | null;
  id: Id;
  imagemId: IdImagem | null;
  iniciativa: number;
  nome: Texto;
  personagemId: Id | null;
  tipo: TipoCombatente;
}
export interface NpcPublico {
  aparencia: Texto;
  id: Id;
  imagem: ImagemPublica | null;
  nome: Texto;
}
export interface Personagem {
  derivados: Derivados | null;
  escolhas: EscolhasPersonagem;
  estado: EstadoSessao | null;
  finalizado: boolean;
  id: Id;
  jogador: NomeJogador | null;
  retratoImagemId: IdImagem | null;
}
/**
 * Calculado pelo servidor a partir das escolhas.
 */
export interface Derivados {
  ataques: Ataque[];
  atributos: Atributos;
  bonusProficiencia: number;
  ca: number;
  conjuracao: ConjuracaoDerivada | null;
  deslocamentoMetros: number;
  espacosMagia: EspacoMagia[];
  iniciativa: number;
  magiasConcedidas: IdMagia[];
  modificadores: ValoresPorAtributo;
  outrasConjuracoes: ConjuracaoDerivada[];
  percepcaoPassiva: number;
  pericias: {
    [k: string]: number;
  };
  proficiencias: Proficiencias;
  pvMaximo: number;
  salvaguardas: ValoresPorAtributo;
  usos: UsoHabilidade[];
}
export interface Ataque {
  bonus: number;
  dano: Dados;
  nome: Texto;
  observacao: string;
  tipoDano: TipoDano;
}
/**
 * Valores de atributo (1 a 30).
 */
export interface Atributos {
  carisma: Valor;
  constituicao: Valor;
  destreza: Valor;
  forca: Valor;
  inteligencia: Valor;
  sabedoria: Valor;
}
export interface ConjuracaoDerivada {
  atributo: Atributo;
  bonusAtaque: number;
  cd: number;
}
/**
 * Um número por atributo: modificadores, salvaguardas ou bônus.
 */
export interface ValoresPorAtributo {
  carisma: number;
  constituicao: number;
  destreza: number;
  forca: number;
  inteligencia: number;
  sabedoria: number;
}
export interface Proficiencias {
  armaduras: Texto[];
  armas: Texto[];
  especializacoes: IdPericia[];
  ferramentas: Texto[];
  pericias: IdPericia[];
}
export interface UsoHabilidade {
  id: Id;
  maximo: number;
  nome: Texto;
  recupera: Recarga;
  recuperaNoDescansoCurto: number | null;
}
/**
 * O que o jogador escolhe. Tudo opcional para permitir rascunho.
 */
export interface EscolhasPersonagem {
  antecedenteId: IdAntecedente | null;
  atributosBase: AtributosRascunho;
  bonusAntecedente: ValoresPorAtributo;
  classeId: IdClasse | null;
  detalhes: DetalhesPersonagem;
  equipamentoAntecedente: Id | null;
  equipamentoClasse: Id | null;
  especializacoes: IdPericia[];
  especieId: IdEspecie | null;
  grimorio: IdMagia[];
  maestriasArma: IdArma[];
  magias: IdMagia[];
  metodoAtributos: MetodoAtributos | null;
  nivel: Nivel;
  nome: string;
  opcoes: {
    [k: string]: Id[];
  };
  pericias: IdPericia[];
  talentos: IdTalento[];
  tamanho: Tamanho | null;
  truques: IdMagia[];
}
/**
 * Atributos base, antes dos bônus. Aceita ficha incompleta.
 */
export interface AtributosRascunho {
  carisma: ValorBase | null;
  constituicao: ValorBase | null;
  destreza: ValorBase | null;
  forca: ValorBase | null;
  inteligencia: ValorBase | null;
  sabedoria: ValorBase | null;
}
export interface DetalhesPersonagem {
  aparencia: string;
  conceito: string;
  dificuldade: Dificuldade | null;
  motivacao: string;
  noSeuTurno: Texto[];
  papel: string;
  tracos: Texto[];
  vinculo: string;
}
export interface EstadoSessao {
  concentracaoMagiaId: IdMagia | null;
  condicoes: IdCondicao[];
  espacosMagiaGastos: EspacoGasto[];
  inspiracao: boolean;
  inventario: ItemInventario[];
  pecasDeOuro: NaoNegativo;
  pvAtual: NaoNegativo;
  pvTemporario: NaoNegativo;
  testesContraMorte: TestesContraMorte;
  usosGastos: {
    [k: string]: NaoNegativo;
  };
}
export interface EspacoGasto {
  circulo: number;
  gastos: NaoNegativo;
}
export interface ItemInventario {
  equipado: boolean;
  itemId: IdEquipamento | null;
  nome: Texto;
  quantidade: NaoNegativo;
}
export interface TestesContraMorte {
  falhas: number;
  sucessos: number;
}
export interface PistaPublica {
  id: Id;
  texto: Texto;
}
export interface RegistroPublico {
  criadoEm: string;
  id: Id;
  texto: Texto;
}
export interface RolagemPublica {
  autorId: Id | null;
  autorNome: Texto;
  criadoEm: string;
  dado: Dado;
  fonte: FonteRolagem;
  id: Id;
  modificador: number;
  modo: ModoRolagem;
  motivo: string;
  quantidade: Quantidade;
  resultados: number[];
  total: number;
}
export interface SalaAtualizadaPublica {
  dados: DadosSalaPublica;
  tipo: "sala.atualizada";
}
export interface DadosSalaPublica {
  sala: SalaPublico | null;
}
export interface CombateAtualizadoPublico {
  dados: CombatePublico;
  tipo: "combate.atualizado";
}
export interface CombatePublico {
  iniciativa: CombatentePublico[];
  rodada: number;
  turnoCombatenteId: Id | null;
}
export interface RolagemRegistradaPublica {
  dados: RolagemPublica;
  tipo: "rolagem.registrada";
}
export interface RegistroAdicionadoPublico {
  dados: RegistroPublico;
  tipo: "registro.adicionado";
}
export interface PersonagemAtualizado {
  dados: Personagem;
  tipo: "personagem.atualizado";
}
export interface PersonagemResumoAtualizado {
  dados: PersonagemResumo;
  tipo: "personagem.resumo";
}
export interface EstadoMestre {
  dados: SessaoMestre;
  tipo: "sessao.estado";
}
export interface SessaoMestre {
  dadosVirtuais: DadosVirtuais;
  grupo: Personagem[];
  id: Id;
  imagemTelaoId: IdImagem | null;
  imagensReveladas: IdImagem[];
  iniciativa: CombatenteMestre[];
  modoTelao: ModoTelao;
  npcsRevelados: NpcRevelado[];
  pistasReveladas: PistaRevelada[];
  registro: RegistroEvento[];
  rodada: number;
  rolagens: Rolagem[];
  salaAtual: Sala | null;
  salaAtualId: IdSala | null;
  situacao: SituacaoSessao;
  turnoCombatenteId: Id | null;
}
/**
 * Ajuste do mestre. Vale `porJogador[id]`, se houver; senão, `todos`.
 */
export interface DadosVirtuais {
  porJogador: {
    [k: string]: boolean;
  };
  todos: boolean;
}
export interface CombatenteMestre {
  ca: number;
  condicoes: IdCondicao[];
  id: Id;
  imagemId: IdImagem | null;
  iniciativa: number;
  nome: Texto;
  oculto: boolean;
  pvAtual: number;
  pvMaximo: number;
  referenciaId: Id;
  tipo: TipoCombatente;
}
/**
 * O que o mestre registra ao revelar um NPC.
 */
export interface NpcRevelado {
  id: Id;
  npcId: IdNpc;
}
/**
 * O que o mestre registra ao revelar uma pista.
 */
export interface PistaRevelada {
  id: Id;
  pistaId: IdPista;
}
export interface RegistroEvento {
  criadoEm: string;
  id: Id;
  texto: Texto;
  visibilidade: Visibilidade;
}
export interface Rolagem {
  autorId: Id | null;
  autorNome: Texto;
  criadoEm: string;
  dado: Dado;
  fonte: FonteRolagem;
  id: Id;
  modificador: number;
  modo: ModoRolagem;
  motivo: string;
  quantidade: Quantidade;
  resultados: number[];
  secreta: boolean;
  total: number;
}
export interface SalaAtualizadaMestre {
  dados: DadosSala;
  tipo: "sala.atualizada";
}
export interface DadosSala {
  sala: Sala | null;
}
export interface CombateAtualizadoMestre {
  dados: CombateMestre;
  tipo: "combate.atualizado";
}
export interface CombateMestre {
  iniciativa: CombatenteMestre[];
  rodada: number;
  turnoCombatenteId: Id | null;
}
export interface RolagemRegistradaMestre {
  dados: Rolagem;
  tipo: "rolagem.registrada";
}
export interface RegistroAdicionadoMestre {
  dados: RegistroEvento;
  tipo: "registro.adicionado";
}
export interface EstadoTelao {
  dados: SessaoTelao;
  tipo: "sessao.estado";
}
export interface SessaoTelao {
  grupo: PersonagemResumo[];
  id: Id;
  imagemTelao: ImagemPublica | null;
  imagensReveladas: ImagemPublica[];
  iniciativa: CombatentePublico[];
  modo: ModoTelao;
  npcs: NpcPublico[];
  pistas: PistaPublica[];
  registro: RegistroPublico[];
  rodada: number;
  rolagens: RolagemPublica[];
  salaAtual: SalaPublico | null;
  situacao: SituacaoSessao;
  turnoCombatenteId: Id | null;
}
/**
 * `detail` do 422 de `/finalizar`.
 */
export interface FichaRecusada {
  erros: Problema[];
  mensagem: Texto;
  pendencias: Problema[];
}
export interface Problema {
  campo: string;
  mensagem: Texto;
}
export interface FichaSalva {
  erros: Problema[];
  pendencias: Problema[];
  personagem: Personagem;
}
export interface Identidade {
  jogadorId: Id | null;
  nome: string | null;
  papel: Papel;
}
export interface Imagem {
  arquivo: NomeArquivo;
  id: Id;
  tipo: TipoImagem;
  titulo: TituloImagem;
}
/**
 * Imagem que a aventura espera. Envie com este `id` para ocupar o lugar dela.
 */
export interface ImagemEsperada {
  enviada: boolean;
  id: Id;
  tipo: TipoImagem;
  titulo: TituloImagem;
}
export interface ImagemMestre {
  arquivo: NomeArquivo;
  associacoes: Associacao[];
  id: Id;
  revelada: boolean;
  tipo: TipoImagem;
  titulo: TituloImagem;
  url: Texto;
  urlMiniatura: Texto;
}
export interface Item {
  categoria: CategoriaItem;
  cura: Dados | null;
  custoPo: number;
  descricao: Texto;
  id: Id;
  nome: Texto;
  nomeOriginal: Texto;
  paginaSrd: PaginaSrd;
  pesoKg: number;
  resumo: Texto;
}
export interface Jogador {
  criadoEm: string;
  id: Id;
  nome: Texto;
  personagemId: Id | null;
}
export interface LinkTelao {
  chave: Texto;
  url: Texto;
}
export interface Maestria {
  descricao: Texto;
  id: Id;
  nome: Texto;
  nomeOriginal: Texto;
  paginaSrd: PaginaSrd;
  resumo: Texto;
}
export interface Magia {
  alcance: Texto;
  circulo: Circulo;
  classes: ListaMagia[];
  componentes: Componente[];
  concentracao: boolean;
  cura: Dados | null;
  dano: Dados | null;
  descricao: Texto;
  duracao: Texto;
  escola: Texto;
  id: Id;
  material: Texto | null;
  nome: Texto;
  nomeOriginal: Texto;
  paginaSrd: PaginaSrd;
  resumo: Texto;
  ritual: boolean;
  tempoConjuracao: Texto;
  tipoDano: TipoDano | null;
}
export interface MetodosAtributos {
  compraPontos: CompraPontos;
  /**
   * @minItems 6
   * @maxItems 6
   */
  conjuntoPadrao: number[];
  paginaSrd: PaginaSrd | null;
  rolagem: RolagemAtributos;
  sugestoes: SugestaoAtributos[];
}
export interface CompraPontos {
  custos: {
    [k: string]: number;
  };
  pontos: number;
}
export interface RolagemAtributos {
  dado: Dado;
  descartarMenores: number;
  quantidade: number;
}
export interface SugestaoAtributos {
  atributos: Atributos;
  classeId: IdClasse;
}
export interface Monstro {
  id: Id;
  mestre: MonstroMestre;
  nomeOriginal: Texto | null;
  publico: CriaturaPublico;
}
export interface MonstroMestre {
  adaptacao: Texto | null;
  estatisticas: BlocoEstatisticas;
  notas: string;
  paginaSrd: PaginaSrd | null;
  tatica: string;
}
export interface BlocoEstatisticas {
  acoes: Acao[];
  acoesBonus: Acao[];
  alinhamento: Texto;
  atributos: Atributos;
  bonusProficiencia: number;
  ca: number;
  dadosDeVida: Dados;
  deslocamentoMetros: number;
  idiomas: Texto[];
  imunidades: TipoDano[];
  imunidadesCondicao: IdCondicao[];
  nivelDesafio: NivelDesafio;
  percepcaoPassiva: number;
  pericias: {
    [k: string]: number;
  };
  pv: number;
  reacoes: Acao[];
  resistencias: TipoDano[];
  salvaguardas: ValoresPorAtributo;
  sentidos: Texto[];
  tamanho: Tamanho;
  tipo: Texto;
  tracos: Acao[];
  vulnerabilidades: TipoDano[];
  xp: number;
}
/**
 * Traço, ação, ação bônus ou reação de um bloco de estatísticas.
 */
export interface Acao {
  bonusAtaque: number | null;
  cd: number | null;
  danos: Dano[];
  descricao: Texto;
  id: Id;
  nome: Texto;
}
export interface Dano {
  dano: Dados;
  tipoDano: TipoDano;
}
export interface CriaturaPublico {
  aparencia: Texto;
  imagemId: IdImagem | null;
  nome: Texto;
}
export interface MudancaImagem {
  tipo: TipoImagem | null;
  titulo: TituloImagem | null;
}
/**
 * Enviada pelo cliente. Dado físico informa os resultados; no virtual o servidor sorteia.
 *
 * Com vantagem ou desvantagem: só d20, `quantidade` 1 e `resultados` com os dois d20.
 */
export interface NovaRolagem {
  dado: Dado;
  fonte: FonteRolagem;
  modificador: number;
  modo: ModoRolagem;
  motivo: string;
  quantidade: Quantidade;
  resultados: number[] | null;
  secreta: boolean;
}
/**
 * Vazio, com `escolhas`, ou cópia de um pronto (`prontoId`).
 */
export interface NovoPersonagem {
  escolhas: EscolhasPersonagem | null;
  jogadorId: Id | null;
  prontoId: Id | null;
}
export interface NovoPin {
  pin: Pin;
}
export interface Npc {
  id: Id;
  mestre: NpcMestre;
  nomeOriginal: Texto | null;
  publico: CriaturaPublico;
}
export interface NpcMestre {
  estatisticas: BlocoEstatisticas | null;
  notas: string;
  objetivo: Texto;
  segredo: Texto;
  voz: Texto;
}
export interface PedidoPrevia {
  escolhas: EscolhasPersonagem;
}
export interface Pericia {
  atributo: Atributo;
  descricao: Texto;
  id: Id;
  nome: Texto;
  nomeOriginal: Texto;
  paginaSrd: PaginaSrd;
  resumo: Texto;
}
/**
 * Resultado do cálculo. `erros` são escolhas ilegais; `pendencias`, o que falta.
 */
export interface Previa {
  derivados: Derivados | null;
  erros: Problema[];
  inventario: ItemInventario[];
  pecasDeOuro: number;
  pendencias: Problema[];
}
/**
 * Tudo o que o montador de fichas precisa.
 */
export interface Regras {
  antecedentes: Antecedente[];
  armaduras: Armadura[];
  armas: Arma[];
  atributos: MetodosAtributos;
  classes: Classe[];
  condicoes: Condicao[];
  especies: Especie[];
  glossario: TermoGlossario[];
  itens: Item[];
  maestrias: Maestria[];
  magias: Magia[];
  pericias: Pericia[];
  talentos: Talento[];
}
/**
 * `nome` é a tradução adotada e `nomeOriginal` o termo em inglês.
 */
export interface TermoGlossario {
  id: Id;
  nome: Texto;
  nomeOriginal: Texto;
  paginaSrd: PaginaSrd | null;
}
export interface Talento {
  categoria: CategoriaTalento;
  descricao: Texto;
  escolhas: GrupoEscolha[];
  id: Id;
  nome: Texto;
  nomeOriginal: Texto;
  paginaSrd: PaginaSrd;
  preRequisito: Texto | null;
  repetivel: boolean;
  resumo: Texto;
}
/**
 * O que foi restaurado.
 */
export interface ResumoBackup {
  arquivos: number;
  registros: number;
}
export interface Revelacao {
  revelada: boolean;
}
export interface SalaDeJogo {
  codigo: Texto;
  urlJogadores: Texto;
}
export interface Saude {
  banco: boolean;
  status: "ok" | "erro";
  versao: string;
}
