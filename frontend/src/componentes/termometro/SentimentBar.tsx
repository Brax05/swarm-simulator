import type { ResumenRonda } from '../../estado/vista';
import type { Postura } from '../../protocolo/tipos';
import { MAPA_POSTURAS_VISUALES } from '../../tema/posturas';

export interface PropsSentimentBar {
  rondas: ResumenRonda[];
}

const ORDEN_TERMOMETRO: readonly Postura[] = ['A_FAVOR', 'NEUTRAL', 'ESCEPTICO', 'EN_CONTRA'];

const COLOR_BARRA: Record<Postura, string> = {
  A_FAVOR: 'var(--postura-a-favor)',
  NEUTRAL: 'var(--postura-neutral)',
  ESCEPTICO: 'var(--postura-esceptico)',
  EN_CONTRA: 'var(--postura-en-contra)',
};

function porcentaje(valor: number | undefined): number {
  return Math.round((valor ?? 0) * 100);
}

export function SentimentBar({ rondas }: PropsSentimentBar) {
  const ultima = rondas.length > 0 ? rondas[rondas.length - 1] : undefined;
  const anteriores = rondas.length > 1 ? rondas.slice(0, -1) : [];

  const anuncio = ultima
    ? `Ronda ${ultima.round}: ${porcentaje(ultima.distribucion['A_FAVOR'])} % a favor, ${porcentaje(ultima.distribucion['NEUTRAL'])} % neutral, ${porcentaje(ultima.distribucion['ESCEPTICO'])} % escéptico, ${porcentaje(ultima.distribucion['EN_CONTRA'])} % en contra.`
    : '';

  return (
    <section
      aria-label="Termómetro de posturas"
      className="rounded-lg border border-[var(--borde-suave)] bg-[var(--bg-elevado)] p-3"
    >
      <div className="sr-only" aria-live="polite" aria-atomic="true">
        {anuncio}
      </div>

      {!ultima ? (
        <p className="text-xs text-[var(--texto-secundario)]">Esperando la primera ronda</p>
      ) : (
        <div className="flex flex-col gap-2.5">
          <div className="flex flex-wrap items-center justify-between gap-2 text-xs">
            <span className="font-semibold text-[var(--texto-principal)]">
              Al cierre de la ronda {ultima.round}
            </span>
            <span className="text-[var(--texto-secundario)]">
              Entropía {ultima.entropia.toFixed(2)} · Varianza {ultima.varianza.toFixed(2)}
            </span>
          </div>

          <div
            role="img"
            aria-label={anuncio}
            className="flex h-6 w-full gap-[2px] overflow-hidden rounded-md bg-[var(--bg-pagina)] p-0.5"
          >
            {ORDEN_TERMOMETRO.map((postura) => {
              const pct = porcentaje(ultima.distribucion[postura]);
              if (pct <= 0) {
                return null;
              }
              return (
                <div
                  key={postura}
                  style={{ width: `${pct}%`, backgroundColor: COLOR_BARRA[postura] }}
                  className="flex items-center justify-center overflow-hidden rounded-sm text-[11px] font-semibold text-white"
                  title={`${MAPA_POSTURAS_VISUALES[postura].etiqueta}: ${pct} %`}
                >
                  {pct >= 12 ? `${pct}%` : ''}
                </div>
              );
            })}
          </div>

          <div className="flex flex-wrap items-center gap-2">
            {ORDEN_TERMOMETRO.map((postura) => {
              const info = MAPA_POSTURAS_VISUALES[postura];
              const pct = porcentaje(ultima.distribucion[postura]);
              return (
                <span
                  key={postura}
                  className={`inline-flex items-center gap-1 rounded-md px-2 py-0.5 text-xs font-medium ${info.claseCss}`}
                >
                  <span>{info.etiqueta}</span>
                  <span>{pct} %</span>
                </span>
              );
            })}
          </div>

          {anteriores.length > 0 && (
            <div className="flex flex-col gap-1 border-t border-[var(--borde-suave)] pt-2">
              <span className="text-[11px] font-medium text-[var(--texto-secundario)]">
                Historial de rondas anteriores
              </span>
              {anteriores.map((ronda) => (
                <div key={ronda.round} className="flex items-center gap-2">
                  <span className="w-8 shrink-0 text-[11px] text-[var(--texto-secundario)]">
                    R{ronda.round}
                  </span>
                  <div className="flex h-2 flex-1 gap-[2px] overflow-hidden rounded bg-[var(--bg-pagina)]">
                    {ORDEN_TERMOMETRO.map((postura) => {
                      const pct = porcentaje(ronda.distribucion[postura]);
                      if (pct <= 0) {
                        return null;
                      }
                      return (
                        <div
                          key={postura}
                          style={{ width: `${pct}%`, backgroundColor: COLOR_BARRA[postura] }}
                          className="h-full"
                        />
                      );
                    })}
                  </div>
                </div>
              ))}
            </div>
          )}
        </div>
      )}
    </section>
  );
}
