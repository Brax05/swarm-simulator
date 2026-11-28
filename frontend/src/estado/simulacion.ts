import type {
  Comando,
  Control,
  Envoltura,
  ErrorPayload,
  FinalReport,
  Postura,
} from '../protocolo/tipos';
import type {
  AccionVista,
  ActualizacionRumorVista,
  EnlaceVista,
  IntervencionVista,
  NodoVista,
  ResumenRonda,
} from './vista';

export const TOPE_FEED = 500;

export interface EstadoSimulacion {
  runId: string | null;
  modo: 'inactivo' | 'vivo' | 'replay';
  ultimoSeq: number;
  huecoDesde: number | null;
  ronda: number;
  rondasTotales: number | null;
  nodos: Record<string, NodoVista>;
  enlaces: EnlaceVista[];
  feed: AccionVista[];
  rondas: ResumenRonda[];
  informe: FinalReport | null;
  errores: ErrorPayload[];
  pausado: boolean;
  advertencias: string[];
  intervenciones: IntervencionVista[];
  rumores: Record<string, ActualizacionRumorVista[]>;
  controlados: Record<string, string>;
}

export type Accion =
  | { tipo: 'ENVOLTURA'; envoltura: Envoltura; ahora: number }
  | { tipo: 'CONTROL'; mensaje: Control }
  | { tipo: 'COMANDO_ENVIADO'; comando: Comando }
  | { tipo: 'REINICIAR' };

export function crearEstadoInicial(parcial: Partial<EstadoSimulacion> = {}): EstadoSimulacion {
  return {
    runId: null,
    modo: 'inactivo',
    ultimoSeq: 0,
    huecoDesde: null,
    ronda: 0,
    rondasTotales: null,
    nodos: {},
    enlaces: [],
    feed: [],
    rondas: [],
    informe: null,
    errores: [],
    pausado: false,
    advertencias: [],
    intervenciones: [],
    rumores: {},
    controlados: {},
    ...parcial,
  };
}

function assertNever(
  _nunca: never,
  base: EstadoSimulacion,
  seq: number,
): EstadoSimulacion {
  return {
    ...base,
    ultimoSeq: seq,
    huecoDesde: null,
  };
}

function aplicarEnvolturaSecuencial(
  base: EstadoSimulacion,
  envoltura: Envoltura,
  ahora: number,
): EstadoSimulacion {
  const tipo = envoltura.type;
  if (!tipo) {
    return {
      ...base,
      ultimoSeq: envoltura.seq,
      huecoDesde: null,
    };
  }

  switch (tipo) {
    case 'SIMULATION_INIT': {
      const payload = envoltura.payload;
      const nodos: Record<string, NodoVista> = {};
      for (const n of payload.nodes) {
        nodos[n.id] = {
          ...structuredClone(n),
          respuestasRecibidas: 0,
          ultimoCambio: null,
        };
      }
      const enlaces: EnlaceVista[] = payload.links.map((l) => structuredClone(l));
      return {
        ...base,
        runId: envoltura.run_id,
        modo: base.modo === 'inactivo' ? 'vivo' : base.modo,
        ultimoSeq: envoltura.seq,
        huecoDesde: null,
        ronda: 0,
        rondasTotales: payload.rondas,
        nodos,
        enlaces,
        feed: [],
        rondas: [],
        informe: null,
        pausado: false,
        advertencias: payload.advertencias ? [...payload.advertencias] : [],
        intervenciones: [],
        rumores: {},
        controlados: {},
      };
    }

    case 'AGENT_ACTION': {
      const p = structuredClone(envoltura.payload);
      const autorPrev = base.nodos[p.agent_id];
      const nombreAutor = autorPrev ? autorPrev.nombre : p.agent_id;
      const rolAutor = autorPrev ? autorPrev.rol : '';
      const nombreObjetivo = p.target_id
        ? (base.nodos[p.target_id]?.nombre ?? p.target_id)
        : null;

      const accionVista: AccionVista = {
        ...p,
        seq: envoltura.seq,
        nombreAutor,
        rolAutor,
        nombreObjetivo,
      };

      const nuevosNodos: Record<string, NodoVista> = { ...base.nodos };
      if (autorPrev) {
        const cambio = autorPrev.postura !== p.new_stance;
        nuevosNodos[p.agent_id] = {
          ...autorPrev,
          postura: p.new_stance,
          puntaje: p.score,
          ultimoCambio: cambio ? ahora : autorPrev.ultimoCambio,
        };
      }

      if (p.action === 'RESPONDER' && p.target_id) {
        const dest = nuevosNodos[p.target_id];
        if (dest) {
          nuevosNodos[p.target_id] = {
            ...dest,
            respuestasRecibidas: dest.respuestasRecibidas + 1,
          };
        }
      }

      let nuevosControlados = base.controlados;
      if (p.controlado) {
        if (base.controlados[p.agent_id] !== p.controlado) {
          nuevosControlados = { ...base.controlados, [p.agent_id]: p.controlado };
        }
      } else if (p.agent_id in base.controlados) {
        nuevosControlados = { ...base.controlados };
        delete nuevosControlados[p.agent_id];
      }

      const nuevoFeed = [...base.feed, accionVista];
      const feedAcotado =
        nuevoFeed.length > TOPE_FEED ? nuevoFeed.slice(nuevoFeed.length - TOPE_FEED) : nuevoFeed;

      return {
        ...base,
        ultimoSeq: envoltura.seq,
        huecoDesde: null,
        // La ronda en curso, no la última cerrada: así "Ronda 3" significa que la 3 está
        // corriendo, y un evento inyectado entonces rige desde la 4.
        ronda: Math.max(base.ronda, p.round),
        nodos: nuevosNodos,
        feed: feedAcotado,
        controlados: nuevosControlados,
      };
    }

    case 'ROUND_SUMMARY': {
      const resumen: ResumenRonda = structuredClone(envoltura.payload);
      return {
        ...base,
        ultimoSeq: envoltura.seq,
        huecoDesde: null,
        ronda: Math.max(base.ronda, resumen.round),
        rondas: [...base.rondas, resumen],
      };
    }

    case 'FINAL_REPORT': {
      return {
        ...base,
        modo: base.modo === 'vivo' ? 'inactivo' : base.modo,
        ultimoSeq: envoltura.seq,
        huecoDesde: null,
        informe: structuredClone(envoltura.payload),
      };
    }

    case 'ERROR': {
      return {
        ...base,
        ultimoSeq: envoltura.seq,
        huecoDesde: null,
        errores: [...base.errores, structuredClone(envoltura.payload)],
      };
    }

    case 'INTERVENTION_APPLIED': {
      const intervencion: IntervencionVista = structuredClone(envoltura.payload);
      return {
        ...base,
        ultimoSeq: envoltura.seq,
        huecoDesde: null,
        intervenciones: [...base.intervenciones, intervencion],
      };
    }

    case 'RUMOR_UPDATE': {
      const actualizacion: ActualizacionRumorVista = structuredClone(envoltura.payload);
      const previas = base.rumores[actualizacion.rumor_id] ?? [];
      const actualizadas = [...previas, actualizacion].sort((a, b) => a.round - b.round);
      return {
        ...base,
        ultimoSeq: envoltura.seq,
        huecoDesde: null,
        rumores: {
          ...base.rumores,
          [actualizacion.rumor_id]: actualizadas,
        },
      };
    }

    default:
      return assertNever(tipo, base, envoltura.seq);
  }
}

export function reducir(estado: EstadoSimulacion, accion: Accion): EstadoSimulacion {
  switch (accion.tipo) {
    case 'REINICIAR':
      return crearEstadoInicial();

    case 'COMANDO_ENVIADO': {
      const cmd = accion.comando;
      if (cmd.type === 'PAUSE_RESUME') {
        return { ...estado, pausado: cmd.pausar };
      }
      if (cmd.type === 'START_SIMULATION') {
        return { ...estado, modo: 'vivo', pausado: false };
      }
      if (cmd.type === 'RESUME_FROM_SEQ') {
        const mismoONuevo = estado.runId === null || estado.runId === cmd.run_id;
        if (!mismoONuevo) {
          return estado;
        }
        return {
          ...estado,
          runId: cmd.run_id,
          modo: estado.modo === 'replay' ? 'replay' : 'vivo',
          huecoDesde: null,
        };
      }
      return estado;
    }

    case 'CONTROL': {
      const msg = accion.mensaje;
      if (msg.type === 'REPLAY_STATUS') {
        if (msg.payload.estado === 'iniciado') {
          return crearEstadoInicial({
            runId: msg.payload.run_id,
            modo: 'replay',
          });
        }
        return {
          ...estado,
          modo: 'inactivo',
        };
      }
      if (msg.type === 'COMMAND_ERROR') {
        return {
          ...estado,
          errores: [...estado.errores, structuredClone(msg.payload)],
        };
      }
      return estado;
    }

    case 'ENVOLTURA': {
      const { envoltura, ahora } = accion;

      // Si pertenece a otro run_id distinto al activo (por ejemplo, corrida gemela):
      if (estado.runId !== null && envoltura.run_id !== estado.runId) {
        if (envoltura.seq === 1 && envoltura.type === 'SIMULATION_INIT') {
          const limpio = crearEstadoInicial({
            runId: envoltura.run_id,
            modo: estado.modo === 'replay' ? 'replay' : 'vivo',
          });
          return aplicarEnvolturaSecuencial(limpio, envoltura, ahora);
        }
        return estado;
      }

      const base =
        estado.runId === null
          ? {
              ...estado,
              runId: envoltura.run_id,
              modo: estado.modo === 'inactivo' ? ('vivo' as const) : estado.modo,
            }
          : estado;

      if (envoltura.seq <= base.ultimoSeq) {
        return estado;
      }

      if (envoltura.seq > base.ultimoSeq + 1) {
        return {
          ...base,
          huecoDesde: base.ultimoSeq,
        };
      }

      return aplicarEnvolturaSecuencial(base, envoltura, ahora);
    }
  }
}

export function accionesDeRonda(estado: EstadoSimulacion, ronda: number): AccionVista[] {
  return estado.feed.filter((a) => a.round === ronda);
}

export function distribucionActual(estado: EstadoSimulacion): Record<Postura, number> | null {
  const ultimaRonda =
    estado.rondas.length > 0 ? estado.rondas[estado.rondas.length - 1] : undefined;
  if (ultimaRonda) {
    return {
      A_FAVOR: ultimaRonda.distribucion['A_FAVOR'] ?? 0,
      EN_CONTRA: ultimaRonda.distribucion['EN_CONTRA'] ?? 0,
      NEUTRAL: ultimaRonda.distribucion['NEUTRAL'] ?? 0,
      ESCEPTICO: ultimaRonda.distribucion['ESCEPTICO'] ?? 0,
    };
  }

  const listaNodos = Object.values(estado.nodos);
  if (listaNodos.length === 0) {
    return null;
  }

  const conteo: Record<Postura, number> = {
    A_FAVOR: 0,
    EN_CONTRA: 0,
    NEUTRAL: 0,
    ESCEPTICO: 0,
  };
  for (const n of listaNodos) {
    conteo[n.postura] += 1;
  }
  const total = listaNodos.length;
  return {
    A_FAVOR: conteo.A_FAVOR / total,
    EN_CONTRA: conteo.EN_CONTRA / total,
    NEUTRAL: conteo.NEUTRAL / total,
    ESCEPTICO: conteo.ESCEPTICO / total,
  };
}
