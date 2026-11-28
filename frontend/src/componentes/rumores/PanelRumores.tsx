import { adopcionPorRonda, ORDEN_ESTADOS_RUMOR, textoRumor } from '../../estado/derivados';
import type { ActualizacionRumorVista, IntervencionVista } from '../../estado/vista';
import { COLORES_RUMOR, LEYENDA_RUMOR } from '../grafo/logicaGrafo';

export interface PropsPanelRumores {
  rumores: Record<string, ActualizacionRumorVista[]>;
  intervenciones: IntervencionVista[];
  elegido: string | null;
  onElegir: (id: string | null) => void;
}

const ETIQUETA_ESTADO: Record<string, string> = {
  IGNORANTE: 'Ignorante',
  EXPUESTO: 'Expuesto',
  CREYENTE: 'Lo cree',
  DIFUSOR: 'Lo difunde',
  DUDOSO: 'Duda',
  RECHAZA: 'Lo rechaza',
};

const ANCHO = 220;
const ALTO = 70;
const MARGEN = 8;

function GraficoAdopcion({ puntos }: { puntos: { ronda: number; adopcion: number }[] }) {
  if (puntos.length === 0) return null;
  const rondas = puntos.map((p) => p.ronda);
  const min = Math.min(...rondas);
  const max = Math.max(...rondas);
  const x = (r: number) =>
    MARGEN + (max === min ? 0 : ((r - min) / (max - min)) * (ANCHO - 2 * MARGEN));
  const y = (v: number) => ALTO - MARGEN - v * (ALTO - 2 * MARGEN);
  const linea = puntos.map((p) => `${x(p.ronda)},${y(p.adopcion)}`).join(' ');
  const ultimo = puntos[puntos.length - 1];
  return (
    <svg
      role="img"
      aria-label={`Adopción por ronda: ${puntos.map((p) => `R${p.ronda} ${Math.round(p.adopcion * 100)}%`).join(', ')}`}
      viewBox={`0 0 ${ANCHO + 40} ${ALTO}`}
      className="h-[70px] w-full max-w-[260px]"
    >
      <line x1={MARGEN} x2={ANCHO - MARGEN} y1={y(0)} y2={y(0)} stroke="var(--borde-suave)" />
      <line
        x1={MARGEN}
        x2={ANCHO - MARGEN}
        y1={y(1)}
        y2={y(1)}
        stroke="var(--borde-suave)"
        strokeDasharray="2 3"
      />
      <polyline points={linea} fill="none" stroke={COLORES_RUMOR.cree} strokeWidth={2} />
      {puntos.map((p) => (
        <circle
          key={p.ronda}
          cx={x(p.ronda)}
          cy={y(p.adopcion)}
          r={4}
          fill={COLORES_RUMOR.cree}
          stroke="var(--bg-superficie)"
          strokeWidth={2}
        >
          <title>{`R${p.ronda}: ${Math.round(p.adopcion * 100)} % lo cree o difunde`}</title>
        </circle>
      ))}
      {ultimo && (
        <text
          x={x(ultimo.ronda) + 8}
          y={y(ultimo.adopcion) + 4}
          fontSize={11}
          fill="var(--texto-principal)"
        >
          {Math.round(ultimo.adopcion * 100)} %
        </text>
      )}
    </svg>
  );
}

export function PanelRumores({ rumores, intervenciones, elegido, onElegir }: PropsPanelRumores) {
  const ids = Object.keys(rumores).sort();
  if (ids.length === 0) return null;
  const actual = elegido && rumores[elegido] ? elegido : null;
  const puntos = actual ? adopcionPorRonda(rumores[actual] ?? []) : [];

  return (
    <section
      aria-labelledby="titulo-panel-rumores"
      className="flex flex-col gap-3 rounded-xl border border-[var(--borde-suave)] bg-[var(--bg-superficie)] p-4 text-xs"
    >
      <div className="flex flex-wrap items-center justify-between gap-2 border-b border-[var(--borde-suave)] pb-3">
        <h2 id="titulo-panel-rumores" className="text-sm font-semibold">
          Rumores
        </h2>
        <label className="flex items-center gap-2">
          <span className="text-[var(--texto-secundario)]">Ver en el grafo:</span>
          <select
            aria-label="Rumor a mostrar en el grafo"
            value={actual ?? ''}
            onChange={(e) => onElegir(e.target.value || null)}
            className="rounded-md border border-[var(--borde-suave)] bg-[var(--bg-elevado)] px-2 py-1 text-[var(--texto-principal)]"
          >
            <option value="">Posturas (sin rumor)</option>
            {ids.map((id) => (
              <option key={id} value={id}>
                {id}
              </option>
            ))}
          </select>
        </label>
      </div>

      {ids.map((id) => (
        <p key={id} className="text-[var(--texto-principal)]">
          <strong className="font-mono">{id}</strong>:{' '}
          {textoRumor(id, intervenciones) ?? '(texto no disponible)'}
        </p>
      ))}

      {actual && (
        <>
          <div aria-label="Leyenda del rumor" className="flex flex-wrap gap-3">
            {LEYENDA_RUMOR.map((l) => (
              <span
                key={l.clave}
                className="inline-flex items-center gap-1.5 text-[var(--texto-secundario)]"
              >
                <span
                  aria-hidden="true"
                  className="h-2.5 w-2.5 rounded-full"
                  style={{ backgroundColor: COLORES_RUMOR[l.clave] }}
                />
                {l.etiqueta}
              </span>
            ))}
          </div>
          <div className="flex flex-wrap items-start gap-4">
            <div>
              <p className="mb-1 font-medium text-[var(--texto-principal)]">
                Adopción (lo cree o lo difunde)
              </p>
              <GraficoAdopcion puntos={puntos} />
            </div>
            <div className="overflow-x-auto">
              <table
                aria-label={`Estados del rumor ${actual} por ronda`}
                className="border-collapse text-left"
              >
                <thead>
                  <tr>
                    <th className="px-2 py-1 font-medium">Estado</th>
                    {puntos.map((p) => (
                      <th key={p.ronda} className="px-2 py-1 text-right font-medium">
                        R{p.ronda}
                      </th>
                    ))}
                  </tr>
                </thead>
                <tbody>
                  {ORDEN_ESTADOS_RUMOR.map((estado) => (
                    <tr key={estado} className="border-t border-[var(--borde-suave)]">
                      <td className="px-2 py-1 text-[var(--texto-secundario)]">
                        {ETIQUETA_ESTADO[estado]}
                      </td>
                      {puntos.map((p) => (
                        <td key={p.ronda} className="px-2 py-1 text-right tabular-nums">
                          {p.conteos[estado]}
                        </td>
                      ))}
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>
        </>
      )}
    </section>
  );
}
