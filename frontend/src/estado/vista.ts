/**
 * Tipos de vista: lo que los componentes de visualización reciben como props.
 *
 * Los arma el estado de la simulación (M12, Claude) a partir de los eventos del protocolo.
 * Los componentes (M13) solo los leen; nunca hablan con el WebSocket.
 */
import type { AgentAction, EnlaceInit, NodoInit, RoundSummary } from "../protocolo/tipos";

/** Nodo del grafo con lo acumulado durante la simulación. */
export interface NodoVista extends NodoInit {
  /** Cantidad de RESPONDER recibidos; define el radio del nodo. */
  respuestasRecibidas: number;
  /** `performance.now()` del último cambio de postura (para el halo), o null si nunca cambió. */
  ultimoCambio: number | null;
}

export type EnlaceVista = EnlaceInit;

/** Acción del feed, con el nombre del autor y del destinatario ya resueltos. */
export interface AccionVista extends AgentAction {
  seq: number;
  nombreAutor: string;
  rolAutor: string;
  nombreObjetivo: string | null;
}

export type ResumenRonda = RoundSummary;
