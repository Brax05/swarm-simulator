import { useEffect, useState } from 'react';
import type { ResumenRonda } from '../../estado/vista';

export interface EventoMarcado {
  ronda: number;
  texto: string;
}

export interface PropsMetricsPanel {
  rondas: ResumenRonda[];
  eventos: EventoMarcado[];
}

interface DefinicionSerie {
  clave: 'entropia' | 'varianza' | 'bimodalidad' | 'homogeneizacion';
  titulo: string;
  colorClaro: string;
  colorOscuro: string;
  extraer: (r: ResumenRonda) => number | null;
  umbral?: { valor: number; etiqueta: string };
}

const SERIES: readonly DefinicionSerie[] = [
  {
    clave: 'entropia',
    titulo: 'Entropía de posturas',
    colorClaro: '#257de0',
    colorOscuro: '#338ced',
    extraer: (r) => r.entropia,
  },
  {
    clave: 'varianza',
    titulo: 'Varianza de puntajes',
    colorClaro: '#f47230',
    colorOscuro: '#e76624',
    extraer: (r) => r.varianza,
  },
  {
    clave: 'bimodalidad',
    titulo: 'Coeficiente de bimodalidad',
    colorClaro: '#00b894',
    colorOscuro: '#00a888',
    extraer: (r) => r.bimodalidad ?? null,
    umbral: { valor: 5 / 9, etiqueta: 'umbral de bimodalidad' },
  },
  {
    clave: 'homogeneizacion',
    titulo: 'Homogeneización léxica',
    colorClaro: '#f2a600',
    colorOscuro: '#d28e05',
    extraer: (r) => r.homogeneizacion ?? null,
  },
];

function usePrefiereOscuro(): boolean {
  const [oscuro, setOscuro] = useState<boolean>(() =>
    typeof window !== 'undefined' && typeof window.matchMedia === 'function'
      ? window.matchMedia('(prefers-color-scheme: dark)').matches
      : false,
  );

  useEffect(() => {
    if (typeof window === 'undefined' || typeof window.matchMedia !== 'function') {
      return;
    }
    const mq = window.matchMedia('(prefers-color-scheme: dark)');
    const oyente = (ev: MediaQueryListEvent) => setOscuro(ev.matches);
    mq.addEventListener('change', oyente);
    return () => mq.removeEventListener('change', oyente);
  }, []);

  return oscuro;
}

function construirSegmentos(puntos: ReadonlyArray<{ x: number; y: number } | null>): string {
  const partes: string[] = [];
  let enTramo = false;
  for (const p of puntos) {
    if (p === null) {
      enTramo = false;
      continue;
    }
    partes.push(`${enTramo ? 'L' : 'M'} ${p.x.toFixed(1)} ${p.y.toFixed(1)}`);
    enTramo = true;
  }
  return partes.join(' ');
}

function formatearValor(valor: number | null): string {
  return valor === null ? '—' : valor.toFixed(3);
}

function truncarTextoCorto(texto: string, max = 18): string {
  return texto.length <= max ? texto : `${texto.slice(0, max - 1).trimEnd()}…`;
}

export function MetricsPanel({ rondas, eventos }: PropsMetricsPanel) {
  const [verTabla, setVerTabla] = useState(false);
  const [hover, setHover] = useState<{
    clave: DefinicionSerie['clave'];
    ronda: number;
    valor: number;
  } | null>(null);
  const esOscuro = usePrefiereOscuro();

  const ancho = 320;
  const alto = 156;
  const padIzq = 34;
  const padDer = 14;
  const padSup = 20;
  const padInf = 26;
  const anchoUtil = ancho - padIzq - padDer;
  const altoUtil = alto - padSup - padInf;

  const rondasNums = rondas.map((r) => r.round);
  const minRonda = rondasNums.length > 0 ? Math.min(...rondasNums) : 1;
  const maxRonda = rondasNums.length > 0 ? Math.max(...rondasNums) : 1;

  const posX = (ronda: number): number => {
    if (maxRonda === minRonda) {
      return padIzq + anchoUtil / 2;
    }
    return padIzq + ((ronda - minRonda) / (maxRonda - minRonda)) * anchoUtil;
  };

  return (
    <section
      aria-labelledby="titulo-panel-metricas"
      className="rounded-xl border border-[var(--borde-suave)] bg-[var(--bg-superficie)] p-4"
    >
      <div className="flex flex-wrap items-center justify-between gap-2 border-b border-[var(--borde-suave)] pb-3">
        <div>
          <h2 id="titulo-panel-metricas" className="text-sm font-semibold">
            Métricas por ronda
          </h2>
          <p className="text-xs text-[var(--texto-secundario)]">
            Evolución de diversidad, polarización y convergencia discursiva
          </p>
        </div>

        <button
          type="button"
          onClick={() => setVerTabla((v) => !v)}
          className="cursor-pointer rounded-md border border-[var(--borde-suave)] bg-[var(--bg-elevado)] px-3 py-1 text-xs font-medium text-[var(--texto-principal)]"
        >
          {verTabla ? 'Ver gráficos' : 'Ver como tabla'}
        </button>
      </div>

      {rondas.length === 0 ? (
        <p className="mt-3 text-xs text-[var(--texto-secundario)]">
          Aún no hay rondas completadas para graficar métricas.
        </p>
      ) : verTabla ? (
        <div className="mt-3 overflow-x-auto rounded-lg border border-[var(--borde-suave)]">
          <table className="w-full border-collapse text-left text-xs">
            <thead className="bg-[var(--bg-elevado)] text-[var(--texto-secundario)]">
              <tr>
                <th className="px-3 py-2 font-medium">Ronda</th>
                <th className="px-3 py-2 font-medium">Entropía de posturas</th>
                <th className="px-3 py-2 font-medium">Varianza de puntajes</th>
                <th className="px-3 py-2 font-medium">Coeficiente de bimodalidad</th>
                <th className="px-3 py-2 font-medium">Homogeneización léxica</th>
              </tr>
            </thead>
            <tbody>
              {rondas.map((r) => (
                <tr key={r.round} className="border-t border-[var(--borde-suave)]">
                  <td className="px-3 py-2 font-medium">R{r.round}</td>
                  <td className="px-3 py-2">{formatearValor(r.entropia)}</td>
                  <td className="px-3 py-2">{formatearValor(r.varianza)}</td>
                  <td className="px-3 py-2">{formatearValor(r.bimodalidad ?? null)}</td>
                  <td className="px-3 py-2">{formatearValor(r.homogeneizacion ?? null)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      ) : (
        <div className="mt-3 grid grid-cols-1 gap-3 sm:grid-cols-2 xl:grid-cols-4">
          {SERIES.map((serie) => {
            const color = esOscuro ? serie.colorOscuro : serie.colorClaro;
            const valoresNoNulos = rondas
              .map((r) => serie.extraer(r))
              .filter((v): v is number => v !== null);
            const maxY = Math.max(1, ...valoresNoNulos);
            const posY = (v: number) => padSup + (1 - v / maxY) * altoUtil;

            const puntos = rondas.map((r) => {
              const val = serie.extraer(r);
              return val === null ? null : { x: posX(r.round), y: posY(val), ronda: r.round, val };
            });

            const ruta = construirSegmentos(puntos);
            const hoverSerie = hover?.clave === serie.clave ? hover : null;

            return (
              <div
                key={serie.clave}
                data-testid={`grafico-${serie.clave}`}
                className="relative flex flex-col gap-1 rounded-lg border border-[var(--borde-suave)] bg-[var(--bg-elevado)] p-3"
              >
                <div className="flex items-baseline justify-between gap-2">
                  <h3 className="text-xs font-semibold text-[var(--texto-principal)]">
                    {serie.titulo}
                  </h3>
                  {hoverSerie && (
                    <span
                      data-testid={`tooltip-${serie.clave}`}
                      className="font-mono text-[11px] text-[var(--texto-principal)]"
                    >
                      R{hoverSerie.ronda}: {hoverSerie.valor.toFixed(3)}
                    </span>
                  )}
                </div>

                <svg
                  viewBox={`0 0 ${ancho} ${alto}`}
                  role="img"
                  aria-label={serie.titulo}
                  className="h-auto w-full overflow-visible"
                >
                  {/* Rejilla horizontal tenue */}
                  {[0, 0.5, 1].map((frac) => {
                    const y = padSup + (1 - frac) * altoUtil;
                    const etq = (frac * maxY).toFixed(1);
                    return (
                      <g key={frac}>
                        <line
                          x1={padIzq}
                          y1={y}
                          x2={ancho - padDer}
                          y2={y}
                          stroke="var(--borde-suave)"
                          strokeWidth={1}
                          opacity={0.7}
                        />
                        <text
                          x={padIzq - 5}
                          y={y + 3}
                          textAnchor="end"
                          fontSize={9}
                          fill="var(--texto-secundario)"
                        >
                          {etq}
                        </text>
                      </g>
                    );
                  })}

                  {/* Línea de referencia de bimodalidad (5/9) */}
                  {serie.umbral && (
                    <g data-testid="umbral-bimodalidad">
                      <line
                        x1={padIzq}
                        y1={posY(serie.umbral.valor)}
                        x2={ancho - padDer}
                        y2={posY(serie.umbral.valor)}
                        stroke="var(--texto-secundario)"
                        strokeWidth={1}
                        strokeDasharray="3 3"
                      />
                      <text
                        x={ancho - padDer}
                        y={posY(serie.umbral.valor) - 4}
                        textAnchor="end"
                        fontSize={9}
                        fill="var(--texto-secundario)"
                      >
                        {serie.umbral.etiqueta}
                      </text>
                    </g>
                  )}

                  {/* Eventos externos marcados con líneas verticales discontinuas */}
                  {eventos
                    .filter((ev) => ev.ronda >= minRonda && ev.ronda <= maxRonda)
                    .map((ev, idx) => {
                      const xEv = posX(ev.ronda);
                      return (
                        <g key={`${ev.ronda}-${idx}`} data-testid={`marca-evento-${serie.clave}`}>
                          <line
                            x1={xEv}
                            y1={padSup}
                            x2={xEv}
                            y2={padSup + altoUtil}
                            stroke="var(--texto-secundario)"
                            strokeWidth={1}
                            strokeDasharray="4 3"
                          />
                          <text
                            x={xEv + 3}
                            y={padSup - 5}
                            fontSize={8.5}
                            fill="var(--texto-secundario)"
                          >
                            {truncarTextoCorto(ev.texto)}
                          </text>
                        </g>
                      );
                    })}

                  {/* Línea guía vertical de hover */}
                  {hoverSerie && (
                    <line
                      x1={posX(hoverSerie.ronda)}
                      y1={padSup}
                      x2={posX(hoverSerie.ronda)}
                      y2={padSup + altoUtil}
                      stroke="var(--texto-principal)"
                      strokeWidth={1}
                      opacity={0.45}
                    />
                  )}

                  {/* Serie de datos (2 px) */}
                  {ruta && (
                    <path
                      d={ruta}
                      fill="none"
                      stroke={color}
                      strokeWidth={2}
                      strokeLinecap="round"
                      strokeLinejoin="round"
                    />
                  )}

                  {/* Etiquetas del eje X */}
                  {rondas.map((r) => (
                    <text
                      key={r.round}
                      x={posX(r.round)}
                      y={alto - 8}
                      textAnchor="middle"
                      fontSize={9.5}
                      fill="var(--texto-secundario)"
                    >
                      R{r.round}
                    </text>
                  ))}

                  {/* Marcadores >= 8 px (r=4.5 -> 9 px) y área sensible ampliada (r=14) */}
                  {puntos.map((p) => {
                    if (p === null) {
                      return null;
                    }
                    return (
                      <g key={p.ronda}>
                        <circle
                          data-testid={`punto-${serie.clave}-r${p.ronda}`}
                          cx={p.x}
                          cy={p.y}
                          r={4.5}
                          fill={color}
                          stroke="var(--bg-superficie)"
                          strokeWidth={1.5}
                        />
                        <circle
                          cx={p.x}
                          cy={p.y}
                          r={14}
                          fill="transparent"
                          className="cursor-pointer"
                          onMouseEnter={() =>
                            setHover({ clave: serie.clave, ronda: p.ronda, valor: p.val })
                          }
                          onMouseLeave={() => setHover(null)}
                        />
                      </g>
                    );
                  })}
                </svg>
              </div>
            );
          })}
        </div>
      )}
    </section>
  );
}
