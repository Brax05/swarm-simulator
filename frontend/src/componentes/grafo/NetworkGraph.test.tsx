import { render } from '@testing-library/react';
import { forwardRef, useImperativeHandle } from 'react';
import { describe, expect, it, vi } from 'vitest';
import { DEMO_MINERA_VALLE } from '../../demo/datos-demo';
import type { Postura } from '../../protocolo/tipos';
import {
  DURACION_HALO_MS,
  alfaHalo,
  estiloPostura,
  etiquetasVisibles,
  radioNodo,
} from './logicaGrafo';
import { NetworkGraph } from './NetworkGraph';

const emitParticleSpy = vi.fn();

vi.mock('react-force-graph-2d', () => ({
  default: forwardRef(function MockForceGraph(_props, ref) {
    useImperativeHandle(ref, () => ({
      emitParticle: emitParticleSpy,
    }));
    return <div data-testid="force-graph-mock" />;
  }),
}));

describe('logicaGrafo', () => {
  it('devuelve un color y un patrón de borde distintos para cada postura', () => {
    const posturas: Postura[] = ['A_FAVOR', 'EN_CONTRA', 'NEUTRAL', 'ESCEPTICO'];
    const estilos = posturas.map((p) => estiloPostura(p));

    const colores = new Set(estilos.map((e) => e.relleno));
    const patrones = new Set(estilos.map((e) => `${e.doble ? 'doble' : 'simple'}:${e.dash.join(',')}`));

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
    expect(sinHover.has('a01')).toBe(true); // 0.95
    expect(sinHover.has('a07')).toBe(true); // 0.90
    expect(sinHover.has('a06')).toBe(true); // 0.88
    expect(sinHover.has('a03')).toBe(true); // 0.84
    expect(sinHover.has('a05')).toBe(true); // 0.82
    expect(sinHover.has('a11')).toBe(false); // 0.52

    const conHover = etiquetasVisibles(nodos, 'a11');
    expect(conHover.size).toBe(6);
    expect(conHover.has('a11')).toBe(true);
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
});
