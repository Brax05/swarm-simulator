import { describe, expect, it } from 'vitest';
import { DEMO_MINERA_VALLE, generarDemo, type DatosDemo } from './datos-demo';

function verificarInvariantesDemo(demo: DatosDemo) {
  const ids = new Set(demo.nodosIniciales.map((n) => n.id));
  const paresEnlace = new Set<string>();
  for (const e of demo.enlaces) {
    expect(ids.has(e.origen)).toBe(true);
    expect(ids.has(e.destino)).toBe(true);
    paresEnlace.add(`${e.origen}->${e.destino}`);
    paresEnlace.add(`${e.destino}->${e.origen}`);
  }

  for (const r of demo.resumenes) {
    const suma = Object.values(r.distribucion).reduce((acc, v) => acc + v, 0);
    expect(suma).toBeCloseTo(1.0, 6);
  }

  for (const a of demo.acciones) {
    expect(ids.has(a.agent_id)).toBe(true);
    if (a.target_id !== null && a.target_id !== undefined) {
      expect(ids.has(a.target_id)).toBe(true);
    }
    if (a.action === 'RESPONDER') {
      expect(a.target_id).toBeTruthy();
      expect(paresEnlace.has(`${a.agent_id}->${a.target_id}`)).toBe(true);
    }
  }
}

function esConexo(demo: DatosDemo): boolean {
  const ady = new Map<string, string[]>();
  for (const n of demo.nodosIniciales) {
    ady.set(n.id, []);
  }
  for (const e of demo.enlaces) {
    ady.get(e.origen)?.push(e.destino);
    ady.get(e.destino)?.push(e.origen);
  }
  const inicio = demo.nodosIniciales[0]?.id;
  if (!inicio) {
    return false;
  }
  const visitados = new Set<string>([inicio]);
  const cola = [inicio];
  while (cola.length > 0) {
    const actual = cola.shift()!;
    for (const vecino of ady.get(actual) ?? []) {
      if (!visitados.has(vecino)) {
        visitados.add(vecino);
        cola.push(vecino);
      }
    }
  }
  return visitados.size === demo.nodosIniciales.length;
}

describe('datos-demo', () => {
  it('DEMO_MINERA_VALLE cumple todas las invariantes de coherencia', () => {
    expect(DEMO_MINERA_VALLE.nodosIniciales).toHaveLength(12);
    expect(DEMO_MINERA_VALLE.resumenes).toHaveLength(3);
    expect(DEMO_MINERA_VALLE.acciones.length).toBeGreaterThanOrEqual(25);
    verificarInvariantesDemo(DEMO_MINERA_VALLE);
    expect(esConexo(DEMO_MINERA_VALLE)).toBe(true);
  });

  it('generarDemo(30) produce 30 nodos, grafo conexo e invariantes válidas', () => {
    const demo30 = generarDemo(30);
    expect(demo30.nodosIniciales).toHaveLength(30);
    expect(esConexo(demo30)).toBe(true);
    verificarInvariantesDemo(demo30);
  });
});
