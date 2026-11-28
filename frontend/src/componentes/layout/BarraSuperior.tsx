export interface PropsBarraSuperior {
  rondaActual?: number;
  totalRondas?: number;
  estadoConexion?: string;
  conexionSana?: boolean;
  /** "En vivo", "Reproducción", "Demo"… */
  distintivoModo?: string | null;
}

export function BarraSuperior({
  rondaActual = 0,
  totalRondas = 5,
  estadoConexion = 'Demo local',
  conexionSana = true,
  distintivoModo = null,
}: PropsBarraSuperior) {
  return (
    <header className="border-b border-[var(--borde-suave)] bg-[var(--bg-superficie)]">
      <div className="mx-auto flex w-full max-w-[1600px] flex-wrap items-center justify-between gap-3 px-4 py-3">
        <div className="min-w-0">
          <h1 className="text-base font-semibold tracking-tight sm:text-lg">
            Simulador Multi-Agente Local
          </h1>
          <p className="text-xs text-[var(--texto-secundario)]">
            Entorno de exploración y análisis de sensibilidad
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2 text-xs font-medium">
          <span
            className="inline-flex items-center gap-1.5 rounded-full border border-[var(--borde-suave)] bg-[var(--bg-elevado)] px-3 py-1 text-[var(--texto-principal)]"
            aria-label="Estado de conexión"
          >
            <span
              className={`h-2 w-2 rounded-full ${conexionSana ? 'bg-[var(--postura-a-favor)]' : 'bg-[var(--postura-en-contra)]'}`}
              aria-hidden="true"
            />
            {estadoConexion}
          </span>

          {distintivoModo && (
            <span
              aria-label="Modo"
              className="inline-flex items-center rounded-full border border-[var(--foco-anillo)] px-3 py-1 text-[var(--foco-anillo)]"
            >
              {distintivoModo}
            </span>
          )}

          <span
            className="inline-flex items-center rounded-full border border-[var(--borde-suave)] bg-[var(--bg-elevado)] px-3 py-1 text-[var(--texto-principal)]"
            aria-label="Ronda actual"
          >
            Ronda {rondaActual} / {totalRondas}
          </span>
        </div>
      </div>

      <div
        role="note"
        aria-label="Aviso de simulación"
        className="border-t border-[var(--aviso-borde)] bg-[var(--aviso-bg)] px-4 py-2 text-xs text-[var(--aviso-texto)]"
      >
        <div className="mx-auto max-w-[1600px]">
          <strong className="font-semibold">Aviso de simulación:</strong> Los agentes
          reproducen patrones del modelo de lenguaje. Sus opiniones son sintéticas, no
          representan a poblaciones reales y los resultados no son evidencia predictiva.
        </div>
      </div>
    </header>
  );
}
