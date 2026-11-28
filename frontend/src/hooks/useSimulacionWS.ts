import { useCallback, useEffect, useReducer, useRef, useState } from 'react';
import { obtenerSalud } from '../api/rest';
import {
  crearEstadoInicial,
  reducir,
  type Accion,
  type EstadoSimulacion,
} from '../estado/simulacion';
import type { Comando, Control, Envoltura } from '../protocolo/tipos';

export type EstadoConexionWS = 'conectando' | 'abierta' | 'reconectando' | 'cerrada';

export interface OpcionesUseSimulacionWS {
  url?: string;
  crearSocket?: (url: string) => WebSocket;
}

export interface ResultadoUseSimulacionWS {
  estado: EstadoSimulacion;
  conexion: EstadoConexionWS;
  enviar: (comando: Comando) => boolean;
}

const BACKOFF_INICIAL_MS = 500;
const BACKOFF_MAX_MS = 8000;
const WS_OPEN = 1;

function urlPorDefecto(): string {
  if (typeof window === 'undefined') {
    return 'ws://localhost:8000/ws';
  }
  const protocolo = window.location.protocol === 'https:' ? 'wss:' : 'ws:';
  return `${protocolo}//${window.location.host}/ws`;
}

function esObjeto(valor: unknown): valor is Record<string, unknown> {
  return typeof valor === 'object' && valor !== null && !Array.isArray(valor);
}

export function useSimulacionWS(opciones?: OpcionesUseSimulacionWS): ResultadoUseSimulacionWS {
  const url = opciones?.url ?? urlPorDefecto();
  const crearSocketRef = useRef<(u: string) => WebSocket>(
    opciones?.crearSocket ?? ((u: string) => new WebSocket(u)),
  );
  crearSocketRef.current = opciones?.crearSocket ?? ((u: string) => new WebSocket(u));

  const [estado, dispatchBase] = useReducer(reducir, undefined, () => crearEstadoInicial());
  const estadoRef = useRef<EstadoSimulacion>(estado);
  const [conexion, setConexion] = useState<EstadoConexionWS>('conectando');

  const socketRef = useRef<WebSocket | null>(null);
  const timerReconexionRef = useRef<ReturnType<typeof setTimeout> | null>(null);
  const intentoRef = useRef<number>(0);
  const desmontadoRef = useRef<boolean>(false);
  const corridaActivaPendienteRef = useRef<string | null>(null);

  const despachar = useCallback((accion: Accion) => {
    estadoRef.current = reducir(estadoRef.current, accion);
    dispatchBase(accion);
  }, []);

  const enviarInterno = useCallback(
    (comando: Comando): boolean => {
      const ws = socketRef.current;
      if (!ws || ws.readyState !== WS_OPEN) {
        return false;
      }
      ws.send(JSON.stringify(comando));
      despachar({ tipo: 'COMANDO_ENVIADO', comando });
      return true;
    },
    [despachar],
  );

  // Unirse a una corrida activa al abrir la página consultando GET /api/salud.
  useEffect(() => {
    if (typeof fetch !== 'function') {
      return;
    }
    const abortController = new AbortController();

    obtenerSalud({ signal: abortController.signal })
      .then((salud) => {
        if (desmontadoRef.current || !salud.simulacion_activa) {
          return;
        }
        const actual = estadoRef.current;
        if (actual.runId !== null || actual.modo !== 'inactivo') {
          return;
        }
        const comandoUnirse: Comando = {
          type: 'RESUME_FROM_SEQ',
          run_id: salud.simulacion_activa,
          seq: 0,
        };
        if (!enviarInterno(comandoUnirse)) {
          corridaActivaPendienteRef.current = salud.simulacion_activa;
        }
      })
      .catch(() => {
        // En pruebas sin servidor HTTP o si /api/salud aún no responde, se ignora sin error.
      });

    return () => {
      abortController.abort();
    };
  }, [enviarInterno]);

  // Conexión WebSocket y reconexión con backoff exponencial (0.5s -> 1s -> 2s -> 4s -> 8s).
  useEffect(() => {
    desmontadoRef.current = false;

    const conectar = (esReintento: boolean) => {
      if (desmontadoRef.current) {
        return;
      }
      setConexion(esReintento ? 'reconectando' : 'conectando');

      const ws = crearSocketRef.current(url);
      socketRef.current = ws;

      ws.onopen = () => {
        if (desmontadoRef.current || socketRef.current !== ws) {
          return;
        }
        intentoRef.current = 0;
        setConexion('abierta');

        const actual = estadoRef.current;
        if (actual.runId !== null && actual.modo === 'vivo') {
          enviarInterno({
            type: 'RESUME_FROM_SEQ',
            run_id: actual.runId,
            seq: actual.ultimoSeq,
          });
        } else if (corridaActivaPendienteRef.current !== null && actual.runId === null) {
          const runIdActivo = corridaActivaPendienteRef.current;
          corridaActivaPendienteRef.current = null;
          enviarInterno({
            type: 'RESUME_FROM_SEQ',
            run_id: runIdActivo,
            seq: 0,
          });
        }
      };

      ws.onmessage = (evento: MessageEvent) => {
        if (desmontadoRef.current || socketRef.current !== ws) {
          return;
        }
        let datos: unknown;
        try {
          datos = JSON.parse(String(evento.data));
        } catch {
          console.warn('Mensaje WebSocket inválido (no es JSON):', evento.data);
          return;
        }

        if (!esObjeto(datos)) {
          console.warn('Mensaje WebSocket inválido (no es un objeto):', evento.data);
          return;
        }

        if (typeof datos['seq'] === 'number') {
          const ahora = typeof performance !== 'undefined' ? performance.now() : Date.now();
          despachar({
            tipo: 'ENVOLTURA',
            envoltura: datos as unknown as Envoltura,
            ahora,
          });
          const trasAplicar = estadoRef.current;
          if (trasAplicar.huecoDesde !== null && trasAplicar.runId !== null) {
            enviarInterno({
              type: 'RESUME_FROM_SEQ',
              run_id: trasAplicar.runId,
              seq: trasAplicar.huecoDesde,
            });
          }
          return;
        }

        if (datos['type'] === 'REPLAY_STATUS' || datos['type'] === 'COMMAND_ERROR') {
          despachar({
            tipo: 'CONTROL',
            mensaje: datos as unknown as Control,
          });
          return;
        }

        console.warn('Mensaje WebSocket desconocido:', datos);
      };

      ws.onerror = () => {
        // El cierre posterior dispara onclose, donde se gestiona el backoff de reconexión.
      };

      ws.onclose = () => {
        if (desmontadoRef.current || socketRef.current !== ws) {
          return;
        }
        socketRef.current = null;
        setConexion('reconectando');
        const demora = Math.min(BACKOFF_MAX_MS, BACKOFF_INICIAL_MS * 2 ** intentoRef.current);
        intentoRef.current += 1;
        timerReconexionRef.current = setTimeout(() => {
          timerReconexionRef.current = null;
          conectar(true);
        }, demora);
      };
    };

    conectar(false);

    return () => {
      desmontadoRef.current = true;
      if (timerReconexionRef.current !== null) {
        clearTimeout(timerReconexionRef.current);
        timerReconexionRef.current = null;
      }
      const ws = socketRef.current;
      socketRef.current = null;
      if (ws) {
        ws.onopen = null;
        ws.onmessage = null;
        ws.onerror = null;
        ws.onclose = null;
        ws.close();
      }
      setConexion('cerrada');
    };
  }, [url, despachar, enviarInterno]);

  return {
    estado,
    conexion,
    enviar: enviarInterno,
  };
}
