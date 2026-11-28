export interface PropsControlesDemo {
  reproduciendo: boolean;
  accionesEmitidas: number;
  totalAcciones: number;
  onReproducir: () => void;
  onPausar: () => void;
  onReiniciar: () => void;
}

export function ReproductorDemo({
  reproduciendo,
  accionesEmitidas,
  totalAcciones,
  onReproducir,
  onPausar,
  onReiniciar,
}: PropsControlesDemo) {
  return (
    <div
      aria-label="Controles de demostración"
      className="flex flex-wrap items-center gap-2 text-xs"
    >
      {reproduciendo ? (
        <button
          type="button"
          onClick={onPausar}
          className="cursor-pointer rounded-md border border-[var(--borde-suave)] bg-[var(--bg-elevado)] px-2.5 py-1 font-medium text-[var(--texto-principal)] hover:border-[var(--foco-anillo)]"
        >
          Pausar
        </button>
      ) : (
        <button
          type="button"
          onClick={onReproducir}
          className="cursor-pointer rounded-md border border-[var(--foco-anillo)] bg-[var(--bg-elevado)] px-2.5 py-1 font-medium text-[var(--texto-principal)]"
        >
          Reproducir
        </button>
      )}

      <button
        type="button"
        onClick={onReiniciar}
        className="cursor-pointer rounded-md border border-[var(--borde-suave)] bg-[var(--bg-elevado)] px-2.5 py-1 font-medium text-[var(--texto-secundario)] hover:text-[var(--texto-principal)]"
      >
        Reiniciar
      </button>

      <span className="text-[var(--texto-secundario)]">
        {accionesEmitidas} / {totalAcciones} acciones
      </span>
    </div>
  );
}
