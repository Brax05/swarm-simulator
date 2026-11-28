import { useRef, useState, type KeyboardEvent } from 'react';

interface PestanaConsola {
  id: 'simulacion' | 'intervenciones' | 'replay';
  etiqueta: string;
  descripcion: string;
}

const PESTANAS: readonly PestanaConsola[] = [
  {
    id: 'simulacion',
    etiqueta: 'Simulación',
    descripcion:
      'Espacio reservado para el texto semilla, número de agentes, rondas, semilla e inyección de eventos (M12–M13).',
  },
  {
    id: 'intervenciones',
    etiqueta: 'Intervenciones',
    descripcion:
      'Espacio reservado para agentes controlados (guion, directiva, fanático), implantes y gestión de rumores (M13).',
  },
  {
    id: 'replay',
    etiqueta: 'Replay',
    descripcion:
      'Espacio reservado para listar corridas guardadas y reproducir eventos sin invocar al LLM (M12–M13).',
  },
];

export function PanelConsola() {
  const [indiceActivo, setIndiceActivo] = useState(0);
  const refsPestanas = useRef<Array<HTMLButtonElement | null>>([]);

  const pestanaActual = PESTANAS[indiceActivo] ?? PESTANAS[0]!;

  function activarPestana(nuevoIndice: number) {
    setIndiceActivo(nuevoIndice);
    refsPestanas.current[nuevoIndice]?.focus();
  }

  function manejarTeclado(evento: KeyboardEvent<HTMLButtonElement>, indice: number) {
    const total = PESTANAS.length;
    if (evento.key === 'ArrowRight') {
      evento.preventDefault();
      activarPestana((indice + 1) % total);
    } else if (evento.key === 'ArrowLeft') {
      evento.preventDefault();
      activarPestana((indice - 1 + total) % total);
    } else if (evento.key === 'Home') {
      evento.preventDefault();
      activarPestana(0);
    } else if (evento.key === 'End') {
      evento.preventDefault();
      activarPestana(total - 1);
    }
  }

  return (
    <section
      aria-labelledby="titulo-panel-consola"
      className="rounded-xl border border-[var(--borde-suave)] bg-[var(--bg-superficie)] p-4"
    >
      <div className="flex flex-wrap items-center justify-between gap-3 border-b border-[var(--borde-suave)] pb-3">
        <h2 id="titulo-panel-consola" className="text-sm font-semibold">
          Consola de control
        </h2>

        <div
          role="tablist"
          aria-label="Secciones de la consola"
          className="flex flex-wrap gap-1.5"
        >
          {PESTANAS.map((pestana, indice) => {
            const seleccionada = indice === indiceActivo;
            return (
              <button
                key={pestana.id}
                ref={(el) => {
                  refsPestanas.current[indice] = el;
                }}
                type="button"
                role="tab"
                id={`tab-${pestana.id}`}
                aria-selected={seleccionada}
                aria-controls={`panel-${pestana.id}`}
                tabIndex={seleccionada ? 0 : -1}
                onClick={() => setIndiceActivo(indice)}
                onKeyDown={(e) => manejarTeclado(e, indice)}
                className={`cursor-pointer rounded-md border px-3 py-1.5 text-xs font-medium transition-colors ${
                  seleccionada
                    ? 'border-[var(--foco-anillo)] bg-[var(--bg-elevado)] text-[var(--texto-principal)]'
                    : 'border-transparent bg-transparent text-[var(--texto-secundario)] hover:border-[var(--borde-suave)] hover:text-[var(--texto-principal)]'
                }`}
              >
                {pestana.etiqueta}
              </button>
            );
          })}
        </div>
      </div>

      <div
        role="tabpanel"
        id={`panel-${pestanaActual.id}`}
        aria-labelledby={`tab-${pestanaActual.id}`}
        tabIndex={0}
        className="mt-3 rounded-lg border border-dashed border-[var(--borde-suave)] bg-[var(--bg-elevado)] p-4 text-xs text-[var(--texto-secundario)]"
      >
        <p className="font-medium text-[var(--texto-principal)]">
          {pestanaActual.etiqueta}
        </p>
        <p className="mt-1">{pestanaActual.descripcion}</p>
      </div>
    </section>
  );
}
