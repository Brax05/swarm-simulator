import { POSTURAS_VISUALES } from '../../tema/posturas';

export function AreaGrafo() {
  return (
    <section
      aria-labelledby="titulo-area-grafo"
      className="flex min-h-[340px] flex-1 flex-col justify-between rounded-xl border border-[var(--borde-suave)] bg-[var(--bg-superficie)] p-4 lg:min-h-[460px]"
    >
      <div className="flex flex-wrap items-center justify-between gap-2 border-b border-[var(--borde-suave)] pb-3">
        <h2 id="titulo-area-grafo" className="text-sm font-semibold">
          Grafo
        </h2>
        <span className="text-xs text-[var(--texto-secundario)]">
          Espacio reservado para la red de actores (M13)
        </span>
      </div>

      <div className="my-4 flex flex-1 flex-col items-center justify-center rounded-lg border border-dashed border-[var(--borde-suave)] bg-[var(--bg-elevado)] p-6 text-center">
        <p className="text-base font-medium text-[var(--texto-principal)]">Grafo</p>
        <p className="mt-1 max-w-md text-xs text-[var(--texto-secundario)]">
          Aquí se renderizará el grafo dinámico de agentes con partículas por respuesta y
          cambios de postura en tiempo real.
        </p>
      </div>

      <div
        aria-label="Leyenda de posturas"
        className="flex flex-wrap items-center gap-2 border-t border-[var(--borde-suave)] pt-3"
      >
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
    </section>
  );
}
