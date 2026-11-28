/// <reference types="vite/client" />
import { describe, expect, it } from 'vitest';
import type { Envoltura } from '../protocolo/tipos';
import fixtureMineraRaw from '../pruebas/fixtures/corrida_real_minera.jsonl?raw';
import fixtureRumorRaw from '../pruebas/fixtures/corrida_real_rumor.jsonl?raw';
import {
  TOPE_FEED,
  accionesDeRonda,
  crearEstadoInicial,
  distribucionActual,
  reducir,
  type EstadoSimulacion,
} from './simulacion';

function congelarProfundo<T>(valor: T): T {
  if (valor !== null && typeof valor === 'object') {
    Object.freeze(valor);
    for (const clave of Object.keys(valor as Record<string, unknown>)) {
      const prop = (valor as Record<string, unknown>)[clave];
      if (prop !== null && typeof prop === 'object' && !Object.isFrozen(prop)) {
        congelarProfundo(prop);
      }
    }
  }
  return valor;
}

const ENVOLTURAS_FIXTURE: Envoltura[] = fixtureMineraRaw
  .trim()
  .split('\n')
  .map((linea) => JSON.parse(linea) as Envoltura);

const ENVOLTURAS_RUMOR: Envoltura[] = fixtureRumorRaw
  .trim()
  .split('\n')
  .map((linea) => JSON.parse(linea) as Envoltura);

function aplicarSecuenciaInmutable(
  inicial: EstadoSimulacion,
  envolturas: readonly Envoltura[],
  ahoraFijo = 1000,
): EstadoSimulacion {
  let estado = congelarProfundo(inicial);
  for (const envoltura of envolturas) {
    estado = congelarProfundo(reducir(estado, { tipo: 'ENVOLTURA', envoltura, ahora: ahoraFijo }));
  }
  return estado;
}

describe('Reducer de simulación (src/estado/simulacion.ts)', () => {
  it('la ronda actual es la que está en curso, no la última cerrada', () => {
    const primeraR2 = ENVOLTURAS_FIXTURE.findIndex(
      (e) => e.type === 'AGENT_ACTION' && e.payload.round === 2,
    );
    expect(primeraR2).toBeGreaterThan(0);
    const hastaR2 = aplicarSecuenciaInmutable(
      crearEstadoInicial(),
      ENVOLTURAS_FIXTURE.slice(0, primeraR2 + 1),
    );
    expect(hastaR2.ronda).toBe(2);
    expect(hastaR2.rondas).toHaveLength(1); // la ronda 2 todavía no tiene resumen
  });

  it('1. procesa las 107 envolturas de la fixture real y pasa a inactivo al recibir FINAL_REPORT', () => {
    expect(ENVOLTURAS_FIXTURE).toHaveLength(107);

    const final = aplicarSecuenciaInmutable(crearEstadoInicial(), ENVOLTURAS_FIXTURE, 5000);

    expect(Object.keys(final.nodos)).toHaveLength(20);
    expect(final.ronda).toBe(5);
    expect(final.rondas).toHaveLength(5);
    expect(final.informe).not.toBeNull();
    expect(final.modo).toBe('inactivo');
    expect(final.feed).toHaveLength(100);
    expect(final.ultimoSeq).toBe(107);
    expect(final.huecoDesde).toBeNull();

    const ultimaPorAgente = new Map<string, { postura: string; puntaje: number }>();
    for (const env of ENVOLTURAS_FIXTURE) {
      if (env.type === 'AGENT_ACTION') {
        ultimaPorAgente.set(env.payload.agent_id, {
          postura: env.payload.new_stance,
          puntaje: env.payload.score,
        });
      }
    }

    for (const [id, esperado] of ultimaPorAgente) {
      const nodo = final.nodos[id];
      expect(nodo).toBeDefined();
      expect(nodo?.postura).toBe(esperado.postura);
      expect(nodo?.puntaje).toBeCloseTo(esperado.puntaje, 6);
    }

    expect(accionesDeRonda(final, 1)).toHaveLength(20);
    const dist = distribucionActual(final);
    expect(dist).not.toBeNull();
    const suma = Object.values(dist!).reduce((a, b) => a + b, 0);
    expect(suma).toBeCloseTo(1, 6);
  });

  it('2. ignora duplicados al procesar la fixture dos veces y al reenviar 40–60 en medio', () => {
    const unaVez = aplicarSecuenciaInmutable(crearEstadoInicial(), ENVOLTURAS_FIXTURE, 2000);
    const dosVeces = aplicarSecuenciaInmutable(unaVez, ENVOLTURAS_FIXTURE, 9999);
    expect(dosVeces).toEqual(unaVez);

    const secuenciaConReenvio = [
      ...ENVOLTURAS_FIXTURE.slice(0, 60),
      ...ENVOLTURAS_FIXTURE.slice(39, 60),
      ...ENVOLTURAS_FIXTURE.slice(60),
    ];
    const conReenvio = aplicarSecuenciaInmutable(crearEstadoInicial(), secuenciaConReenvio, 2000);
    expect(conReenvio).toEqual(unaVez);
  });

  it('3. detecta un hueco en seq=30 (huecoDesde: 29), no aplica la 31 y se recupera al llegar 30 y 31', () => {
    const hasta29 = aplicarSecuenciaInmutable(
      crearEstadoInicial(),
      ENVOLTURAS_FIXTURE.slice(0, 29),
      3000,
    );
    expect(hasta29.ultimoSeq).toBe(29);

    const env30 = ENVOLTURAS_FIXTURE[29]!;
    const env31 = ENVOLTURAS_FIXTURE[30]!;
    expect(env30.seq).toBe(30);
    expect(env31.seq).toBe(31);

    const trasSalto = congelarProfundo(
      reducir(hasta29, { tipo: 'ENVOLTURA', envoltura: env31, ahora: 3000 }),
    );
    expect(trasSalto.ultimoSeq).toBe(29);
    expect(trasSalto.huecoDesde).toBe(29);
    expect(trasSalto.feed).toHaveLength(hasta29.feed.length);

    const recuperado = aplicarSecuenciaInmutable(trasSalto, ENVOLTURAS_FIXTURE.slice(29), 3000);
    const referencia = aplicarSecuenciaInmutable(crearEstadoInicial(), ENVOLTURAS_FIXTURE, 3000);
    expect(recuperado).toEqual(referencia);
  });

  it('4. reinicia con SIMULATION_INIT de otro run_id (corrida gemela vuelve a modo vivo) e ignora AGENT_ACTION ajena', () => {
    // Corrida 1 completa termina en modo "inactivo" tras FINAL_REPORT
    const finPrimera = aplicarSecuenciaInmutable(crearEstadoInicial(), ENVOLTURAS_FIXTURE, 1000);
    expect(finPrimera.modo).toBe('inactivo');
    expect(finPrimera.informe).not.toBeNull();

    // Acción suelta de otro run_id se ignora
    const accionAjena: Envoltura = {
      ...(ENVOLTURAS_FIXTURE[1] as Extract<Envoltura, { type?: 'AGENT_ACTION' }>),
      run_id: 'otro_run_ajeno',
      seq: 2,
    };
    const trasAjena = reducir(finPrimera, {
      tipo: 'ENVOLTURA',
      envoltura: accionAjena,
      ahora: 1200,
    });
    expect(trasAjena).toBe(finPrimera);

    // Llega SIMULATION_INIT (seq=1) de la corrida gemela -> reinicia y vuelve a modo "vivo"
    const initGemela = ENVOLTURAS_RUMOR[0]!;
    expect(initGemela.seq).toBe(1);
    expect(initGemela.type).toBe('SIMULATION_INIT');

    const inicioGemela = congelarProfundo(
      reducir(finPrimera, { tipo: 'ENVOLTURA', envoltura: initGemela, ahora: 1500 }),
    );
    expect(inicioGemela.runId).toBe(initGemela.run_id);
    expect(inicioGemela.modo).toBe('vivo');
    expect(inicioGemela.ultimoSeq).toBe(1);
    expect(inicioGemela.feed).toHaveLength(0);
    expect(inicioGemela.informe).toBeNull();
    expect(inicioGemela.intervenciones).toEqual([]);
    expect(inicioGemela.rumores).toEqual({});
    expect(inicioGemela.controlados).toEqual({});
  });

  it('5. respeta el tope de 500 acciones en el feed conservando las más recientes', () => {
    let estado = aplicarSecuenciaInmutable(
      crearEstadoInicial(),
      ENVOLTURAS_FIXTURE.slice(0, 1),
      1000,
    );
    const plantilla = ENVOLTURAS_FIXTURE[1] as Extract<Envoltura, { type?: 'AGENT_ACTION' }>;

    for (let i = 0; i < 600; i++) {
      const seq = i + 2;
      const env: Envoltura = {
        ...plantilla,
        seq,
        payload: {
          ...plantilla.payload,
          content: `Mensaje sintético #${seq}`,
        },
      };
      estado = reducir(estado, { tipo: 'ENVOLTURA', envoltura: env, ahora: 1000 + i });
    }

    expect(estado.feed).toHaveLength(TOPE_FEED);
    expect(estado.feed[0]?.seq).toBe(102);
    expect(estado.feed[TOPE_FEED - 1]?.seq).toBe(601);
  });

  it('6. maneja REPLAY_STATUS (conservando modo replay durante FINAL_REPORT hasta terminado), COMMAND_ERROR y PAUSE_RESUME', () => {
    const iniciado = congelarProfundo(
      reducir(crearEstadoInicial(), {
        tipo: 'CONTROL',
        mensaje: {
          type: 'REPLAY_STATUS',
          payload: { run_id: ENVOLTURAS_FIXTURE[0]!.run_id, estado: 'iniciado' },
        },
      }),
    );
    expect(iniciado.modo).toBe('replay');

    // Incluso tras recibir FINAL_REPORT (env 107), en replay sigue en "replay" hasta REPLAY_STATUS terminado
    const trasEventosReplay = aplicarSecuenciaInmutable(iniciado, ENVOLTURAS_FIXTURE, 1000);
    expect(trasEventosReplay.informe).not.toBeNull();
    expect(trasEventosReplay.modo).toBe('replay');

    const terminado = congelarProfundo(
      reducir(trasEventosReplay, {
        tipo: 'CONTROL',
        mensaje: {
          type: 'REPLAY_STATUS',
          payload: { run_id: ENVOLTURAS_FIXTURE[0]!.run_id, estado: 'terminado', eventos: 107 },
        },
      }),
    );
    expect(terminado.modo).toBe('inactivo');
    expect(terminado.feed).toHaveLength(100);

    const conError = congelarProfundo(
      reducir(terminado, {
        tipo: 'CONTROL',
        mensaje: {
          type: 'COMMAND_ERROR',
          payload: { code: 'SIN_SIMULACION', message: 'No hay corrida', recoverable: true },
        },
      }),
    );
    expect(conError.errores).toHaveLength(1);

    const pausado = reducir(conError, {
      tipo: 'COMANDO_ENVIADO',
      comando: { type: 'PAUSE_RESUME', pausar: true },
    });
    expect(pausado.pausado).toBe(true);

    const limpio = reducir(pausado, { tipo: 'REINICIAR' });
    expect(limpio).toEqual(crearEstadoInicial());
    expect(distribucionActual(limpio)).toBeNull();
  });

  it('7. procesa la fixture real de rumor (M9B: 74 envolturas, intervenciones, rumores, controlados e informe completo)', () => {
    expect(ENVOLTURAS_RUMOR).toHaveLength(74);

    const final = aplicarSecuenciaInmutable(crearEstadoInicial(), ENVOLTURAS_RUMOR, 6000);

    expect(final.ultimoSeq).toBe(74);
    expect(final.huecoDesde).toBeNull();
    expect(final.intervenciones).toHaveLength(3);
    expect(final.rumores['r1']).toHaveLength(4);
    expect(final.rumores['r1']?.map((u) => u.round)).toEqual([2, 3, 4, 5]);
    expect(final.controlados).toEqual({ a01: 'GUION' });
    expect(final.informe?.intervenciones).toHaveLength(3);
    expect(final.modo).toBe('inactivo');

    // Si el agente controlado vuelve a controlado: null en una acción posterior, sale de controlados
    const plantillaAccion = ENVOLTURAS_RUMOR.find((e) => e.type === 'AGENT_ACTION') as Extract<
      Envoltura,
      { type?: 'AGENT_ACTION' }
    >;
    const accionLiberado: Envoltura = {
      ...plantillaAccion,
      seq: 75,
      payload: {
        ...plantillaAccion.payload,
        agent_id: 'a01',
        controlado: null,
      },
    };
    const trasLiberar = congelarProfundo(
      reducir(final, { tipo: 'ENVOLTURA', envoltura: accionLiberado, ahora: 6100 }),
    );
    expect(trasLiberar.controlados).toEqual({});
  });

  it('8. fixture de rumor procesada dos veces y con reenvío parcial 15–45 produce exactamente el mismo estado', () => {
    const unaVez = aplicarSecuenciaInmutable(crearEstadoInicial(), ENVOLTURAS_RUMOR, 2500);
    const dosVeces = aplicarSecuenciaInmutable(unaVez, ENVOLTURAS_RUMOR, 8888);
    expect(dosVeces).toEqual(unaVez);

    const conReenvio = aplicarSecuenciaInmutable(
      crearEstadoInicial(),
      [
        ...ENVOLTURAS_RUMOR.slice(0, 45),
        ...ENVOLTURAS_RUMOR.slice(14, 45),
        ...ENVOLTURAS_RUMOR.slice(45),
      ],
      2500,
    );
    expect(conReenvio).toEqual(unaVez);
  });

  it('9. calcula distribucionActual desde los nodos antes del primer ROUND_SUMMARY y maneja ERROR envoltura', () => {
    const trasInit = aplicarSecuenciaInmutable(
      crearEstadoInicial(),
      ENVOLTURAS_FIXTURE.slice(0, 1),
      1000,
    );
    const distNodos = distribucionActual(trasInit);
    expect(distNodos).not.toBeNull();
    expect(Object.values(distNodos!).reduce((acc, val) => acc + val, 0)).toBeCloseTo(1, 6);

    const envError: Envoltura = {
      v: 1,
      run_id: trasInit.runId!,
      seq: 2,
      ts: 123456,
      type: 'ERROR',
      payload: { code: 'FALLO_PRUEBA', message: 'Error de prueba', recoverable: true },
    };
    const conError = reducir(trasInit, { tipo: 'ENVOLTURA', envoltura: envError, ahora: 1200 });
    expect(conError.errores).toHaveLength(1);
  });
});
