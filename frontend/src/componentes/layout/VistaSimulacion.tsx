import { useMemo, useState } from 'react';
import { aristasCascada, estadosRumorPorAgente } from '../../estado/derivados';
import type { DatosVista } from '../../fuentes/tipos';
import type { CapaRumor } from '../grafo/NetworkGraph';
import { FinalReportView } from '../informe/FinalReportView';
import { MetricsPanel } from '../metricas/MetricsPanel';
import { PanelRumores } from '../rumores/PanelRumores';
import { AreaGrafo } from './AreaGrafo';
import { BarraSuperior } from './BarraSuperior';
import { PanelConsola } from './PanelConsola';
import { PanelFeed } from './PanelFeed';

/** La interfaz completa. No sabe si los datos son de la demo o del backend real. */
export function VistaSimulacion({ datos }: { datos: DatosVista }) {
  const [seleccionado, setSeleccionado] = useState<string | null>(null);
  // ?rumor=r1 muestra ese rumor en el grafo al abrir (útil con ?replay=RUN_ID).
  const [rumorElegido, setRumorElegido] = useState<string | null>(() =>
    typeof window === 'undefined' ? null : new URLSearchParams(window.location.search).get('rumor'),
  );

  const nombres = useMemo(
    () => Object.fromEntries(datos.nodos.map((n) => [n.id, n.nombre])),
    [datos.nodos],
  );
  const capaRumor: CapaRumor | null = useMemo(() => {
    const actualizaciones = rumorElegido ? datos.rumores[rumorElegido] : undefined;
    if (!actualizaciones) return null;
    return {
      estados: estadosRumorPorAgente(actualizaciones, datos.rondaActual || Infinity),
      aristas: aristasCascada(actualizaciones, datos.rondaActual || Infinity),
    };
  }, [rumorElegido, datos.rumores, datos.rondaActual]);

  return (
    <div className="flex min-h-screen flex-col bg-[var(--bg-pagina)] text-[var(--texto-principal)]">
      <BarraSuperior
        rondaActual={datos.rondaActual}
        totalRondas={datos.totalRondas}
        estadoConexion={datos.etiquetaConexion}
        conexionSana={datos.conexionSana}
        distintivoModo={datos.distintivoModo}
      />

      {datos.sinBackend && (
        <div
          role="alert"
          className="mx-auto mt-3 w-[calc(100%-2rem)] max-w-[1600px] rounded-lg border border-[var(--aviso-borde)] bg-[var(--aviso-bg)] px-3 py-2 text-xs text-[var(--aviso-texto)]"
        >
          <strong>Sin conexión con el backend.</strong> Inícialo con <code>./iniciar.sh</code> o
          mira la{' '}
          <a href="?demo" className="underline">
            demostración con datos de ejemplo
          </a>
          .
        </div>
      )}

      {datos.avisos.map((aviso) => (
        <div
          key={aviso.id}
          role="status"
          data-testid="aviso"
          className="mx-auto mt-3 flex w-[calc(100%-2rem)] max-w-[1600px] items-center justify-between gap-2 rounded-lg border border-[var(--borde-suave)] bg-[var(--bg-superficie)] px-3 py-2 text-xs"
        >
          <span className="font-mono">{aviso.texto}</span>
          <button
            type="button"
            onClick={() => datos.onDescartarAviso(aviso.id)}
            className="cursor-pointer text-[var(--texto-secundario)] hover:text-[var(--texto-principal)]"
          >
            Cerrar
          </button>
        </div>
      ))}

      <div className="mx-auto grid w-full max-w-[1600px] flex-1 grid-cols-1 gap-4 p-4 lg:grid-cols-[minmax(0,1fr)_380px]">
        <main className="flex min-w-0 flex-col gap-4">
          <AreaGrafo
            nodos={datos.nodos}
            enlaces={datos.enlaces}
            ultimaAccion={datos.ultimaAccion}
            seleccionado={seleccionado}
            onSeleccionar={setSeleccionado}
            rondas={datos.rondas}
            controles={datos.controlesGrafo}
            controlados={datos.controlados}
            capaRumor={capaRumor}
          />
          <PanelRumores
            rumores={datos.rumores}
            intervenciones={datos.intervenciones}
            elegido={rumorElegido}
            onElegir={setRumorElegido}
          />
        </main>

        <PanelFeed
          acciones={datos.acciones}
          intervenciones={datos.intervenciones}
          onSeleccionarAgente={setSeleccionado}
        />
      </div>

      <div className="mx-auto flex w-full max-w-[1600px] flex-col gap-4 px-4 pb-4">
        <MetricsPanel rondas={datos.rondas} eventos={datos.eventosMarcados} />
        <FinalReportView informe={datos.informe} nombres={nombres} />
        <PanelConsola
          escenarios={datos.escenarios}
          modelos={datos.modelos}
          maxAgentes={datos.maxAgentes}
          enCurso={datos.enCurso}
          pausado={datos.pausado}
          simulaciones={datos.simulaciones}
          onEnviar={datos.onEnviar}
          agentes={datos.nodos.map((n) => ({
            id: n.id,
            nombre: n.nombre,
            rol: n.rol,
          }))}
          rumores={Object.keys(datos.rumores)}
          puedeIntervenir={datos.puedeIntervenir}
        />
      </div>
    </div>
  );
}
