/* Generado desde backend/app/schemas.py con npm run gen:tipos. No editar. */

export type Comando = StartSimulation | InjectEvent | PauseResume | Replay | ResumeFromSeq | Intervenir;
export type Agentes = number;
export type Gemela = boolean;
export type Agente = string;
export type Directiva = string | null;
export type Id = string | null;
/**
 * This interface was referenced by `ProtocoloSimulador`'s JSON-Schema
 * via the `definition` "ModoControl".
 */
export type ModoControl = "GUION" | "DIRECTIVA" | "FANATICO";
export type Origen = "programada" | "en_vivo";
export type Ronda = number;
export type Tipo = "CONTROLAR";
export type XFijo = number | null;
export type Agente1 = string;
export type Id1 = string | null;
export type Origen1 = "programada" | "en_vivo";
export type Ronda1 = number;
export type Tipo1 = "LIBERAR";
export type AccionGuionada = "PUBLICAR" | "RESPONDER";
export type ActitudRumor = "afirma" | "duda" | "desmiente";
export type Agente2 = string;
export type Contenido = string;
export type Id2 = string | null;
export type Objetivo = string | null;
export type Origen2 = "programada" | "en_vivo";
export type Ronda2 = number;
export type RumorId = string | null;
export type Tipo2 = "PUBLICACION_GUIONADA";
export type Agente3 = string;
export type Id3 = string | null;
export type Origen3 = "programada" | "en_vivo";
export type Puntaje = number | null;
export type Recuerdo = string | null;
export type Ronda3 = number;
export type Tipo3 = "IMPLANTE";
export type Id4 = string | null;
export type Origen4 = "programada" | "en_vivo";
export type Ronda4 = number;
export type Direccion = number;
export type Fuerza = number;
export type Id5 = string;
export type Texto = string;
export type Veracidad = "falso" | "verdadero" | "no_verificable";
export type Tipo4 = "CREAR_RUMOR";
/**
 * @maxItems 200
 */
export type Intervenciones = (ControlarAgente | LiberarAgente | PublicacionGuionada | Implante | CrearRumor)[];
export type Modelo = string | null;
export type DeltaMax = number;
export type Gamma = number;
export type LambdaDecaimiento = number;
export type Tau = number;
export type UmbralConfianza = number;
export type Variante = "completa" | "minima" | "solo_prompt";
export type Rondas = number;
export type Semilla = number;
export type TextoSemilla = string;
export type Type = "START_SIMULATION";
export type Direccion1 = number;
export type Intensidad = number;
export type Texto1 = string;
export type Type1 = "INJECT_EVENT";
export type Pausar = boolean;
export type Type2 = "PAUSE_RESUME";
export type RunId = string;
export type Type3 = "REPLAY";
export type Velocidad = number;
export type RunId1 = string;
export type Seq = number;
export type Type4 = "RESUME_FROM_SEQ";
export type Intervencion = ControlarAgente | LiberarAgente | PublicacionGuionada | Implante | CrearRumor;
export type Type5 = "INTERVENE";
export type Control = ControlReplayStatus | ControlErrorComando;
export type Estado = "iniciado" | "terminado" | "cancelado";
export type Eventos = number | null;
export type RunId2 = string;
export type Type6 = "REPLAY_STATUS";
export type V = 1;
export type AgentId = string | null;
export type Code = string;
export type Message = string;
export type Recoverable = boolean;
export type Type7 = "COMMAND_ERROR";
export type V1 = 1;
export type Envoltura =
  | EnvSimulationInit
  | EnvAgentAction
  | EnvRoundSummary
  | EnvFinalReport
  | EnvError
  | EnvInterventionApplied
  | EnvRumorUpdate;
export type Advertencias = string[];
export type Destino = string;
export type Origen5 = string;
export type Peso = number;
export type Sintetica = boolean;
/**
 * This interface was referenced by `ProtocoloSimulador`'s JSON-Schema
 * via the `definition` "TipoRelacion".
 */
export type TipoRelacion = "alianza" | "conflicto" | "dependencia" | "informacion" | "jerarquia";
export type Links = EnlaceInit[];
/**
 * @minItems 1
 */
export type Nodes = [NodoInit, ...NodoInit[]];
export type Id6 = string;
export type Influencia = number;
export type Nombre = string;
/**
 * This interface was referenced by `ProtocoloSimulador`'s JSON-Schema
 * via the `definition` "Origen".
 */
export type Origen6 = "extraido" | "inferido";
/**
 * This interface was referenced by `ProtocoloSimulador`'s JSON-Schema
 * via the `definition` "Postura".
 */
export type Postura = "A_FAVOR" | "EN_CONTRA" | "NEUTRAL" | "ESCEPTICO";
export type Puntaje1 = number;
export type Rol = string;
export type Rondas1 = number;
export type Semilla1 = number;
export type RunId3 = string;
export type Seq1 = number;
export type Ts = number;
export type Type8 = "SIMULATION_INIT";
export type V2 = 1;
/**
 * This interface was referenced by `ProtocoloSimulador`'s JSON-Schema
 * via the `definition` "Accion".
 */
export type Accion = "PUBLICAR" | "RESPONDER" | "OBSERVAR";
export type AgentId1 = string;
export type Content = string;
/**
 * Lo que el agente declara sobre un rumor que recibió (campo dinámico de su decisión).
 *
 * This interface was referenced by `ProtocoloSimulador`'s JSON-Schema
 * via the `definition` "ActitudCreencia".
 */
export type ActitudCreencia = "cree" | "duda" | "rechaza";
export type RumorId1 = string;
export type Creencias = CreenciaRumor[];
export type AutorId = string;
/**
 * Escala con la que el LLM califica cada mensaje recibido (ADR-004).
 *
 * Se usa una lista cerrada en lugar de un número porque la gramática de salida estructurada
 * hace cumplir los valores de una enumeración, pero no los rangos numéricos.
 *
 * This interface was referenced by `ProtocoloSimulador`'s JSON-Schema
 * via the `definition` "NivelPersuasion".
 */
export type NivelPersuasion = "nada" | "poco" | "algo" | "bastante" | "mucho";
export type Evaluaciones = Evaluacion[];
export type EventosEnContexto = string[];
export type Fallback = boolean;
export type Reintentos = number;
export type Repetida = boolean;
export type Round = number;
export type Score = number;
export type TargetId = string | null;
export type Thought = string;
export type RunId4 = string;
export type Seq2 = number;
export type Ts1 = number;
export type Type9 = "AGENT_ACTION";
export type V3 = 1;
export type Bimodalidad = number | null;
export type Coherencia = number | null;
export type DuracionS = number;
export type Entropia = number;
export type Homogeneizacion = number | null;
export type Round1 = number;
export type Varianza = number;
export type RunId5 = string;
export type Seq3 = number;
export type Ts2 = number;
export type Type10 = "ROUND_SUMMARY";
export type V4 = 1;
export type Aviso = string;
export type Consensos = string[];
export type AgentId2 = string | null;
export type Detalle = string;
export type InterventionId = string;
export type Origen7 = "programada" | "en_vivo";
export type Round2 = number;
export type Tipo5 = "CONTROLAR" | "LIBERAR" | "PUBLICACION_GUIONADA" | "IMPLANTE" | "CREAR_RUMOR" | "EVENTO_EXTERNO";
export type Intervenciones1 = InterventionApplied[];
export type AgentId3 = string;
export type Motivo = string;
export type Lideres = LiderEmergente[];
export type Limitaciones = string[];
export type Descripcion = string;
export type Round3 = number;
export type PuntosInflexion = PuntoInflexion[];
export type Resumen = string;
export type RunId6 = string;
export type Seq4 = number;
export type Ts3 = number;
export type Type11 = "FINAL_REPORT";
export type V5 = 1;
export type RunId7 = string;
export type Seq5 = number;
export type Ts4 = number;
export type Type12 = "ERROR";
export type V6 = 1;
export type RunId8 = string;
export type Seq6 = number;
export type Ts5 = number;
export type Type13 = "INTERVENTION_APPLIED";
export type V7 = 1;
export type Destino1 = string;
export type Origen8 = string;
export type Round4 = number;
export type AristasNuevas = AristaRumor[];
/**
 * Lo que hace una publicación con un rumor, según el juez.
 *
 * This interface was referenced by `ProtocoloSimulador`'s JSON-Schema
 * via the `definition` "ActitudPublicacion".
 */
export type ActitudPublicacion = "afirma" | "duda" | "desmiente";
export type AgentId4 = string;
export type Guionada = boolean;
export type Publicaciones = PublicacionRumor[];
export type Round5 = number;
export type RumorId2 = string;
export type RunId9 = string;
export type Seq7 = number;
export type Ts6 = number;
export type Type14 = "RUMOR_UPDATE";
export type V8 = 1;
/**
 * Estados por rumor, al estilo de los modelos epidemiológicos (ARQUITECTURA §5.6).
 *
 * This interface was referenced by `ProtocoloSimulador`'s JSON-Schema
 * via the `definition` "EstadoRumor".
 */
export type EstadoRumor = "IGNORANTE" | "EXPUESTO" | "CREYENTE" | "DIFUSOR" | "DUDOSO" | "RECHAZA";

/**
 * Protocolo WebSocket v1. Generado; no editar.
 */
export interface ProtocoloSimulador {
  comando: Comando;
  control: Control;
  envoltura: Envoltura;
}
/**
 * This interface was referenced by `ProtocoloSimulador`'s JSON-Schema
 * via the `definition` "StartSimulation".
 */
export interface StartSimulation {
  agentes: Agentes;
  gemela?: Gemela;
  intervenciones?: Intervenciones;
  modelo?: Modelo;
  regla?: ParametrosRegla;
  rondas: Rondas;
  semilla: Semilla;
  texto_semilla: TextoSemilla;
  type?: Type;
}
/**
 * This interface was referenced by `ProtocoloSimulador`'s JSON-Schema
 * via the `definition` "ControlarAgente".
 */
export interface ControlarAgente {
  agente: Agente;
  directiva?: Directiva;
  id?: Id;
  modo: ModoControl;
  origen?: Origen;
  ronda: Ronda;
  tipo?: Tipo;
  x_fijo?: XFijo;
}
/**
 * This interface was referenced by `ProtocoloSimulador`'s JSON-Schema
 * via the `definition` "LiberarAgente".
 */
export interface LiberarAgente {
  agente: Agente1;
  id?: Id1;
  origen?: Origen1;
  ronda: Ronda1;
  tipo?: Tipo1;
}
/**
 * Lo que publica un agente en modo GUION en `ronda`.
 *
 * This interface was referenced by `ProtocoloSimulador`'s JSON-Schema
 * via the `definition` "PublicacionGuionada".
 */
export interface PublicacionGuionada {
  accion?: AccionGuionada;
  actitud_rumor?: ActitudRumor;
  agente: Agente2;
  contenido: Contenido;
  id?: Id2;
  objetivo?: Objetivo;
  origen?: Origen2;
  ronda: Ronda2;
  rumor_id?: RumorId;
  tipo?: Tipo2;
}
/**
 * Modifica a un agente sin que lo sepa: su puntaje, un recuerdo falso o ambos.
 *
 * This interface was referenced by `ProtocoloSimulador`'s JSON-Schema
 * via the `definition` "Implante".
 */
export interface Implante {
  agente: Agente3;
  id?: Id3;
  origen?: Origen3;
  puntaje?: Puntaje;
  recuerdo?: Recuerdo;
  ronda: Ronda3;
  tipo?: Tipo3;
}
/**
 * This interface was referenced by `ProtocoloSimulador`'s JSON-Schema
 * via the `definition` "CrearRumor".
 */
export interface CrearRumor {
  id?: Id4;
  origen?: Origen4;
  ronda: Ronda4;
  rumor: Rumor;
  tipo?: Tipo4;
}
/**
 * This interface was referenced by `ProtocoloSimulador`'s JSON-Schema
 * via the `definition` "Rumor".
 */
export interface Rumor {
  direccion: Direccion;
  fuerza?: Fuerza;
  id: Id5;
  texto: Texto;
  veracidad: Veracidad;
}
/**
 * Parámetros de la regla de opinión (ARQUITECTURA §5.3–5.4). Se guardan en cada corrida.
 *
 * This interface was referenced by `ProtocoloSimulador`'s JSON-Schema
 * via the `definition` "ParametrosRegla".
 */
export interface ParametrosRegla {
  delta_max?: DeltaMax;
  gamma?: Gamma;
  lambda_decaimiento?: LambdaDecaimiento;
  tau?: Tau;
  umbral_confianza?: UmbralConfianza;
  variante?: Variante;
}
/**
 * This interface was referenced by `ProtocoloSimulador`'s JSON-Schema
 * via the `definition` "InjectEvent".
 */
export interface InjectEvent {
  direccion: Direccion1;
  intensidad: Intensidad;
  texto: Texto1;
  type?: Type1;
}
/**
 * This interface was referenced by `ProtocoloSimulador`'s JSON-Schema
 * via the `definition` "PauseResume".
 */
export interface PauseResume {
  pausar: Pausar;
  type?: Type2;
}
/**
 * This interface was referenced by `ProtocoloSimulador`'s JSON-Schema
 * via the `definition` "Replay".
 */
export interface Replay {
  run_id: RunId;
  type?: Type3;
  velocidad?: Velocidad;
}
/**
 * This interface was referenced by `ProtocoloSimulador`'s JSON-Schema
 * via the `definition` "ResumeFromSeq".
 */
export interface ResumeFromSeq {
  run_id: RunId1;
  seq: Seq;
  type?: Type4;
}
/**
 * Intervención en vivo sobre la corrida activa. Rige desde la ronda siguiente: el
 * servidor reemplaza `ronda` y marca `origen = "en_vivo"`.
 *
 * This interface was referenced by `ProtocoloSimulador`'s JSON-Schema
 * via the `definition` "Intervenir".
 */
export interface Intervenir {
  intervencion: Intervencion;
  type?: Type5;
}
/**
 * Enmarca un Replay: el cliente sabe que los eventos siguientes son de una reproducción.
 *
 * This interface was referenced by `ProtocoloSimulador`'s JSON-Schema
 * via the `definition` "ControlReplayStatus".
 */
export interface ControlReplayStatus {
  payload: ReplayStatusPayload;
  type?: Type6;
  v?: V;
}
/**
 * This interface was referenced by `ProtocoloSimulador`'s JSON-Schema
 * via the `definition` "ReplayStatusPayload".
 */
export interface ReplayStatusPayload {
  estado: Estado;
  eventos?: Eventos;
  run_id: RunId2;
}
/**
 * Error de un comando de este cliente (inválido o no aplicable). Es recuperable.
 *
 * This interface was referenced by `ProtocoloSimulador`'s JSON-Schema
 * via the `definition` "ControlErrorComando".
 */
export interface ControlErrorComando {
  payload: ErrorPayload;
  type?: Type7;
  v?: V1;
}
/**
 * This interface was referenced by `ProtocoloSimulador`'s JSON-Schema
 * via the `definition` "ErrorPayload".
 */
export interface ErrorPayload {
  agent_id?: AgentId;
  code: Code;
  message: Message;
  recoverable: Recoverable;
}
/**
 * This interface was referenced by `ProtocoloSimulador`'s JSON-Schema
 * via the `definition` "EnvSimulationInit".
 */
export interface EnvSimulationInit {
  payload: SimulationInit;
  run_id: RunId3;
  seq: Seq1;
  ts: Ts;
  type?: Type8;
  v?: V2;
}
/**
 * This interface was referenced by `ProtocoloSimulador`'s JSON-Schema
 * via the `definition` "SimulationInit".
 */
export interface SimulationInit {
  advertencias?: Advertencias;
  config: Config;
  links: Links;
  nodes: Nodes;
  rondas: Rondas1;
  semilla: Semilla1;
}
export interface Config {
  [k: string]: unknown;
}
/**
 * This interface was referenced by `ProtocoloSimulador`'s JSON-Schema
 * via the `definition` "EnlaceInit".
 */
export interface EnlaceInit {
  destino: Destino;
  origen: Origen5;
  peso: Peso;
  sintetica?: Sintetica;
  tipo: TipoRelacion;
}
/**
 * This interface was referenced by `ProtocoloSimulador`'s JSON-Schema
 * via the `definition` "NodoInit".
 */
export interface NodoInit {
  id: Id6;
  influencia: Influencia;
  nombre: Nombre;
  origen: Origen6;
  postura: Postura;
  puntaje: Puntaje1;
  rol: Rol;
}
/**
 * This interface was referenced by `ProtocoloSimulador`'s JSON-Schema
 * via the `definition` "EnvAgentAction".
 */
export interface EnvAgentAction {
  payload: AgentAction;
  run_id: RunId4;
  seq: Seq2;
  ts: Ts1;
  type?: Type9;
  v?: V3;
}
/**
 * This interface was referenced by `ProtocoloSimulador`'s JSON-Schema
 * via the `definition` "AgentAction".
 */
export interface AgentAction {
  action: Accion;
  agent_id: AgentId1;
  content: Content;
  controlado?: ModoControl | null;
  creencias?: Creencias;
  declared_stance: Postura;
  evaluaciones?: Evaluaciones;
  eventos_en_contexto?: EventosEnContexto;
  fallback?: Fallback;
  new_stance: Postura;
  old_stance: Postura;
  reintentos?: Reintentos;
  repetida?: Repetida;
  round: Round;
  score: Score;
  target_id?: TargetId;
  thought: Thought;
}
/**
 * This interface was referenced by `ProtocoloSimulador`'s JSON-Schema
 * via the `definition` "CreenciaRumor".
 */
export interface CreenciaRumor {
  actitud: ActitudCreencia;
  rumor_id: RumorId1;
}
/**
 * This interface was referenced by `ProtocoloSimulador`'s JSON-Schema
 * via the `definition` "Evaluacion".
 */
export interface Evaluacion {
  autor_id: AutorId;
  persuasion: NivelPersuasion;
}
/**
 * This interface was referenced by `ProtocoloSimulador`'s JSON-Schema
 * via the `definition` "EnvRoundSummary".
 */
export interface EnvRoundSummary {
  payload: RoundSummary;
  run_id: RunId5;
  seq: Seq3;
  ts: Ts2;
  type?: Type10;
  v?: V4;
}
/**
 * This interface was referenced by `ProtocoloSimulador`'s JSON-Schema
 * via the `definition` "RoundSummary".
 */
export interface RoundSummary {
  bimodalidad?: Bimodalidad;
  coherencia?: Coherencia;
  distribucion: Distribucion;
  duracion_s: DuracionS;
  entropia: Entropia;
  homogeneizacion?: Homogeneizacion;
  round: Round1;
  varianza: Varianza;
}
export interface Distribucion {
  [k: string]: number;
}
/**
 * This interface was referenced by `ProtocoloSimulador`'s JSON-Schema
 * via the `definition` "EnvFinalReport".
 */
export interface EnvFinalReport {
  payload: FinalReport;
  run_id: RunId6;
  seq: Seq4;
  ts: Ts3;
  type?: Type11;
  v?: V5;
}
/**
 * This interface was referenced by `ProtocoloSimulador`'s JSON-Schema
 * via the `definition` "FinalReport".
 */
export interface FinalReport {
  aviso: Aviso;
  consensos?: Consensos;
  intervenciones?: Intervenciones1;
  lideres?: Lideres;
  limitaciones?: Limitaciones;
  puntos_inflexion?: PuntosInflexion;
  resumen: Resumen;
}
/**
 * This interface was referenced by `ProtocoloSimulador`'s JSON-Schema
 * via the `definition` "InterventionApplied".
 */
export interface InterventionApplied {
  agent_id?: AgentId2;
  detalle: Detalle;
  intervention_id: InterventionId;
  origen: Origen7;
  round: Round2;
  tipo: Tipo5;
}
/**
 * This interface was referenced by `ProtocoloSimulador`'s JSON-Schema
 * via the `definition` "LiderEmergente".
 */
export interface LiderEmergente {
  agent_id: AgentId3;
  motivo: Motivo;
}
/**
 * This interface was referenced by `ProtocoloSimulador`'s JSON-Schema
 * via the `definition` "PuntoInflexion".
 */
export interface PuntoInflexion {
  descripcion: Descripcion;
  round: Round3;
}
/**
 * This interface was referenced by `ProtocoloSimulador`'s JSON-Schema
 * via the `definition` "EnvError".
 */
export interface EnvError {
  payload: ErrorPayload;
  run_id: RunId7;
  seq: Seq5;
  ts: Ts4;
  type?: Type12;
  v?: V6;
}
/**
 * This interface was referenced by `ProtocoloSimulador`'s JSON-Schema
 * via the `definition` "EnvInterventionApplied".
 */
export interface EnvInterventionApplied {
  payload: InterventionApplied;
  run_id: RunId8;
  seq: Seq6;
  ts: Ts5;
  type?: Type13;
  v?: V7;
}
/**
 * This interface was referenced by `ProtocoloSimulador`'s JSON-Schema
 * via the `definition` "EnvRumorUpdate".
 */
export interface EnvRumorUpdate {
  payload: RumorUpdate;
  run_id: RunId9;
  seq: Seq7;
  ts: Ts6;
  type?: Type14;
  v?: V8;
}
/**
 * This interface was referenced by `ProtocoloSimulador`'s JSON-Schema
 * via the `definition` "RumorUpdate".
 */
export interface RumorUpdate {
  aristas_nuevas?: AristasNuevas;
  estados: Estados;
  publicaciones?: Publicaciones;
  round: Round5;
  rumor_id: RumorId2;
}
/**
 * This interface was referenced by `ProtocoloSimulador`'s JSON-Schema
 * via the `definition` "AristaRumor".
 */
export interface AristaRumor {
  destino: Destino1;
  origen: Origen8;
  round: Round4;
}
export interface Estados {
  [k: string]: number;
}
/**
 * This interface was referenced by `ProtocoloSimulador`'s JSON-Schema
 * via the `definition` "PublicacionRumor".
 */
export interface PublicacionRumor {
  actitud: ActitudPublicacion;
  agent_id: AgentId4;
  guionada?: Guionada;
}
