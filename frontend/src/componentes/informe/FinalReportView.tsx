import type { FinalReport } from '../../protocolo/tipos';

export interface PropsFinalReportView {
  informe: FinalReport | null;
  nombres: Record<string, string>;
}

export function FinalReportView({ informe, nombres }: PropsFinalReportView) {
  return (
    <section
      aria-labelledby="titulo-informe-final"
      className="rounded-xl border border-[var(--borde-suave)] bg-[var(--bg-superficie)] p-4"
    >
      <div className="border-b border-[var(--borde-suave)] pb-3">
        <h2 id="titulo-informe-final" className="text-sm font-semibold">
          Informe final de la simulación
        </h2>
      </div>

      {!informe ? (
        <p className="mt-3 text-xs text-[var(--texto-secundario)]">
          El informe final estará disponible cuando concluyan todas las rondas.
        </p>
      ) : (
        <div className="mt-3 flex flex-col gap-4 text-xs">
          <div
            role="note"
            data-testid="aviso-informe-final"
            className="rounded-lg border-2 border-[var(--aviso-borde)] bg-[var(--aviso-bg)] p-3 font-medium text-[var(--aviso-texto)]"
          >
            <strong className="font-semibold">Aviso metodológico: </strong>
            {informe.aviso}
          </div>

          <div>
            <h3 className="font-semibold text-[var(--texto-principal)]">Síntesis narrativa</h3>
            <p className="mt-1 leading-relaxed text-[var(--texto-principal)]">{informe.resumen}</p>
          </div>

          <div className="grid grid-cols-1 gap-4 md:grid-cols-2">
            <div className="rounded-lg border border-[var(--borde-suave)] bg-[var(--bg-elevado)] p-3">
              <h3 className="font-semibold text-[var(--texto-principal)]">Consensos observados</h3>
              {(informe.consensos ?? []).length === 0 ? (
                <p className="mt-1 text-[var(--texto-secundario)]">Sin consensos registrados.</p>
              ) : (
                <ul className="mt-1.5 list-disc space-y-1 pl-4 text-[var(--texto-principal)]">
                  {(informe.consensos ?? []).map((item, idx) => (
                    <li key={idx}>{item}</li>
                  ))}
                </ul>
              )}
            </div>

            <div className="rounded-lg border border-[var(--borde-suave)] bg-[var(--bg-elevado)] p-3">
              <h3 className="font-semibold text-[var(--texto-principal)]">Líderes emergentes</h3>
              {(informe.lideres ?? []).length === 0 ? (
                <p className="mt-1 text-[var(--texto-secundario)]">Sin líderes destacados.</p>
              ) : (
                <ul className="mt-1.5 space-y-1.5 text-[var(--texto-principal)]">
                  {(informe.lideres ?? []).map((lider) => {
                    const nombre = nombres[lider.agent_id] ?? lider.agent_id;
                    return (
                      <li key={lider.agent_id}>
                        <strong className="font-semibold">{nombre}</strong>: {lider.motivo}
                      </li>
                    );
                  })}
                </ul>
              )}
            </div>

            <div className="rounded-lg border border-[var(--borde-suave)] bg-[var(--bg-elevado)] p-3">
              <h3 className="font-semibold text-[var(--texto-principal)]">Puntos de inflexión</h3>
              {(informe.puntos_inflexion ?? []).length === 0 ? (
                <p className="mt-1 text-[var(--texto-secundario)]">
                  Sin puntos de inflexión detectados.
                </p>
              ) : (
                <ul className="mt-1.5 space-y-1.5 text-[var(--texto-principal)]">
                  {(informe.puntos_inflexion ?? []).map((punto, idx) => (
                    <li key={idx}>
                      <strong className="font-semibold">Ronda {punto.round}:</strong>{' '}
                      {punto.descripcion}
                    </li>
                  ))}
                </ul>
              )}
            </div>

            <div className="rounded-lg border border-[var(--borde-suave)] bg-[var(--bg-elevado)] p-3">
              <h3 className="font-semibold text-[var(--texto-principal)]">Limitaciones</h3>
              {(informe.limitaciones ?? []).length === 0 ? (
                <p className="mt-1 text-[var(--texto-secundario)]">Sin limitaciones adicionales.</p>
              ) : (
                <ul className="mt-1.5 list-disc space-y-1 pl-4 text-[var(--texto-principal)]">
                  {(informe.limitaciones ?? []).map((lim, idx) => (
                    <li key={idx}>{lim}</li>
                  ))}
                </ul>
              )}
            </div>
          </div>
        </div>
      )}
    </section>
  );
}
