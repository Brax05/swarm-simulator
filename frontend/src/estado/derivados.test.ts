import { describe, expect, it } from 'vitest';
import fixtureRumorRaw from '../pruebas/fixtures/corrida_real_rumor.jsonl?raw';
import type { Envoltura } from '../protocolo/tipos';
import {
  FORMULARIO_VACIO,
  adopcionPorRonda,
  aristasCascada,
  construirIntervencion,
  estadosRumorPorAgente,
  marcaControl,
  mezclarFeed,
  siguienteIdRumor,
  type FormularioIntervencion,
} from './derivados';
import { crearEstadoInicial, reducir, type EstadoSimulacion } from './simulacion';
import type { AccionVista, IntervencionVista } from './vista';

function estadoDeFixture(): EstadoSimulacion {
  const envolturas = fixtureRumorRaw
    .split('\n')
    .filter((l) => l.trim())
    .map((l) => JSON.parse(l) as Envoltura);
  return envolturas.reduce(
    (estado, envoltura) => reducir(estado, { tipo: 'ENVOLTURA', envoltura, ahora: 0 }),
    crearEstadoInicial(),
  );
}

describe('rumores derivados de la corrida real', () => {
  const estado = estadoDeFixture();
  const actualizaciones = estado.rumores.r1 ?? [];
  const titere = Object.keys(estado.controlados)[0] ?? 'a01';

  it('el títere queda como DIFUSOR y los destinos de la cascada como creyentes', () => {
    const final = estadosRumorPorAgente(actualizaciones, 99);
    expect(final[titere]).toBe('DIFUSOR');
    for (const arista of aristasCascada(actualizaciones, 99)) {
      expect(['CREYENTE', 'DIFUSOR', 'DUDOSO', 'RECHAZA']).toContain(final[arista.destino]);
      expect(arista.origen).not.toBe(arista.destino);
    }
  });

  it('las aristas se acumulan por ronda', () => {
    const primera = Math.min(...actualizaciones.map((u) => u.round));
    expect(aristasCascada(actualizaciones, primera - 1)).toEqual([]);
    const todas = aristasCascada(actualizaciones, 99);
    expect(todas.length).toBe(
      actualizaciones.reduce((suma, u) => suma + (u.aristas_nuevas?.length ?? 0), 0),
    );
    expect(todas.map((a) => a.ronda)).toEqual([...todas.map((a) => a.ronda)].sort((a, b) => a - b));
  });

  it('los conteos por ronda son los de cada RUMOR_UPDATE', () => {
    const puntos = adopcionPorRonda(actualizaciones);
    expect(puntos.map((p) => p.ronda)).toEqual(actualizaciones.map((u) => u.round));
    for (const [i, p] of puntos.entries()) {
      const u = actualizaciones[i];
      expect(p.conteos).toEqual(expect.objectContaining(u?.estados ?? {}));
      const total = Object.values(p.conteos).reduce((a, b) => a + b, 0);
      expect(p.adopcion).toBeCloseTo((p.conteos.CREYENTE + p.conteos.DIFUSOR) / total);
    }
  });
});

describe('feed con intervenciones', () => {
  const accion = (seq: number, round: number) => ({ seq, round }) as AccionVista;
  const intervencion = (id: string, round: number) =>
    ({
      intervention_id: id,
      round,
      tipo: 'IMPLANTE',
      origen: 'en_vivo',
      detalle: '',
    }) as IntervencionVista;

  it('cada intervención va antes de la primera acción de su ronda', () => {
    const feed = mezclarFeed(
      [accion(2, 1), accion(3, 2), accion(4, 2), accion(5, 3)],
      [intervencion('i2', 3), intervencion('i1', 2), intervencion('i9', 9)],
    );
    expect(
      feed.map((e) => (e.tipo === 'accion' ? `a${e.accion.seq}` : e.intervencion.intervention_id)),
    ).toEqual(['a2', 'i1', 'a3', 'a4', 'i2', 'a5', 'i9']);
    expect(new Set(feed.map((e) => e.clave)).size).toBe(feed.length);
  });
});

describe('formulario de intervenciones', () => {
  const con = (cambios: Partial<FormularioIntervencion>) => ({
    ...FORMULARIO_VACIO,
    agente: 'a03',
    ...cambios,
  });

  it('arma cada tipo de intervención', () => {
    expect(construirIntervencion(con({ modo: 'FANATICO', xFijo: '-0,9' }), 'r1')).toEqual({
      ok: true,
      intervencion: {
        tipo: 'CONTROLAR',
        ronda: 1,
        agente: 'a03',
        modo: 'FANATICO',
        directiva: null,
        x_fijo: -0.9,
      },
    });
    expect(construirIntervencion(con({ tipo: 'LIBERAR' }), 'r1')).toEqual({
      ok: true,
      intervencion: { tipo: 'LIBERAR', ronda: 1, agente: 'a03' },
    });
    const guion = construirIntervencion(
      con({
        tipo: 'PUBLICACION_GUIONADA',
        accion: 'RESPONDER',
        objetivo: 'a01',
        contenido: ' Es falso. ',
        rumorId: 'r1',
        actitudRumor: 'desmiente',
      }),
      'r2',
    );
    expect(guion).toEqual({
      ok: true,
      intervencion: {
        tipo: 'PUBLICACION_GUIONADA',
        ronda: 1,
        agente: 'a03',
        accion: 'RESPONDER',
        objetivo: 'a01',
        contenido: 'Es falso.',
        rumor_id: 'r1',
        actitud_rumor: 'desmiente',
      },
    });
    expect(construirIntervencion(con({ tipo: 'IMPLANTE', puntaje: '0.5' }), 'r1')).toEqual({
      ok: true,
      intervencion: {
        tipo: 'IMPLANTE',
        ronda: 1,
        agente: 'a03',
        puntaje: 0.5,
        recuerdo: null,
      },
    });
    expect(
      construirIntervencion(
        con({
          tipo: 'CREAR_RUMOR',
          agente: '',
          rumorTexto: 'Un rumor ficticio',
        }),
        'r3',
      ),
    ).toEqual({
      ok: true,
      intervencion: {
        tipo: 'CREAR_RUMOR',
        ronda: 1,
        rumor: {
          id: 'r3',
          texto: 'Un rumor ficticio',
          veracidad: 'falso',
          direccion: -0.6,
          fuerza: 0.5,
        },
      },
    });
  });

  it.each([
    [{ agente: '' }, 'agente'],
    [{ modo: 'DIRECTIVA' as const, directiva: 'x' }, 'directiva'],
    [{ modo: 'FANATICO' as const, xFijo: '2' }, 'xFijo'],
    [
      {
        tipo: 'PUBLICACION_GUIONADA' as const,
        accion: 'RESPONDER' as const,
        contenido: 'hola',
      },
      'objetivo',
    ],
    [{ tipo: 'PUBLICACION_GUIONADA' as const, contenido: '  ' }, 'contenido'],
    [{ tipo: 'IMPLANTE' as const }, 'puntaje'],
    [{ tipo: 'CREAR_RUMOR' as const, rumorTexto: 'abc' }, 'rumorTexto'],
  ])('rechaza casos inválidos (%o)', (cambios, campo) => {
    const resultado = construirIntervencion(con(cambios), 'r1');
    expect(resultado.ok).toBe(false);
    if (!resultado.ok) expect(Object.keys(resultado.errores)).toContain(campo);
  });

  it('propone el siguiente id de rumor libre', () => {
    expect(siguienteIdRumor([])).toBe('r1');
    expect(siguienteIdRumor(['r1', 'r3'])).toBe('r2');
  });
});

describe('marcas de control', () => {
  it('cada modo tiene su letra y los desconocidos no tienen marca', () => {
    expect(marcaControl('GUION')?.letra).toBe('G');
    expect(marcaControl('FANATICO')?.letra).toBe('F');
    expect(marcaControl(undefined)).toBeNull();
    expect(marcaControl('OTRO')).toBeNull();
  });
});

describe('marcas de intervención en las métricas', () => {
  it('agrupa por ronda', async () => {
    const { marcasPorRonda } = await import('../fuentes/useFuenteReal');
    const i = (round: number, id: string, tipo = 'IMPLANTE') => ({
      round,
      intervention_id: id,
      tipo,
    });
    expect(
      marcasPorRonda([i(2, 'i1'), i(2, 'i2'), i(3, 'ev1', 'EVENTO_EXTERNO'), i(4, 'i3')]),
    ).toEqual([
      { ronda: 2, texto: '2 intervenciones' },
      { ronda: 3, texto: 'Evento ev1' },
      { ronda: 4, texto: 'i3' },
    ]);
  });
});
