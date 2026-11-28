import type { AccionVista, IntervencionVista } from '../../estado/vista';
import { LiveFeed } from '../feed/LiveFeed';

export interface PropsPanelFeed {
  acciones: AccionVista[];
  onSeleccionarAgente?: (id: string) => void;
  intervenciones?: IntervencionVista[];
}

export function PanelFeed({ acciones, onSeleccionarAgente, intervenciones }: PropsPanelFeed) {
  return (
    <aside
      aria-labelledby="titulo-panel-feed"
      className="flex min-w-0 flex-col gap-3 rounded-xl border border-[var(--borde-suave)] bg-[var(--bg-superficie)] p-4"
    >
      <div className="flex items-center justify-between gap-2 border-b border-[var(--borde-suave)] pb-3">
        <h2 id="titulo-panel-feed" className="text-sm font-semibold">
          Feed en vivo
        </h2>
        <span className="text-xs text-[var(--texto-secundario)]">
          {acciones.length} {acciones.length === 1 ? 'acción' : 'acciones'}
        </span>
      </div>

      <LiveFeed
        acciones={acciones}
        onSeleccionarAgente={onSeleccionarAgente}
        intervenciones={intervenciones}
      />
    </aside>
  );
}
