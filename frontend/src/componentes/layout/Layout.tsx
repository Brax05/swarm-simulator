import { useMemo, useState } from 'react';
import { DEMO_MINERA_VALLE, generarDemo } from '../../demo/datos-demo';
import { ReproductorDemo } from '../../demo/ReproductorDemo';
import { leerTamanoDemoDesdeUrl, useReproductorDemo } from '../../demo/useReproductorDemo';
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

  const totalAcciones = useMemo(
    () =>
      tamanoResuelto !== null
        ? generarDemo(tamanoResuelto).acciones.length
        : DEMO_MINERA_VALLE.acciones.length,
    [tamanoResuelto],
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
              />
            }
          />
        </main>

        <PanelFeed acciones={demo.acciones} onSeleccionarAgente={setSeleccionado} />
      </div>

      <div className="mx-auto w-full max-w-[1600px] px-4 pb-4">
        <PanelConsola />
      </div>
    </div>
  );
}
