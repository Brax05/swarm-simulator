/* Generado desde backend/app/schemas.py con npm run gen:tipos. No editar. */

export type Comando = StartSimulation | InjectEvent | PauseResume | Replay | ResumeFromSeq;
export type Agentes = number;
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
export type Direccion = number;
export type Intensidad = number;
export type Texto = string;
export type Type1 = "INJECT_EVENT";
export type Pausar = boolean;
export type Type2 = "PAUSE_RESUME";
export type RunId = string;
export type Type3 = "REPLAY";
export type Velocidad = number;
export type RunId1 = string;
export type Seq = number;
export type Type4 = "RESUME_FROM_SEQ";
export type Control = ControlReplayStatus | ControlErrorComando;
export type Estado = "iniciado" | "terminado" | "cancelado";
export type Eventos = number | null;
export type RunId2 = string;
export type Type5 = "REPLAY_STATUS";
export type V = 1;
export type AgentId = string | null;
export type Code = string;
export type Message = string;
export type Recoverable = boolean;
export type Type6 = "COMMAND_ERROR";
export type V1 = 1;
export type Envoltura = EnvSimulationInit | EnvAgentAction | EnvRoundSummary | EnvFinalReport | EnvError;
export type Advertencias = string[];
export type Destino = string;
export type Origen = string;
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
export type Id = string;
export type Influencia = number;
export type Nombre = string;
/**
 * This interface was referenced by `ProtocoloSimulador`'s JSON-Schema
 * via the `definition` "Origen".
 */
export type Origen1 = "extraido" | "inferido";
/**
 * This interface was referenced by `ProtocoloSimulador`'s JSON-Schema
 * via the `definition` "Postura".
 */
export type Postura = "A_FAVOR" | "EN_CONTRA" | "NEUTRAL" | "ESCEPTICO";
export type Puntaje = number;
export type Rol = string;
export type Rondas1 = number;
export type Semilla1 = number;
export type RunId3 = string;
export type Seq1 = number;
export type Ts = number;
export type Type7 = "SIMULATION_INIT";
export type V2 = 1;
/**
 * This interface was referenced by `ProtocoloSimulador`'s JSON-Schema
 * via the `definition` "Accion".
 */
export type Accion = "PUBLICAR" | "RESPONDER" | "OBSERVAR";
export type AgentId1 = string;
export type Content = string;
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
export type Type8 = "AGENT_ACTION";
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
export type Type9 = "ROUND_SUMMARY";
export type V4 = 1;
export type Aviso = string;
export type Consensos = string[];
export type AgentId2 = string;
export type Motivo = string;
export type Lideres = LiderEmergente[];
export type Limitaciones = string[];
export type Descripcion = string;
export type Round2 = number;
export type PuntosInflexion = PuntoInflexion[];
export type Resumen = string;
export type RunId6 = string;
export type Seq4 = number;
export type Ts3 = number;
export type Type10 = "FINAL_REPORT";
export type V5 = 1;
export type RunId7 = string;
export type Seq5 = number;
export type Ts4 = number;
export type Type11 = "ERROR";
export type V6 = 1;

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
  modelo?: Modelo;
  regla?: ParametrosRegla;
  rondas: Rondas;
  semilla: Semilla;
  texto_semilla: TextoSemilla;
  type?: Type;
}
/**
 * Parámetros de la regla de opinión (README §5.3–5.4). Se guardan en cada corrida.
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
  direccion: Direccion;
  intensidad: Intensidad;
  texto: Texto;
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
 * Enmarca un Replay: el cliente sabe que los eventos siguientes son de una reproducción.
 *
 * This interface was referenced by `ProtocoloSimulador`'s JSON-Schema
 * via the `definition` "ControlReplayStatus".
 */
export interface ControlReplayStatus {
  payload: ReplayStatusPayload;
  type?: Type5;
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
  type?: Type6;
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
  type?: Type7;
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
  origen: Origen;
  peso: Peso;
  sintetica?: Sintetica;
  tipo: TipoRelacion;
}
/**
 * This interface was referenced by `ProtocoloSimulador`'s JSON-Schema
 * via the `definition` "NodoInit".
 */
export interface NodoInit {
  id: Id;
  influencia: Influencia;
  nombre: Nombre;
  origen: Origen1;
  postura: Postura;
  puntaje: Puntaje;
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
  type?: Type8;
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
  type?: Type9;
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
  type?: Type10;
  v?: V5;
}
/**
 * This interface was referenced by `ProtocoloSimulador`'s JSON-Schema
 * via the `definition` "FinalReport".
 */
export interface FinalReport {
  aviso: Aviso;
  consensos?: Consensos;
  lideres?: Lideres;
  limitaciones?: Limitaciones;
  puntos_inflexion?: PuntosInflexion;
  resumen: Resumen;
}
/**
 * This interface was referenced by `ProtocoloSimulador`'s JSON-Schema
 * via the `definition` "LiderEmergente".
 */
export interface LiderEmergente {
  agent_id: AgentId2;
  motivo: Motivo;
}
/**
 * This interface was referenced by `ProtocoloSimulador`'s JSON-Schema
 * via the `definition` "PuntoInflexion".
 */
export interface PuntoInflexion {
  descripcion: Descripcion;
  round: Round2;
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
  type?: Type11;
  v?: V6;
}
