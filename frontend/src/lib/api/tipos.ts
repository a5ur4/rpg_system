/* Gerado dos schemas Pydantic (backend/app/schemas). Não edite: rode `pnpm gen:types`. */

export type Id = string;
export type Papel = "mestre" | "jogador" | "telao";
export type Texto = string;
export type SituacaoDaFicha = "pronta" | "rascunho" | "sem-ficha";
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
export type EventoCliente =
  | Ping
  | Autenticar
  | Conferir
  | SessaoIniciar
  | SessaoPausar
  | SessaoEncerrar
  | MudarSala
  | MudarTelao
  | MostrarCelulares
  | MudarMapa
  | LiberarDados
  | Desfazer
  | RevelarPista
  | RevelarNpc
  | RevelarImagem
  | DanoPersonagem
  | CuraPersonagem
  | PvTemporarioPersonagem
  | DefinirPv
  | DefinirReducaoMaximo
  | AjusteCAPersonagem
  | EspacoMagiaPersonagem
  | UsoPersonagem
  | ItemPersonagem
  | OuroPersonagem
  | CondicaoPersonagem
  | InspiracaoPersonagem
  | ConcentracaoPersonagem
  | TesteMorte
  | Estabilizar
  | Descanso
  | IniciarCombate
  | AdicionarCombatente
  | DefinirIniciativa
  | Desempatar
  | ProximoTurno
  | DanoCombatente
  | CuraCombatente
  | PvTemporarioCombatente
  | CondicaoCombatente
  | EditarCombatente
  | TrocarBloco
  | RemoverCombatente
  | EncerrarCombate
  | Rolar;
export type TipoDestaque = "cenario" | "monstro" | "npc" | "personagem" | "pista" | "imagem";
export type ModoTelao = "espera" | "cenario" | "imagem" | "mapa" | "combate";
export type Fracao = number;
export type IdPista = string;
export type App_Schemas_Acoes__Valor = number;
/**
 * O que muda a CA durante a sessão. Os três primeiros são os ids das magias.
 */
export type EfeitoCA = "armadura-arcana" | "escudo-da-fe" | "escudo-arcano" | "livre";
export type Nome = string;
export type Delta = number;
export type NomeDeItem = string;
export type IdCondicao = string;
export type TipoDescanso = "curto" | "longo";
export type Copias = number;
export type Iniciativa = number;
export type ModoRolagem = "normal" | "vantagem" | "desvantagem";
export type FonteRolagem = "fisico" | "virtual";
export type Quantidade = number;
export type EventoJogador =
  | Conectado
  | Pong
  | Erro
  | AcaoConfirmada
  | AcaoConferida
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
export type IdEspecie = string;
export type NomeJogador = string;
export type NaoNegativo = number;
/**
 * O que jogador e telão sabem da vida de um monstro ou NPC, no lugar dos PV.
 */
export type EstadoCriatura = "ileso" | "ferido" | "muito-ferido" | "derrotado";
export type TipoCombatente = "personagem" | "monstro" | "npc";
export type App_Schemas_Base__Valor = number;
export type IdAntecedente = string;
export type ValorBase = number;
export type Dificuldade = "facil" | "media" | "dificil";
export type IdArma = string;
export type MetodoAtributos = "conjunto-padrao" | "compra-pontos" | "rolagem";
export type SituacaoSessao = "preparacao" | "em-andamento" | "pausada" | "encerrada";
export type EventoMestre =
  | Conectado
  | Pong
  | Erro
  | AcaoConfirmada
  | AcaoConferida
  | ImagemTelao
  | EstadoMestre
  | SalaAtualizadaMestre
  | CombateAtualizadoMestre
  | RolagemRegistradaMestre
  | RegistroAdicionadoMestre
  | PersonagemAtualizado
  | DesfazerAtualizado;
export type Visibilidade = "publico" | "mestre";
export type EventoTelao =
  | Conectado
  | Pong
  | Erro
  | AcaoConfirmada
  | AcaoConferida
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
  acessoExterno: AcessoExterno;
  antecedente: Antecedente;
  arma: Arma;
  armadura: Armadura;
  associacao: Associacao;
  aventura: Aventura;
  classe: Classe;
  condicao: Condicao;
  entradaConvite: EntradaConvite;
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
  materialImpresso: MaterialImpresso;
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
/**
 * O link temporário para montar a ficha de casa.
 */
export interface AcessoExterno {
  encerrado: string | null;
  endereco: string | null;
  expiraEm: string | null;
  jogadores: JogadorDeCasa[];
  ligado: boolean;
}
/**
 * Um lugar na mesa e o que falta para a ficha dele.
 */
export interface JogadorDeCasa {
  ficha: SituacaoDaFicha;
  heroi: string | null;
  nome: string;
  ultimaEntrada: string | null;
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
export interface EntradaConvite {
  convite: string;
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
export interface Ping {
  dados: Vazio;
  ref: string | null;
  tipo: "sistema.ping";
}
export interface Vazio {}
export interface Autenticar {
  dados: DadosToken;
  ref: string | null;
  tipo: "sistema.autenticar";
}
export interface DadosToken {
  token: string;
}
export interface Conferir {
  dados: DadosConferir;
  ref: string | null;
  tipo: "sistema.conferir";
}
export interface DadosConferir {
  instancia: string;
  ref: string;
}
export interface SessaoIniciar {
  dados: Vazio;
  ref: string | null;
  tipo: "sessao.iniciar";
}
export interface SessaoPausar {
  dados: Vazio;
  ref: string | null;
  tipo: "sessao.pausar";
}
export interface SessaoEncerrar {
  dados: Vazio;
  ref: string | null;
  tipo: "sessao.encerrar";
}
export interface MudarSala {
  dados: DadosMudarSala;
  ref: string | null;
  tipo: "sessao.sala";
}
export interface DadosMudarSala {
  salaId: IdSala | null;
}
export interface MudarTelao {
  dados: DadosMudarTelao;
  ref: string | null;
  tipo: "sessao.telao";
}
export interface DadosMudarTelao {
  alvo: Alvo | null;
  imagemId: IdImagem | null;
  modo: ModoTelao;
}
/**
 * Só do mestre: o que ele mandou mostrar. `id` é o da sala, monstro, NPC, personagem,
 * pista ou imagem, conforme o `tipo`.
 */
export interface Alvo {
  id: Id;
  tipo: TipoDestaque;
}
/**
 * Abre um cartão nos celulares e revela o que ele mostra (imagem, NPC ou pista).
 */
export interface MostrarCelulares {
  dados: DadosMostrarCelulares;
  ref: string | null;
  tipo: "sessao.celulares";
}
export interface DadosMostrarCelulares {
  alvo: Alvo | null;
}
export interface MudarMapa {
  dados: DadosMapa;
  ref: string | null;
  tipo: "sessao.mapa";
}
export interface DadosMapa {
  /**
   * @maxItems 40
   */
  areas: AreaMapa[];
  imagemId: IdImagem;
}
/**
 * Retângulo revelado do mapa, em frações da largura e da altura da imagem.
 */
export interface AreaMapa {
  altura: number;
  largura: number;
  x: Fracao;
  y: Fracao;
}
export interface LiberarDados {
  dados: DadosLiberarDados;
  ref: string | null;
  tipo: "sessao.dados-virtuais";
}
export interface DadosLiberarDados {
  liberado: boolean | null;
  personagemId: Id | null;
}
export interface Desfazer {
  dados: DadosDesfazer;
  ref: string | null;
  tipo: "sessao.desfazer";
}
export interface DadosDesfazer {
  acaoId: Id;
}
export interface RevelarPista {
  dados: DadosRevelarPista;
  ref: string | null;
  tipo: "revelar.pista";
}
export interface DadosRevelarPista {
  pistaId: IdPista;
  revelada: boolean;
}
export interface RevelarNpc {
  dados: DadosRevelarNpc;
  ref: string | null;
  tipo: "revelar.npc";
}
export interface DadosRevelarNpc {
  npcId: IdNpc;
  revelado: boolean;
}
export interface RevelarImagem {
  dados: DadosRevelarImagem;
  ref: string | null;
  tipo: "revelar.imagem";
}
export interface DadosRevelarImagem {
  imagemId: IdImagem;
  revelada: boolean;
}
export interface DanoPersonagem {
  dados: DadosDanoPersonagem;
  ref: string | null;
  tipo: "personagem.dano";
}
export interface DadosDanoPersonagem {
  critico: boolean;
  personagemId: Id;
  reduzMaximo: boolean;
  valor: App_Schemas_Acoes__Valor;
}
export interface CuraPersonagem {
  dados: DadosValorPersonagem;
  ref: string | null;
  tipo: "personagem.cura";
}
export interface DadosValorPersonagem {
  personagemId: Id;
  valor: App_Schemas_Acoes__Valor;
}
/**
 * Troca o valor (PV temporários não se somam). 0 tira.
 */
export interface PvTemporarioPersonagem {
  dados: DadosValorPersonagem;
  ref: string | null;
  tipo: "personagem.pv-temporario";
}
/**
 * Correção do mestre.
 */
export interface DefinirPv {
  dados: DadosValorPersonagem;
  ref: string | null;
  tipo: "personagem.pv";
}
/**
 * Correção do mestre: quanto o máximo de PV está reduzido. 0 restaura.
 */
export interface DefinirReducaoMaximo {
  dados: DadosValorPersonagem;
  ref: string | null;
  tipo: "personagem.reducao-maximo";
}
export interface AjusteCAPersonagem {
  dados: DadosAjusteCA;
  ref: string | null;
  tipo: "personagem.ajuste-ca";
}
export interface DadosAjusteCA {
  ativo: boolean;
  conjuradorId: Id | null;
  efeito: EfeitoCA;
  nome: Nome | null;
  origem: Nome | null;
  personagemId: Id;
  valor: number | null;
}
export interface EspacoMagiaPersonagem {
  dados: DadosEspacoMagia;
  ref: string | null;
  tipo: "personagem.espaco-magia";
}
export interface DadosEspacoMagia {
  circulo: number;
  personagemId: Id;
  quantidade: Delta;
}
export interface UsoPersonagem {
  dados: DadosUso;
  ref: string | null;
  tipo: "personagem.uso";
}
export interface DadosUso {
  personagemId: Id;
  quantidade: Delta;
  usoId: Id;
}
export interface ItemPersonagem {
  dados: DadosItem;
  ref: string | null;
  tipo: "personagem.item";
}
export interface DadosItem {
  equipado: boolean | null;
  itemId: IdEquipamento | null;
  nome: NomeDeItem;
  personagemId: Id;
  quantidade: Delta;
}
export interface OuroPersonagem {
  dados: DadosOuro;
  ref: string | null;
  tipo: "personagem.ouro";
}
export interface DadosOuro {
  personagemId: Id;
  quantidade: Delta;
}
export interface CondicaoPersonagem {
  dados: DadosCondicao;
  ref: string | null;
  tipo: "personagem.condicao";
}
export interface DadosCondicao {
  ativa: boolean;
  condicaoId: IdCondicao;
  personagemId: Id;
}
export interface InspiracaoPersonagem {
  dados: DadosInspiracao;
  ref: string | null;
  tipo: "personagem.inspiracao";
}
export interface DadosInspiracao {
  inspiracao: boolean;
  personagemId: Id;
}
export interface ConcentracaoPersonagem {
  dados: DadosConcentracao;
  ref: string | null;
  tipo: "personagem.concentracao";
}
export interface DadosConcentracao {
  magiaId: IdMagia | null;
  personagemId: Id;
}
export interface TesteMorte {
  dados: DadosTesteMorte;
  ref: string | null;
  tipo: "personagem.teste-morte";
}
export interface DadosTesteMorte {
  personagemId: Id;
  resultado: number | null;
}
export interface Estabilizar {
  dados: AlvoPersonagem;
  ref: string | null;
  tipo: "personagem.estabilizar";
}
export interface AlvoPersonagem {
  personagemId: Id;
}
export interface Descanso {
  dados: DadosDescanso;
  ref: string | null;
  tipo: "personagem.descanso";
}
export interface DadosDescanso {
  personagemId: Id;
  /**
   * @maxItems 20
   */
  resultados: number[];
  tipo: TipoDescanso;
  virtuais: number;
}
export interface IniciarCombate {
  dados: DadosIniciarCombate;
  ref: string | null;
  tipo: "combate.iniciar";
}
export interface DadosIniciarCombate {
  encontroId: Id | null;
  /**
   * @maxItems 20
   */
  monstros: MonstrosDoCombate[];
  personagemIds: Id[] | null;
}
export interface MonstrosDoCombate {
  monstroId: IdMonstro;
  oculto: boolean;
  quantidade: Copias;
}
export interface AdicionarCombatente {
  dados: DadosAdicionarCombatente;
  ref: string | null;
  tipo: "combate.adicionar";
}
/**
 * Um entre `monstroId`, `npcId` (com estatísticas) e `personagemId`.
 */
export interface DadosAdicionarCombatente {
  iniciativa: Iniciativa | null;
  monstroId: IdMonstro | null;
  nome: Nome | null;
  npcId: IdNpc | null;
  oculto: boolean;
  personagemId: Id | null;
  pvTemporario: App_Schemas_Acoes__Valor;
  quantidade: Copias;
}
export interface DefinirIniciativa {
  dados: DadosIniciativa;
  ref: string | null;
  tipo: "combate.iniciativa";
}
export interface DadosIniciativa {
  combatenteId: Id;
  modo: ModoRolagem;
  valor: Iniciativa | null;
}
export interface Desempatar {
  dados: DadosDesempate;
  ref: string | null;
  tipo: "combate.desempate";
}
export interface DadosDesempate {
  /**
   * @maxItems 100
   */
  ids: Id[];
}
export interface ProximoTurno {
  dados: Vazio;
  ref: string | null;
  tipo: "combate.proximo-turno";
}
export interface DanoCombatente {
  dados: DadosDanoCombatente;
  ref: string | null;
  tipo: "combate.dano";
}
export interface DadosDanoCombatente {
  combatenteId: Id;
  critico: boolean;
  /**
   * @minItems 1
   * @maxItems 10
   */
  danos: ItemDeDano[];
  lote: string | null;
  reduzMaximo: boolean;
}
export interface ItemDeDano {
  tipoDano: TipoDano | null;
  valor: App_Schemas_Acoes__Valor;
}
export interface CuraCombatente {
  dados: DadosValorCombatente;
  ref: string | null;
  tipo: "combate.cura";
}
export interface DadosValorCombatente {
  combatenteId: Id;
  lote: string | null;
  valor: App_Schemas_Acoes__Valor;
}
export interface PvTemporarioCombatente {
  dados: DadosValorCombatente;
  ref: string | null;
  tipo: "combate.pv-temporario";
}
export interface CondicaoCombatente {
  dados: DadosCondicaoCombatente;
  ref: string | null;
  tipo: "combate.condicao";
}
export interface DadosCondicaoCombatente {
  ativa: boolean;
  combatenteId: Id;
  condicaoId: IdCondicao;
  lote: string | null;
}
export interface EditarCombatente {
  dados: DadosEditarCombatente;
  ref: string | null;
  tipo: "combate.editar";
}
export interface DadosEditarCombatente {
  combatenteId: Id;
  nome: Nome | null;
  oculto: boolean | null;
}
export interface TrocarBloco {
  dados: DadosTrocarBloco;
  ref: string | null;
  tipo: "combate.trocar-bloco";
}
export interface DadosTrocarBloco {
  combatenteId: Id;
  monstroId: IdMonstro;
  mudarImagem: boolean;
  mudarNome: boolean;
}
export interface RemoverCombatente {
  dados: AlvoCombatente;
  ref: string | null;
  tipo: "combate.remover";
}
export interface AlvoCombatente {
  combatenteId: Id;
}
export interface EncerrarCombate {
  dados: Vazio;
  ref: string | null;
  tipo: "combate.encerrar";
}
export interface Rolar {
  dados: NovaRolagem;
  ref: string | null;
  tipo: "dados.rolar";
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
export interface Conectado {
  dados: DadosConectado;
  seq: number;
  tipo: "sistema.conectado";
}
export interface DadosConectado {
  instancia: string;
  mensagem: Texto;
  servidorEm: string;
}
export interface Pong {
  dados: Vazio;
  seq: number;
  tipo: "sistema.pong";
}
export interface Erro {
  dados: DadosErro;
  seq: number;
  tipo: "sistema.erro";
}
export interface DadosErro {
  mensagem: Texto;
  ref: string | null;
}
/**
 * A ação foi gravada; os eventos dela chegam antes.
 */
export interface AcaoConfirmada {
  dados: DadosConfirmada;
  seq: number;
  tipo: "acao.confirmada";
}
export interface DadosConfirmada {
  ref: string | null;
}
/**
 * Resposta a `sistema.conferir`.
 */
export interface AcaoConferida {
  dados: DadosConferida;
  seq: number;
  tipo: "acao.conferida";
}
export interface DadosConferida {
  aplicada: boolean | null;
  mensagem: string | null;
  ref: string;
}
export interface ImagemTelao {
  dados: DadosImagemTelao;
  seq: number;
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
  seq: number;
  tipo: "sessao.estado";
}
export interface SessaoJogador {
  dadosVirtuais: boolean;
  destaque: Destaque | null;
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
 * O cartão que o mestre põe na tela, com ou sem imagem.
 */
export interface Destaque {
  id: Id;
  imagem: ImagemPublica | null;
  nome: Texto;
  texto: string;
  tipo: TipoDestaque;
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
  aguardandoIniciativa: boolean;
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
  caEmVigor: number | null;
  derivados: Derivados | null;
  escolhas: EscolhasPersonagem;
  estado: EstadoSessao | null;
  finalizado: boolean;
  id: Id;
  jogador: NomeJogador | null;
  pvMaximoEmVigor: NaoNegativo | null;
  retratoImagemId: IdImagem | null;
}
/**
 * Calculado pelo servidor a partir das escolhas.
 */
export interface Derivados {
  ataques: Ataque[];
  ataquesOutrasArmas: Ataque[];
  atributos: Atributos;
  bonusProficiencia: number;
  ca: number;
  conjuracao: ConjuracaoDerivada | null;
  conjuracaoDasMagias: {
    [k: string]: ConjuracaoDerivada;
  } | null;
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
  carisma: App_Schemas_Base__Valor;
  constituicao: App_Schemas_Base__Valor;
  destreza: App_Schemas_Base__Valor;
  forca: App_Schemas_Base__Valor;
  inteligencia: App_Schemas_Base__Valor;
  sabedoria: App_Schemas_Base__Valor;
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
  equipados: IdEquipamento[];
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
  ajustesCa: AjusteCA[];
  concentracaoMagiaId: IdMagia | null;
  condicoes: IdCondicao[];
  dadosVidaGastos: NaoNegativo;
  espacosMagiaGastos: EspacoGasto[];
  inspiracao: boolean;
  inventario: ItemInventario[];
  pecasDeOuro: NaoNegativo;
  pvAtual: NaoNegativo;
  pvTemporario: NaoNegativo;
  reducaoPvMaximo: NaoNegativo;
  testesContraMorte: TestesContraMorte;
  usosGastos: {
    [k: string]: NaoNegativo;
  };
}
export interface AjusteCA {
  base: number | null;
  bonus: number;
  conjuradorId: Id | null;
  efeito: EfeitoCA;
  nome: Texto;
  origem: Texto;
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
/**
 * 3 sucessos: estável. 3 falhas: morto.
 */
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
  seq: number;
  tipo: "sala.atualizada";
}
export interface DadosSalaPublica {
  sala: SalaPublico | null;
}
export interface CombateAtualizadoPublico {
  dados: CombatePublico;
  seq: number;
  tipo: "combate.atualizado";
}
export interface CombatePublico {
  iniciativa: CombatentePublico[];
  rodada: number;
  turnoCombatenteId: Id | null;
}
export interface RolagemRegistradaPublica {
  dados: RolagemPublica;
  seq: number;
  tipo: "rolagem.registrada";
}
export interface RegistroAdicionadoPublico {
  dados: RegistroPublico;
  seq: number;
  tipo: "registro.adicionado";
}
export interface PersonagemAtualizado {
  dados: Personagem;
  seq: number;
  tipo: "personagem.atualizado";
}
export interface PersonagemResumoAtualizado {
  dados: PersonagemResumo;
  seq: number;
  tipo: "personagem.resumo";
}
export interface EstadoMestre {
  dados: SessaoMestre;
  seq: number;
  tipo: "sessao.estado";
}
export interface SessaoMestre {
  areasMapa: {
    [k: string]: AreaMapa[];
  };
  avisos: Texto[];
  cronometro: Cronometro;
  dadosVirtuais: DadosVirtuais;
  desfazer: AcaoDesfazivel[];
  destaqueCelulares: Alvo | null;
  destaqueTelao: Alvo | null;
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
 * Tempo de jogo, sem as pausas. Com `contandoDesde`, some `agora - contandoDesde` ao
 * total e ao tempo da sala atual.
 */
export interface Cronometro {
  contandoDesde: string | null;
  salas: TempoSala[];
  segundos: number;
}
export interface TempoSala {
  nome: Texto;
  previstoMinutos: number;
  salaId: IdSala;
  segundos: number;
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
export interface AcaoDesfazivel {
  autor: Texto;
  criadoEm: string;
  descricao: Texto;
  id: Id;
}
export interface CombatenteMestre {
  aguardandoIniciativa: boolean;
  ca: number;
  condicoes: IdCondicao[];
  id: Id;
  imagemId: IdImagem | null;
  iniciativa: number;
  melhorEstadoPublico: EstadoCriatura | null;
  nome: Texto;
  oculto: boolean;
  pvAtual: number;
  pvMaximo: number;
  pvTemporario: number;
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
  seq: number;
  tipo: "sala.atualizada";
}
export interface DadosSala {
  sala: Sala | null;
}
export interface CombateAtualizadoMestre {
  dados: CombateMestre;
  seq: number;
  tipo: "combate.atualizado";
}
export interface CombateMestre {
  iniciativa: CombatenteMestre[];
  rodada: number;
  turnoCombatenteId: Id | null;
}
export interface RolagemRegistradaMestre {
  dados: Rolagem;
  seq: number;
  tipo: "rolagem.registrada";
}
export interface RegistroAdicionadoMestre {
  dados: RegistroEvento;
  seq: number;
  tipo: "registro.adicionado";
}
export interface DesfazerAtualizado {
  dados: DadosDesfazivel;
  seq: number;
  tipo: "desfazer.atualizado";
}
export interface DadosDesfazivel {
  acoes: AcaoDesfazivel[];
}
export interface EstadoTelao {
  dados: SessaoTelao;
  seq: number;
  tipo: "sessao.estado";
}
export interface SessaoTelao {
  destaque: Destaque | null;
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
  quantidade: number | null;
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
/**
 * Só do mestre: o que o material impresso tem além de aventura, monstros e NPCs.
 */
export interface MaterialImpresso {
  cartas: CartaDoJuramento[];
  folhaDeControle: string;
  iniciativas: {
    [k: string]: number;
  };
  mapaJogadores: string | null;
  mapaMestre: string | null;
  regrasDoMestre: string;
  sussurros: string[];
}
export interface CartaDoJuramento {
  cena: Texto;
  frase: Texto;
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
  vagasMagia: VagaMagia[];
}
/**
 * Quantas magias de uma lista a ficha escolhe, e de onde vem o direito.
 */
export interface VagaMagia {
  circulo: number;
  lista: ListaMagia;
  quantidade: number;
  talento: Id | null;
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
  imagensSemArquivo: ImagemSemArquivo[];
  registros: number;
}
/**
 * Imagem registrada cujo arquivo não está no disco: envie o arquivo de novo.
 */
export interface ImagemSemArquivo {
  id: string;
  titulo: string;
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
