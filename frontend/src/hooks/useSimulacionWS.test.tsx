/// <reference types="vite/client" />
import { act, renderHook } from '@testing-library/react';
import type { ReactNode } from 'react';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import {
  obtenerEscenarios,
  obtenerEventosSimulacion,
  obtenerSalud,
  obtenerSimulaciones,
} from '../api/rest';
import { ProveedorSimulacion, useSimulacion } from '../estado/ContextoSimulacion';
import { crearEstadoInicial, reducir } from '../estado/simulacion';
import type { Envoltura } from '../protocolo/tipos';
import fixtureMineraRaw from '../pruebas/fixtures/corrida_real_minera.jsonl?raw';
import fixtureRumorRaw from '../pruebas/fixtures/corrida_real_rumor.jsonl?raw';
import { useSimulacionWS } from './useSimulacionWS';

const LINEAS_FIXTURE = fixtureMineraRaw.trim().split('\n');
const ENVOLTURAS_FIXTURE = LINEAS_FIXTURE.map((l) => JSON.parse(l) as Envoltura);
const LINEAS_RUMOR = fixtureRumorRaw.trim().split('\n');

class FakeWebSocket {
  static instancias: FakeWebSocket[] = [];
  readonly url: string;
  readyState = 0; // CONNECTING
  enviados: string[] = [];
  cerradoPorCliente = false;

  onopen: ((ev: Event) => void) | null = null;
  onmessage: ((ev: MessageEvent) => void) | null = null;
  onerror: ((ev: Event) => void) | null = null;
  onclose: ((ev: CloseEvent) => void) | null = null;

  constructor(url: string) {
    this.url = url;
    FakeWebSocket.instancias.push(this);
  }

  send(data: string): void {
    this.enviados.push(data);
  }

  close(): void {
    this.cerradoPorCliente = true;
    this.readyState = 3;
  }

  abrir(): void {
    this.readyState = 1; // OPEN
    this.onopen?.(new Event('open'));
  }

  recibirTexto(texto: string): void {
    this.onmessage?.(new MessageEvent('message', { data: texto }));
  }

  cerrarDesdeServidor(): void {
    this.readyState = 3; // CLOSED
    this.onclose?.(new CloseEvent('close'));
  }
}

describe('Hook useSimulacionWS, contexto y cliente REST', () => {
  beforeEach(() => {
    FakeWebSocket.instancias = [];
    vi.useFakeTimers();
    vi.spyOn(globalThis, 'fetch').mockRejectedValue(new Error('sin backend en test'));
  });

  afterEach(() => {
    vi.restoreAllMocks();
    vi.useRealTimers();
  });

  it('8. reconecta con backoff (0,5 s y 1 s), envía RESUME_FROM_SEQ(50) y converge al estado de la fixture completa', () => {
    vi.spyOn(performance, 'now').mockReturnValue(4000);

    const { result } = renderHook(() =>
      useSimulacionWS({
        url: 'ws://test/ws',
        crearSocket: (u) => new FakeWebSocket(u) as unknown as WebSocket,
      }),
    );

    expect(FakeWebSocket.instancias).toHaveLength(1);
    const ws1 = FakeWebSocket.instancias[0]!;

    act(() => {
      ws1.abrir();
      for (const linea of LINEAS_FIXTURE.slice(0, 50)) {
        ws1.recibirTexto(linea);
      }
      ws1.cerrarDesdeServidor();
    });

    expect(result.current.conexion).toBe('reconectando');
    expect(result.current.estado.ultimoSeq).toBe(50);

    act(() => {
      vi.advanceTimersByTime(499);
    });
    expect(FakeWebSocket.instancias).toHaveLength(1);

    act(() => {
      vi.advanceTimersByTime(1);
    });
    expect(FakeWebSocket.instancias).toHaveLength(2);

    const ws2 = FakeWebSocket.instancias[1]!;
    act(() => {
      ws2.cerrarDesdeServidor();
    });

    act(() => {
      vi.advanceTimersByTime(999);
    });
    expect(FakeWebSocket.instancias).toHaveLength(2);

    act(() => {
      vi.advanceTimersByTime(1);
    });
    expect(FakeWebSocket.instancias).toHaveLength(3);

    const ws3 = FakeWebSocket.instancias[2]!;
    act(() => {
      ws3.abrir();
    });

    expect(result.current.conexion).toBe('abierta');
    expect(ws3.enviados).toHaveLength(1);
    expect(JSON.parse(ws3.enviados[0]!)).toEqual({
      type: 'RESUME_FROM_SEQ',
      run_id: ENVOLTURAS_FIXTURE[0]!.run_id,
      seq: 50,
    });

    act(() => {
      for (const linea of LINEAS_FIXTURE.slice(44)) {
        ws3.recibirTexto(linea);
      }
    });

    let esperado = crearEstadoInicial();
    for (const env of ENVOLTURAS_FIXTURE) {
      esperado = reducir(esperado, { tipo: 'ENVOLTURA', envoltura: env, ahora: 4000 });
    }

    expect(result.current.estado).toEqual(esperado);

    // Tras haber recibido FINAL_REPORT (modo === 'inactivo'), si el socket se reconecta NO pide RESUME_FROM_SEQ
    act(() => {
      ws3.cerrarDesdeServidor();
      vi.advanceTimersByTime(500);
    });
    const ws4 = FakeWebSocket.instancias[3]!;
    act(() => {
      ws4.abrir();
    });
    expect(ws4.enviados).toHaveLength(0);
  });

  it('regresión M9B: una corrida con INTERVENTION_APPLIED y RUMOR_UPDATE no dispara ningún RESUME_FROM_SEQ', () => {
    const { result } = renderHook(() =>
      useSimulacionWS({
        url: 'ws://test/ws',
        crearSocket: (u) => new FakeWebSocket(u) as unknown as WebSocket,
      }),
    );

    const ws = FakeWebSocket.instancias[0]!;
    act(() => {
      ws.abrir();
      for (const linea of LINEAS_RUMOR) {
        ws.recibirTexto(linea);
      }
    });

    expect(ws.enviados).toEqual([]);
    expect(result.current.estado.ultimoSeq).toBe(74);
    expect(result.current.estado.huecoDesde).toBeNull();
    expect(result.current.estado.intervenciones).toHaveLength(3);
    expect(result.current.estado.rumores['r1']).toHaveLength(4);
  });

  it('9. al desmontar cancela temporizadores y no crea sockets nuevos', () => {
    const { unmount } = renderHook(() =>
      useSimulacionWS({
        url: 'ws://test/ws',
        crearSocket: (u) => new FakeWebSocket(u) as unknown as WebSocket,
      }),
    );

    const ws1 = FakeWebSocket.instancias[0]!;
    act(() => {
      ws1.cerrarDesdeServidor();
    });
    expect(vi.getTimerCount()).toBe(1);

    unmount();
    expect(vi.getTimerCount()).toBe(0);

    act(() => {
      vi.advanceTimersByTime(10_000);
    });
    expect(FakeWebSocket.instancias).toHaveLength(1);
  });

  it('10. ignora mensajes inválidos (no JSON o desconocidos) sin cambiar el estado ni lanzar error', () => {
    const warnSpy = vi.spyOn(console, 'warn').mockImplementation(() => {});

    const { result } = renderHook(() =>
      useSimulacionWS({
        url: 'ws://test/ws',
        crearSocket: (u) => new FakeWebSocket(u) as unknown as WebSocket,
      }),
    );

    const ws = FakeWebSocket.instancias[0]!;
    act(() => {
      ws.abrir();
    });
    const estadoAntes = result.current.estado;

    act(() => {
      ws.recibirTexto('esto no es JSON {{{');
      ws.recibirTexto('12345');
      ws.recibirTexto('{"foo":"bar"}');
    });

    expect(result.current.estado).toBe(estadoAntes);
    expect(warnSpy).toHaveBeenCalledTimes(3);
  });

  it('11. consulta /api/salud y se une con RESUME_FROM_SEQ(seq: 0) si hay simulacion_activa', async () => {
    vi.spyOn(globalThis, 'fetch').mockResolvedValue({
      ok: true,
      status: 200,
      json: async () => ({
        perfil: 'laptop-6gb',
        modelos: ['qwen2.5:7b'],
        max_agentes: 30,
        inferencia: {},
        simulacion_activa: '2026-11-28T16-00-00_abcd',
      }),
    } as Response);

    const wrapper = ({ children }: { children: ReactNode }) => (
      <ProveedorSimulacion
        url="ws://test/ws"
        crearSocket={(u) => new FakeWebSocket(u) as unknown as WebSocket}
      >
        {children}
      </ProveedorSimulacion>
    );

    const { result } = renderHook(() => useSimulacion(), { wrapper });
    const ws = FakeWebSocket.instancias[0]!;

    await act(async () => {
      ws.abrir();
      await Promise.resolve();
      await Promise.resolve();
    });

    expect(ws.enviados).toHaveLength(1);
    expect(JSON.parse(ws3OrWs(ws))).toEqual({
      type: 'RESUME_FROM_SEQ',
      run_id: '2026-11-28T16-00-00_abcd',
      seq: 0,
    });
    expect(result.current.estado.modo).toBe('vivo');
    expect(result.current.estado.runId).toBe('2026-11-28T16-00-00_abcd');
  });

  it('cliente REST tipado invoca los 4 endpoints correctamente y propaga errores HTTP', async () => {
    const mockFetch = vi.fn(async () => {
      return { ok: true, status: 200, json: async () => [] } as Response;
    }) as unknown as typeof fetch;

    await obtenerEscenarios(undefined, mockFetch);
    await obtenerSimulaciones(undefined, mockFetch);
    await obtenerEventosSimulacion('run_1', 10, undefined, mockFetch);

    expect(mockFetch).toHaveBeenCalledWith('/api/escenarios', undefined);
    expect(mockFetch).toHaveBeenCalledWith('/api/simulaciones', undefined);
    expect(mockFetch).toHaveBeenCalledWith('/api/simulaciones/run_1/eventos?desde=10', undefined);

    const mockFallo = vi.fn(async () => ({
      ok: false,
      status: 503,
      json: async () => ({}),
    })) as unknown as typeof fetch;
    await expect(obtenerSalud(undefined, mockFallo)).rejects.toThrow('Error HTTP 503');
  });
});

function ws3OrWs(ws: FakeWebSocket): string {
  return ws.enviados[0]!;
}
