/// <reference types="vite/client" />
import { describe, expect, it } from 'vitest';
import type { Envoltura } from '../protocolo/tipos';
import fixtureRaw from '../pruebas/fixtures/corrida_real_minera.jsonl?raw';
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

const ENVOLTURAS_FIXTURE: Envoltura[] = fixtureRaw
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
  it('1. procesa las 107 envolturas de la fixture real y coincide con la última acción de cada agente', () => {
    expect(ENVOLTURAS_FIXTURE).toHaveLength(107);

    const final = aplicarSecuenciaInmutable(crearEstadoInicial(), ENVOLTURAS_FIXTURE, 5000);

    expect(Object.keys(final.nodos)).toHaveLength(20);
    expect(final.ronda).toBe(5);
    expect(final.rondas).toHaveLength(5);
    expect(final.informe).not.toBeNull();
    expect(final.feed).toHaveLength(100);
    expect(final.ultimoSeq).toBe(107);
    expect(final.huecoDesde).toBeNull();

    // Verificar que postura y puntaje de cada nodo coinciden con su última AGENT_ACTION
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

    // Reenvío parcial 40..60 (índices 39..59) tras llegar a la 60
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

    const recuperado = aplicarSecuenciaInmutable(
      trasSalto,
      ENVOLTURAS_FIXTURE.slice(29),
      3000,
    );
    const referencia = aplicarSecuenciaInmutable(crearEstadoInicial(), ENVOLTURAS_FIXTURE, 3000);
    expect(recuperado).toEqual(referencia);
  });

  it('4. reinicia con SIMULATION_INIT de otro run_id e ignora AGENT_ACTION suelta de otro run_id', () => {
    const parcial = aplicarSecuenciaInmutable(
      crearEstadoInicial(),
      ENVOLTURAS_FIXTURE.slice(0, 15),
      1000,
    );

    const accionAjena: Envoltura = {
      ...(ENVOLTURAS_FIXTURE[1] as Extract<Envoltura, { type?: 'AGENT_ACTION' }>),
      run_id: 'otro_run_ajeno',
      seq: 2,
    };
    const trasAjena = reducir(parcial, { tipo: 'ENVOLTURA', envoltura: accionAjena, ahora: 1200 });
    expect(trasAjena).toBe(parcial);

    const initNuevo: Envoltura = {
      ...(ENVOLTURAS_FIXTURE[0] as Extract<Envoltura, { type?: 'SIMULATION_INIT' }>),
      run_id: 'nueva_corrida_2026',
      seq: 1,
    };
    const reiniciado = reducir(parcial, { tipo: 'ENVOLTURA', envoltura: initNuevo, ahora: 1500 });
    expect(reiniciado.runId).toBe('nueva_corrida_2026');
    expect(reiniciado.ultimoSeq).toBe(1);
    expect(reiniciado.feed).toHaveLength(0);
    expect(Object.keys(reiniciado.nodos)).toHaveLength(20);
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

  it('6. maneja REPLAY_STATUS (iniciado y terminado) y mensajes COMMAND_ERROR / PAUSE_RESUME', () => {
    const sucio = aplicarSecuenciaInmutable(
      crearEstadoInicial(),
      ENVOLTURAS_FIXTURE.slice(0, 10),
      1000,
    );

    const iniciado = congelarProfundo(
      reducir(sucio, {
        tipo: 'CONTROL',
        mensaje: {
          type: 'REPLAY_STATUS',
          payload: { run_id: ENVOLTURAS_FIXTURE[0]!.run_id, estado: 'iniciado' },
        },
      }),
    );
    expect(iniciado.modo).toBe('replay');
    expect(iniciado.ultimoSeq).toBe(0);
    expect(iniciado.feed).toHaveLength(0);

    const conDatos = aplicarSecuenciaInmutable(iniciado, ENVOLTURAS_FIXTURE.slice(0, 25), 1000);
    expect(conDatos.modo).toBe('replay');

    const terminado = congelarProfundo(
      reducir(conDatos, {
        tipo: 'CONTROL',
        mensaje: {
          type: 'REPLAY_STATUS',
          payload: { run_id: ENVOLTURAS_FIXTURE[0]!.run_id, estado: 'terminado', eventos: 25 },
        },
      }),
    );
    expect(terminado.modo).toBe('inactivo');
    expect(terminado.feed).toHaveLength(conDatos.feed.length);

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
    expect(conError.errores[0]?.code).toBe('SIN_SIMULACION');

    const pausado = reducir(conError, {
      tipo: 'COMANDO_ENVIADO',
      comando: { type: 'PAUSE_RESUME', pausar: true },
    });
    expect(pausado.pausado).toBe(true);

    const limpio = reducir(pausado, { tipo: 'REINICIAR' });
    expect(limpio).toEqual(crearEstadoInicial());
    expect(distribucionActual(limpio)).toBeNull();
  });

  it('7. calcula distribucionActual desde los nodos antes del primer ROUND_SUMMARY y maneja ERROR envoltura', () => {
    const trasInit = aplicarSecuenciaInmutable(
      crearEstadoInicial(),
      ENVOLTURAS_FIXTURE.slice(0, 1),
      1000,
    );
    const distNodos = distribucionActual(trasInit);
    expect(distNodos).not.toBeNull();
    expect(
      Object.values(distNodos!).reduce((acc, val) => acc + val, 0),
    ).toBeCloseTo(1, 6);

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
