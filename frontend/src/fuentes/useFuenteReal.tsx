import { useCallback, useEffect, useMemo, useState } from 'react';
import {
  obtenerEscenarios,
  obtenerSalud,
  obtenerSimulaciones,
  type EscenarioRest,
  type RespuestaSalud,
  type ResumenSimulacionRest,
} from '../api/rest';
import { useSimulacion } from '../estado/ContextoSimulacion';
import type { Comando } from '../protocolo/tipos';
import type { DatosVista } from './tipos';

/** Una marca por ronda en las métricas: varias intervenciones en la misma ronda se superponían. */
export function marcasPorRonda(
  intervenciones: readonly { round: number; intervention_id: string; tipo: string }[],
): { ronda: number; texto: string }[] {
  const porRonda = new Map<number, { round: number; intervention_id: string; tipo: string }[]>();
  for (const i of intervenciones) porRonda.set(i.round, [...(porRonda.get(i.round) ?? []), i]);
  return [...porRonda.entries()]
    .sort(([a], [b]) => a - b)
    .map(([ronda, lista]) => {
      const [unica] = lista;
      if (lista.length === 1 && unica) {
        return {
          ronda,
          texto:
            unica.tipo === 'EVENTO_EXTERNO'
              ? `Evento ${unica.intervention_id}`
              : unica.intervention_id,
        };
      }
      return { ronda, texto: `${lista.length} intervenciones` };
    });
}

const ETIQUETA_CONEXION = {
  conectando: 'Conectando…',
  abierta: 'Conectado',
  reconectando: 'Reconectando…',
  cerrada: 'Sin conexión',
} as const;

/** Datos del backend real: estado por WebSocket (T-011) y datos de apoyo por REST. */
export function useFuenteReal(): DatosVista {
  const { estado, conexion, enviar } = useSimulacion();
  const [salud, setSalud] = useState<RespuestaSalud | null>(null);
  const [saludFallo, setSaludFallo] = useState(false);
  const [escenarios, setEscenarios] = useState<EscenarioRest[]>([]);
  const [simulaciones, setSimulaciones] = useState<ResumenSimulacionRest[]>([]);
  const [descartados, setDescartados] = useState<Set<string>>(new Set());
  const [avisosLocales, setAvisosLocales] = useState<DatosVista['avisos']>([]);

  // Salud y escenarios al conectar (y al reconectar).
  useEffect(() => {
    if (conexion !== 'abierta' && salud !== null) return;
    const control = new AbortController();
    obtenerSalud({ signal: control.signal })
      .then((s) => {
        setSalud(s);
        setSaludFallo(false);
      })
      .catch((e: unknown) => {
        if (!control.signal.aborted) setSaludFallo(e instanceof Error);
      });
    obtenerEscenarios({ signal: control.signal })
      .then(setEscenarios)
      .catch(() => undefined);
    return () => control.abort();
  }, [conexion]); // eslint-disable-line react-hooks/exhaustive-deps

  // Lista de corridas guardadas: al conectar, al empezar y al terminar cada corrida.
  const terminada = estado.informe !== null;
  useEffect(() => {
    const control = new AbortController();
    obtenerSimulaciones({ signal: control.signal })
      .then(setSimulaciones)
      .catch(() => undefined);
    return () => control.abort();
  }, [conexion, estado.runId, terminada]);

  const nodos = useMemo(
    () => Object.values(estado.nodos).sort((a, b) => a.id.localeCompare(b.id)),
    [estado.nodos],
  );

  const avisos = useMemo(() => {
    const desdeErrores = estado.errores.map((e, i) => ({
      id: `error-${i}`,
      texto: `${e.code}: ${e.message}`,
    }));
    return [...desdeErrores, ...avisosLocales].filter((a) => !descartados.has(a.id));
  }, [estado.errores, avisosLocales, descartados]);

  const onEnviar = useCallback(
    (comando: Comando) => {
      if (!enviar(comando)) {
        setAvisosLocales((a) => [
          ...a,
          {
            id: `local-${Date.now()}`,
            texto: `No se pudo enviar ${comando.type}: no hay conexión con el backend.`,
          },
        ]);
      }
    },
    [enviar],
  );

  // Enlace directo a una corrida guardada: ?replay=RUN_ID[&velocidad=N] la reproduce al abrir.
  const [replayPedido, setReplayPedido] = useState(false);
  useEffect(() => {
    if (replayPedido || conexion !== 'abierta' || typeof window === 'undefined') return;
    const params = new URLSearchParams(window.location.search);
    const runId = params.get('replay');
    if (!runId) return;
    const velocidad = Number(params.get('velocidad') ?? '5');
    setReplayPedido(true);
    onEnviar({
      type: 'REPLAY',
      run_id: runId,
      // El backend acepta de 0,25× a 10×: un enlace fuera de rango se ajusta en vez de fallar.
      velocidad: Number.isFinite(velocidad) ? Math.min(10, Math.max(0.25, velocidad)) : 5,
    });
  }, [conexion, replayPedido]); // eslint-disable-line react-hooks/exhaustive-deps

  const volverAEnVivo = useCallback(async () => {
    try {
      const actual = await obtenerSalud();
      if (actual.simulacion_activa) {
        onEnviar({
          type: 'RESUME_FROM_SEQ',
          run_id: actual.simulacion_activa,
          seq: 0,
        });
      } else {
        setAvisosLocales((a) => [
          ...a,
          {
            id: `local-${Date.now()}`,
            texto: 'No hay una simulación en vivo: inicia una desde la consola.',
          },
        ]);
      }
    } catch {
      setSaludFallo(true);
    }
  }, [onEnviar]);

  const enVivo = estado.modo === 'vivo' && !terminada;
  const distintivoModo =
    estado.modo === 'replay'
      ? 'Reproducción'
      : enVivo
        ? 'En vivo'
        : estado.runId
          ? 'Corrida terminada'
          : null;

  return {
    etiquetaConexion: salud
      ? `${ETIQUETA_CONEXION[conexion]} · perfil ${salud.perfil}`
      : ETIQUETA_CONEXION[conexion],
    conexionSana: conexion === 'abierta',
    distintivoModo,
    rondaActual: estado.ronda,
    totalRondas: estado.rondasTotales ?? 0,
    nodos,
    enlaces: estado.enlaces,
    ultimaAccion: estado.feed[estado.feed.length - 1] ?? null,
    rondas: estado.rondas,
    acciones: estado.feed,
    intervenciones: estado.intervenciones,
    eventosMarcados: marcasPorRonda(estado.intervenciones),
    informe: estado.informe,
    controlados: estado.controlados,
    rumores: estado.rumores,
    escenarios,
    modelos: salud?.modelos ?? [],
    maxAgentes: salud?.max_agentes ?? 30,
    enCurso: enVivo,
    pausado: estado.pausado,
    puedeIntervenir: enVivo,
    simulaciones,
    onEnviar,
    controlesGrafo:
      estado.modo === 'replay' ? (
        <button
          type="button"
          onClick={() => void volverAEnVivo()}
          className="cursor-pointer rounded-md border border-[var(--borde-suave)] bg-[var(--bg-superficie)] px-3 py-1 text-xs font-medium"
        >
          Volver a en vivo
        </button>
      ) : undefined,
    avisos,
    onDescartarAviso: (id) => setDescartados((d) => new Set(d).add(id)),
    sinBackend: saludFallo && conexion !== 'abierta',
  };
}
