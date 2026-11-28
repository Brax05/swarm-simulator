import { render } from '@testing-library/react';
import { forwardRef, useImperativeHandle } from 'react';
import { describe, expect, it, vi } from 'vitest';
import { DEMO_MINERA_VALLE } from '../../demo/datos-demo';
import type { Postura } from '../../protocolo/tipos';
import {
  DURACION_HALO_MS,
  alfaHalo,
  estiloPostura,
  etiquetasSinColision,
  etiquetasVisibles,
  radioNodo,
  truncarEtiqueta,
  type CandidataEtiqueta,
  type Rectangulo,
} from './logicaGrafo';
import { NetworkGraph } from './NetworkGraph';

const emitParticleSpy = vi.fn();
const zoomToFitSpy = vi.fn();
let ultimoOnEngineStop: (() => void) | undefined;

vi.mock('react-force-graph-2d', () => ({
  default: forwardRef(function MockForceGraph(
    props: { onEngineStop?: () => void },
    ref,
  ) {
    ultimoOnEngineStop = props.onEngineStop;
    useImperativeHandle(ref, () => ({
      emitParticle: emitParticleSpy,
      zoomToFit: zoomToFitSpy,
      d3Force: () => ({ strength: vi.fn() }),
    }));
    return <div data-testid="force-graph-mock" />;
  }),
}));

describe('logicaGrafo', () => {
  it('devuelve un color y un patrón de borde distintos para cada postura', () => {
    const posturas: Postura[] = ['A_FAVOR', 'EN_CONTRA', 'NEUTRAL', 'ESCEPTICO'];
    const estilos = posturas.map((p) => estiloPostura(p));

    const colores = new Set(estilos.map((e) => e.relleno));
    const patrones = new Set(
      estilos.map((e) => `${e.doble ? 'doble' : 'simple'}:${e.dash.join(',')}`),
    );

    expect(colores.size).toBe(4);
    expect(patrones.size).toBe(4);
  });

  it('calcula radioNodo(0) === 6 y crece con las respuestas recibidas', () => {
    expect(radioNodo(0)).toBe(6);
    expect(radioNodo(1)).toBe(9);
    expect(radioNodo(4)).toBe(12);
    expect(radioNodo(9)).toBeGreaterThan(radioNodo(4));
  });

  it('calcula alfaHalo: 1 recién cambiado, 0 tras 800 ms y 0 si nunca cambió', () => {
    expect(alfaHalo(null, 1000)).toBe(0);
    expect(alfaHalo(1000, 1000)).toBe(1);
    expect(alfaHalo(1000, 1400)).toBeCloseTo(0.5);
    expect(alfaHalo(1000, 1000 + DURACION_HALO_MS)).toBe(0);
    expect(alfaHalo(1000, 1000 + DURACION_HALO_MS + 50)).toBe(0);
  });

  it('muestra etiquetas de los 5 nodos más influyentes más el nodo con hover', () => {
    const nodos = DEMO_MINERA_VALLE.nodosIniciales;
    const sinHover = etiquetasVisibles(nodos, null);
    expect(sinHover.size).toBe(5);
    expect(sinHover.has('a01')).toBe(true);
    expect(sinHover.has('a07')).toBe(true);
    expect(sinHover.has('a06')).toBe(true);
    expect(sinHover.has('a03')).toBe(true);
    expect(sinHover.has('a05')).toBe(true);
    expect(sinHover.has('a11')).toBe(false);

    const conHover = etiquetasVisibles(nodos, 'a11');
    expect(conHover.size).toBe(6);
    expect(conHover.has('a11')).toBe(true);
  });

  it('trunca nombres largos a 22 caracteres con puntos suspensivos', () => {
    expect(truncarEtiqueta('Minera Andalí')).toBe('Minera Andalí');
    const truncada = truncarEtiqueta('Sindicato de Trabajadores Mineros del Sur');
    expect(truncada.length).toBeLessThanOrEqual(22);
    expect(truncada.endsWith('…')).toBe(true);
  });

  it('etiquetasSinColision deja solo la de mayor prioridad cuando dos rectángulos se superponen', () => {
    const candidatas: CandidataEtiqueta[] = [
      { id: 'baja', influencia: 0.5, forzada: false },
      { id: 'alta', influencia: 0.9, forzada: false },
      { id: 'separada', influencia: 0.4, forzada: false },
    ];
    const rects: Record<string, Rectangulo> = {
      alta: { x1: 0, y1: 0, x2: 80, y2: 20 },
      baja: { x1: 30, y1: 5, x2: 110, y2: 25 },
      separada: { x1: 150, y1: 0, x2: 220, y2: 20 },
    };

    const elegidas = etiquetasSinColision(candidatas, (c) => rects[c.id]!);
    expect(elegidas.has('alta')).toBe(true);
    expect(elegidas.has('baja')).toBe(false);
    expect(elegidas.has('separada')).toBe(true);
  });

  it('etiquetasSinColision siempre dibuja el nodo seleccionado o con hover aunque colisione', () => {
    const candidatas: CandidataEtiqueta[] = [
      { id: 'influyente', influencia: 0.95, forzada: false },
      { id: 'seleccionado', influencia: 0.2, forzada: true },
    ];
    const mismoRect: Rectangulo = { x1: 10, y1: 10, x2: 100, y2: 30 };

    const elegidas = etiquetasSinColision(candidatas, () => mismoRect);
    expect(elegidas.has('seleccionado')).toBe(true);
    expect(elegidas.has('influyente')).toBe(false);
  });
});

describe('NetworkGraph', () => {
  it('emite partícula cuando llega una acción RESPONDER sobre un enlace existente', () => {
    emitParticleSpy.mockClear();
    const accionResponder = DEMO_MINERA_VALLE.acciones.find((a) => a.action === 'RESPONDER')!;

    render(
      <NetworkGraph
        nodos={DEMO_MINERA_VALLE.nodosIniciales}
        enlaces={DEMO_MINERA_VALLE.enlaces}
        ultimaAccion={accionResponder}
        seleccionado={null}
        onSeleccionar={() => {}}
      />,
    );

    expect(emitParticleSpy).toHaveBeenCalledTimes(1);
  });

  it('llama a zoomToFit(400, 40) en onEngineStop una vez y no repite en actualizaciones normales', () => {
    zoomToFitSpy.mockClear();
    const accion1 = DEMO_MINERA_VALLE.acciones[0]!;
    const accion2 = DEMO_MINERA_VALLE.acciones[1]!;

    const { rerender } = render(
      <NetworkGraph
        nodos={DEMO_MINERA_VALLE.nodosIniciales}
        enlaces={DEMO_MINERA_VALLE.enlaces}
        ultimaAccion={accion1}
        seleccionado={null}
        onSeleccionar={() => {}}
      />,
    );

    ultimoOnEngineStop?.();
    expect(zoomToFitSpy).toHaveBeenCalledWith(400, 40);
    zoomToFitSpy.mockClear();

    // Actualización normal de acción con los mismos 12 nodos: no vuelve a hacer zoom en onEngineStop.
    rerender(
      <NetworkGraph
        nodos={DEMO_MINERA_VALLE.nodosIniciales}
        enlaces={DEMO_MINERA_VALLE.enlaces}
        ultimaAccion={accion2}
        seleccionado={null}
        onSeleccionar={() => {}}
      />,
    );
    ultimoOnEngineStop?.();
    expect(zoomToFitSpy).not.toHaveBeenCalled();
  });
});
