import { useCallback, useMemo, useState } from 'react';
import { DEMO_MINERA_VALLE, generarDemo } from '../demo/datos-demo';
import {
  ESCENARIOS_DEMO,
  EVENTOS_MARCADOS_DEMO,
  INFORME_FINAL_DEMO,
  MODELOS_DEMO,
  SIMULACIONES_GUARDADAS_DEMO,
} from '../demo/extras-demo';
import { ReproductorDemo } from '../demo/ReproductorDemo';
import { useReproductorDemo } from '../demo/useReproductorDemo';
import type { Comando } from '../protocolo/tipos';
import type { DatosVista } from './tipos';

/** Datos de demostración: la interfaz completa sin backend (T-006 y T-010). */
export function useFuenteDemo(tamano: number | null): DatosVista {
  const demo = useReproductorDemo(tamano);
  const [avisos, setAvisos] = useState<DatosVista['avisos']>([]);

  const totalAcciones = useMemo(
    () =>
      tamano !== null ? generarDemo(tamano).acciones.length : DEMO_MINERA_VALLE.acciones.length,
    [tamano],
  );

  const onEnviar = useCallback(
    (comando: Comando) => {
      setAvisos([
        {
          id: `demo-${Date.now()}`,
          texto: `Demo: comando ${comando.type} (no se envía a ningún backend).`,
        },
      ]);
      if (comando.type === 'START_SIMULATION' || comando.type === 'REPLAY') {
        demo.reproducir();
      } else if (comando.type === 'PAUSE_RESUME') {
        if (comando.pausar) demo.pausar();
        else demo.reproducir();
      }
    },
    [demo],
  );

  return {
    etiquetaConexion:
      tamano !== null ? `Demo sintético (${tamano} nodos)` : 'Demo local · minera_valle',
    conexionSana: true,
    distintivoModo: 'Demo',
    rondaActual: demo.rondaActual,
    totalRondas: demo.totalRondas,
    nodos: demo.nodos,
    enlaces: demo.enlaces,
    ultimaAccion: demo.ultimaAccion,
    rondas: demo.rondas,
    acciones: demo.acciones,
    intervenciones: [],
    eventosMarcados: [...EVENTOS_MARCADOS_DEMO],
    informe: demo.terminado ? INFORME_FINAL_DEMO : null,
    controlados: {},
    rumores: {},
    escenarios: [...ESCENARIOS_DEMO],
    modelos: [...MODELOS_DEMO],
    maxAgentes: 30,
    enCurso: demo.reproduciendo,
    pausado: !demo.reproduciendo && !demo.terminado && demo.acciones.length > 0,
    puedeIntervenir: false,
    simulaciones: [...SIMULACIONES_GUARDADAS_DEMO],
    onEnviar,
    controlesGrafo: (
      <ReproductorDemo
        reproduciendo={demo.reproduciendo}
        accionesEmitidas={demo.acciones.length}
        totalAcciones={totalAcciones}
        onReproducir={demo.reproducir}
        onPausar={demo.pausar}
        onReiniciar={demo.reiniciar}
        onCompletar={demo.completar}
      />
    ),
    avisos,
    onDescartarAviso: (id) => setAvisos((a) => a.filter((x) => x.id !== id)),
    sinBackend: false,
  };
}
