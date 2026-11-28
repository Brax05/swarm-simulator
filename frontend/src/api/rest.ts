import type { Envoltura } from '../protocolo/tipos';

export interface RespuestaSalud {
  perfil: string;
  modelos: string[];
  max_agentes: number;
  inferencia: Record<string, unknown>;
  simulacion_activa: string | null;
}

export interface EscenarioRest {
  id: string;
  titulo: string;
  texto: string;
}

export interface ResumenSimulacionRest {
  run_id: string;
  creado_en: string;
  estado: string;
  semilla: number;
  eventos: number;
}

async function pedirJson<T>(
  ruta: string,
  init?: RequestInit,
  fetchImpl: typeof fetch = fetch,
): Promise<T> {
  const respuesta = await fetchImpl(ruta, init);
  if (!respuesta.ok) {
    throw new Error(`Error HTTP ${respuesta.status} en ${ruta}`);
  }
  return (await respuesta.json()) as T;
}

export async function obtenerSalud(
  init?: RequestInit,
  fetchImpl: typeof fetch = fetch,
): Promise<RespuestaSalud> {
  return pedirJson<RespuestaSalud>('/api/salud', init, fetchImpl);
}

export async function obtenerEscenarios(
  init?: RequestInit,
  fetchImpl: typeof fetch = fetch,
): Promise<EscenarioRest[]> {
  return pedirJson<EscenarioRest[]>('/api/escenarios', init, fetchImpl);
}

export async function obtenerSimulaciones(
  init?: RequestInit,
  fetchImpl: typeof fetch = fetch,
): Promise<ResumenSimulacionRest[]> {
  return pedirJson<ResumenSimulacionRest[]>('/api/simulaciones', init, fetchImpl);
}

export async function obtenerEventosSimulacion(
  runId: string,
  desde: number = 0,
  init?: RequestInit,
  fetchImpl: typeof fetch = fetch,
): Promise<Envoltura[]> {
  const url = `/api/simulaciones/${encodeURIComponent(runId)}/eventos?desde=${encodeURIComponent(String(desde))}`;
  return pedirJson<Envoltura[]>(url, init, fetchImpl);
}
