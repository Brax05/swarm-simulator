import { useCallback, useEffect, useMemo, useState } from 'react';
import type { AccionVista, EnlaceVista, NodoVista, ResumenRonda } from '../estado/vista';
import { DEMO_MINERA_VALLE, generarDemo, type DatosDemo } from './datos-demo';

export interface EstadoDemo {
  nodos: NodoVista[];
  enlaces: EnlaceVista[];
  acciones: AccionVista[];
  ultimaAccion: AccionVista | null;
  rondas: ResumenRonda[];
  rondaActual: number;
  totalRondas: number;
  reproduciendo: boolean;
  terminado: boolean;
  reproducir: () => void;
  pausar: () => void;
  reiniciar: () => void;
  completar: () => void;
}

const INTERVALO_MS = 600;
const ACCIONES_INICIALES = 3;

function construirEstadoHasta(
  demo: DatosDemo,
  cantidadAcciones: number,
  marcasCambio: ReadonlyMap<string, number>,
): {
  nodos: NodoVista[];
  acciones: AccionVista[];
  ultimaAccion: AccionVista | null;
  rondas: ResumenRonda[];
  rondaActual: number;
} {
  const corte = Math.max(0, Math.min(cantidadAcciones, demo.acciones.length));
  const acciones = demo.acciones.slice(0, corte);
  const nodos = demo.nodosIniciales.map((n) => ({
    ...n,
    respuestasRecibidas: 0,
    ultimoCambio: marcasCambio.get(n.id) ?? null,
  }));
  const porId = new Map(nodos.map((n) => [n.id, n]));

  for (const accion of acciones) {
    const autor = porId.get(accion.agent_id);
    if (autor) {
      autor.postura = accion.new_stance;
      autor.puntaje = accion.score;
    }
    if (accion.action === 'RESPONDER' && accion.target_id) {
      const receptor = porId.get(accion.target_id);
      if (receptor) {
        receptor.respuestasRecibidas += 1;
      }
    }
  }

  const ultimaAccion = acciones.length > 0 ? (acciones[acciones.length - 1] ?? null) : null;
  const rondaActual = ultimaAccion ? ultimaAccion.round : 0;

  const rondas: ResumenRonda[] = [];
  for (const resumen of demo.resumenes) {
    const totalEnRonda = demo.acciones.filter((a) => a.round === resumen.round).length;
    const ejecutadasEnRonda = acciones.filter((a) => a.round === resumen.round).length;
    if (totalEnRonda > 0 && ejecutadasEnRonda === totalEnRonda) {
      rondas.push(resumen);
    }
  }

  return { nodos, acciones, ultimaAccion, rondas, rondaActual };
}

export function leerTamanoDemoDesdeUrl(): number | null {
  if (typeof window === 'undefined') {
    return null;
  }
  const params = new URLSearchParams(window.location.search);
  const valor = params.get('demo');
  if (!valor) {
    return null;
  }
  const n = Number.parseInt(valor, 10);
  if (!Number.isFinite(n) || n < 4) {
    return null;
  }
  return Math.min(n, 60);
}

export function useReproductorDemo(tamanoPersonalizado: number | null = null): EstadoDemo {
  const demo = useMemo<DatosDemo>(
    () => (tamanoPersonalizado !== null ? generarDemo(tamanoPersonalizado) : DEMO_MINERA_VALLE),
    [tamanoPersonalizado],
  );

  const [indice, setIndice] = useState<number>(() =>
    Math.min(ACCIONES_INICIALES, demo.acciones.length),
  );
  const [reproduciendo, setReproduciendo] = useState<boolean>(false);
  const [marcasCambio, setMarcasCambio] = useState<Map<string, number>>(() => new Map());

  const terminado = indice >= demo.acciones.length;

  useEffect(() => {
    if (!reproduciendo || terminado) {
      return;
    }
    const id = window.setInterval(() => {
      setIndice((prev) => {
        const siguiente = prev + 1;
        const accion = demo.acciones[prev];
        if (accion && accion.old_stance !== accion.new_stance) {
          const ahora = performance.now();
          setMarcasCambio((mapaPrev) => {
            const copia = new Map(mapaPrev);
            copia.set(accion.agent_id, ahora);
            return copia;
          });
        }
        if (siguiente >= demo.acciones.length) {
          setReproduciendo(false);
        }
        return Math.min(siguiente, demo.acciones.length);
      });
    }, INTERVALO_MS);

    return () => window.clearInterval(id);
  }, [reproduciendo, terminado, demo]);

  const reproducir = useCallback(() => {
    if (indice >= demo.acciones.length) {
      setMarcasCambio(new Map());
      setIndice(0);
    }
    setReproduciendo(true);
  }, [indice, demo.acciones.length]);

  const pausar = useCallback(() => {
    setReproduciendo(false);
  }, []);

  const reiniciar = useCallback(() => {
    setReproduciendo(false);
    setMarcasCambio(new Map());
    setIndice(0);
  }, []);

  const completar = useCallback(() => {
    setReproduciendo(false);
    setIndice(demo.acciones.length);
  }, [demo.acciones.length]);

  const estado = useMemo(
    () => construirEstadoHasta(demo, indice, marcasCambio),
    [demo, indice, marcasCambio],
  );

  return {
    nodos: estado.nodos,
    enlaces: demo.enlaces,
    acciones: estado.acciones,
    ultimaAccion: estado.ultimaAccion,
    rondas: estado.rondas,
    rondaActual: estado.rondaActual,
    totalRondas: demo.resumenes.length,
    reproduciendo,
    terminado,
    reproducir,
    pausar,
    reiniciar,
    completar,
  };
}
