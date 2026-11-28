import { useCallback, useMemo, useState } from 'react';
import { DEMO_MINERA_VALLE, generarDemo } from '../../demo/datos-demo';
import {
  ESCENARIOS_DEMO,
  EVENTOS_MARCADOS_DEMO,
  INFORME_FINAL_DEMO,
  MODELOS_DEMO,
  SIMULACIONES_GUARDADAS_DEMO,
} from '../../demo/extras-demo';
import { ReproductorDemo } from '../../demo/ReproductorDemo';
import { leerTamanoDemoDesdeUrl, useReproductorDemo } from '../../demo/useReproductorDemo';
import type { Comando } from '../../protocolo/tipos';
import { FinalReportView } from '../informe/FinalReportView';
import { MetricsPanel } from '../metricas/MetricsPanel';
import { AreaGrafo } from './AreaGrafo';
import { BarraSuperior } from './BarraSuperior';
import { PanelConsola } from './PanelConsola';
import { PanelFeed } from './PanelFeed';

export interface PropsLayout {
  tamanoDemo?: number | null;
}

export function Layout({ tamanoDemo }: PropsLayout = {}) {
  const tamanoResuelto = useMemo(
    () => (tamanoDemo !== undefined ? tamanoDemo : leerTamanoDemoDesdeUrl()),
    [tamanoDemo],
  );
  const demo = useReproductorDemo(tamanoResuelto);
  const [seleccionado, setSeleccionado] = useState<string | null>(null);
  const [notificacionComando, setNotificacionComando] = useState<string | null>(null);

  const totalAcciones = useMemo(
    () =>
      tamanoResuelto !== null
        ? generarDemo(tamanoResuelto).acciones.length
        : DEMO_MINERA_VALLE.acciones.length,
    [tamanoResuelto],
  );

  const nombresAgentes = useMemo(() => {
    const mapa: Record<string, string> = {};
    for (const n of demo.nodos) {
      mapa[n.id] = n.nombre;
    }
    return mapa;
  }, [demo.nodos]);

  const manejarComandoDemo = useCallback(
    (comando: Comando) => {
      console.info('[Demo comando]', comando);
      setNotificacionComando(`Comando emitido: ${comando.type}`);
      if (comando.type === 'START_SIMULATION' || comando.type === 'REPLAY') {
        demo.reproducir();
      } else if (comando.type === 'PAUSE_RESUME') {
        if (comando.pausar) {
          demo.pausar();
        } else {
          demo.reproducir();
        }
      }
    },
    [demo],
  );

  return (
    <div className="flex min-h-screen flex-col bg-[var(--bg-pagina)] text-[var(--texto-principal)]">
      <BarraSuperior
        rondaActual={demo.rondaActual}
        totalRondas={demo.totalRondas}
        estadoConexion={
          tamanoResuelto !== null
            ? `Demo sintético (${tamanoResuelto} nodos)`
            : 'Demo local · minera_valle'
        }
      />

      {notificacionComando && (
        <div
          role="status"
          data-testid="notificacion-comando-demo"
          className="mx-auto mt-3 flex w-[calc(100%-2rem)] max-w-[1600px] items-center justify-between gap-2 rounded-lg border border-[var(--borde-suave)] bg-[var(--bg-superficie)] px-3 py-2 text-xs text-[var(--texto-principal)]"
        >
          <span className="font-mono">{notificacionComando}</span>
          <button
            type="button"
            onClick={() => setNotificacionComando(null)}
            className="cursor-pointer text-[var(--texto-secundario)] hover:text-[var(--texto-principal)]"
          >
            Cerrar
          </button>
        </div>
      )}

      <div className="mx-auto grid w-full max-w-[1600px] flex-1 grid-cols-1 gap-4 p-4 lg:grid-cols-[minmax(0,1fr)_380px]">
        <main className="flex min-w-0 flex-col">
          <AreaGrafo
            nodos={demo.nodos}
            enlaces={demo.enlaces}
            ultimaAccion={demo.ultimaAccion}
            seleccionado={seleccionado}
            onSeleccionar={setSeleccionado}
            rondas={demo.rondas}
            controles={
              <ReproductorDemo
                reproduciendo={demo.reproduciendo}
                accionesEmitidas={demo.acciones.length}
                totalAcciones={totalAcciones}
                onReproducir={demo.reproducir}
                onPausar={demo.pausar}
                onReiniciar={demo.reiniciar}
                onCompletar={demo.completar}
              />
            }
          />
        </main>

        <PanelFeed acciones={demo.acciones} onSeleccionarAgente={setSeleccionado} />
      </div>

      <div className="mx-auto flex w-full max-w-[1600px] flex-col gap-4 px-4 pb-4">
        <MetricsPanel rondas={demo.rondas} eventos={[...EVENTOS_MARCADOS_DEMO]} />

        <FinalReportView
          informe={demo.terminado ? INFORME_FINAL_DEMO : null}
          nombres={nombresAgentes}
        />

        <PanelConsola
          escenarios={[...ESCENARIOS_DEMO]}
          modelos={[...MODELOS_DEMO]}
          maxAgentes={30}
          enCurso={demo.reproduciendo}
          pausado={!demo.reproduciendo && !demo.terminado && demo.acciones.length > 0}
          simulaciones={[...SIMULACIONES_GUARDADAS_DEMO]}
          onEnviar={manejarComandoDemo}
        />
      </div>
    </div>
  );
}
