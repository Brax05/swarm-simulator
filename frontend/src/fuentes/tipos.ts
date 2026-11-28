/**
 * Lo que la vista necesita para dibujarse, venga de la demo o del backend real (T-014).
 * `VistaSimulacion` solo lee esto: no sabe de dónde vienen los datos.
 */
import type { ReactNode } from 'react';
import type {
  EscenarioDisponible,
  SimulacionGuardada,
} from '../componentes/consola/ControlConsole';
import type {
  AccionVista,
  ActualizacionRumorVista,
  EnlaceVista,
  IntervencionVista,
  NodoVista,
  ResumenRonda,
} from '../estado/vista';
import type { Comando, FinalReport } from '../protocolo/tipos';

export interface Aviso {
  id: string;
  texto: string;
}

export interface DatosVista {
  /** Texto y color del indicador de conexión de la barra superior. */
  etiquetaConexion: string;
  conexionSana: boolean;
  /** Distintivo del modo: "En vivo", "Reproducción", "Demo"… o null si no hay nada que mostrar. */
  distintivoModo: string | null;
  rondaActual: number;
  totalRondas: number;

  nodos: NodoVista[];
  enlaces: EnlaceVista[];
  ultimaAccion: AccionVista | null;
  rondas: ResumenRonda[];
  acciones: AccionVista[];
  intervenciones: IntervencionVista[];
  eventosMarcados: { ronda: number; texto: string }[];
  informe: FinalReport | null;
  controlados: Record<string, string>;
  rumores: Record<string, ActualizacionRumorVista[]>;

  escenarios: EscenarioDisponible[];
  modelos: string[];
  maxAgentes: number;
  enCurso: boolean;
  pausado: boolean;
  puedeIntervenir: boolean;
  simulaciones: SimulacionGuardada[];
  onEnviar: (comando: Comando) => void;

  /** Controles extra sobre el grafo (el reproductor de la demo, "Volver a en vivo"…). */
  controlesGrafo?: ReactNode;
  avisos: Aviso[];
  onDescartarAviso: (id: string) => void;
  /** Mensaje destacado cuando no hay backend (con enlace a la demo). */
  sinBackend: boolean;
}
