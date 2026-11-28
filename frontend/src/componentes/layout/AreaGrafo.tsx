import type { ReactNode } from 'react';
import type { AccionVista, EnlaceVista, NodoVista, ResumenRonda } from '../../estado/vista';
import { POSTURAS_VISUALES } from '../../tema/posturas';
import { NetworkGraph, type CapaRumor } from '../grafo/NetworkGraph';
import { SentimentBar } from '../termometro/SentimentBar';

export interface PropsAreaGrafo {
  nodos: NodoVista[];
  enlaces: EnlaceVista[];
  ultimaAccion: AccionVista | null;
  seleccionado: string | null;
  onSeleccionar: (id: string | null) => void;
  rondas: ResumenRonda[];
  controles?: ReactNode;
  controlados?: Record<string, string>;
  capaRumor?: CapaRumor | null;
}

export function AreaGrafo({
  nodos,
  enlaces,
  ultimaAccion,
  seleccionado,
  onSeleccionar,
  rondas,
  controles,
  controlados,
  capaRumor,
}: PropsAreaGrafo) {
  const nodoSeleccionado = seleccionado
    ? nodos.find((n) => n.id === seleccionado) ?? null
    : null;

  return (
    <section
      aria-labelledby="titulo-area-grafo"
      className="flex flex-col gap-3 rounded-xl border border-[var(--borde-suave)] bg-[var(--bg-superficie)] p-4"
    >
      <div className="flex flex-wrap items-center justify-between gap-2 border-b border-[var(--borde-suave)] pb-3">
        <div className="flex items-center gap-2">
          <h2 id="titulo-area-grafo" className="text-sm font-semibold">
            Grafo
          </h2>
          <span className="text-xs text-[var(--texto-secundario)]">
            {nodos.length} agentes · {enlaces.length} enlaces
          </span>
        </div>
        {controles}
      </div>

      <SentimentBar rondas={rondas} />

      <NetworkGraph
        nodos={nodos}
        enlaces={enlaces}
        ultimaAccion={ultimaAccion}
        seleccionado={seleccionado}
        onSeleccionar={onSeleccionar}
        controlados={controlados}
        capaRumor={capaRumor}
      />

      <div className="flex flex-wrap items-center justify-between gap-2 border-t border-[var(--borde-suave)] pt-3">
        <div aria-label="Leyenda de posturas" className="flex flex-wrap items-center gap-2">
          <span className="text-xs font-medium text-[var(--texto-secundario)]">
            Posturas:
          </span>
          {POSTURAS_VISUALES.map((postura) => (
            <span
              key={postura.clave}
              className={`inline-flex items-center rounded-md px-2.5 py-0.5 text-xs font-medium ${postura.claseCss}`}
            >
              {postura.etiqueta}
              <span className="sr-only"> ({postura.bordeDescripcion})</span>
            </span>
          ))}
        </div>

        {nodoSeleccionado && (
          <span className="text-xs text-[var(--texto-secundario)]">
            Seleccionado:{' '}
            <strong className="text-[var(--texto-principal)]">
              {nodoSeleccionado.nombre}
            </strong>{' '}
            ({nodoSeleccionado.rol})
          </span>
        )}
      </div>
    </section>
  );
}
