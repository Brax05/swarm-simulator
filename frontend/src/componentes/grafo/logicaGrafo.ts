import type { NodoVista } from "../../estado/vista";
import type { Postura } from "../../protocolo/tipos";

export const DURACION_HALO_MS = 800;
export const MAX_LARGO_ETIQUETA = 22;

export interface EstiloPosturaCanvas {
  relleno: string;
  borde: string;
  dash: number[];
  doble: boolean;
  etiqueta: string;
}

export interface Rectangulo {
  x1: number;
  y1: number;
  x2: number;
  y2: number;
}

export interface CandidataEtiqueta {
  id: string;
  influencia: number;
  forzada: boolean;
}

const ESTILOS_POSTURA: Record<Postura, EstiloPosturaCanvas> = {
  A_FAVOR: {
    relleno: "#10B981",
    borde: "#065F46",
    dash: [],
    doble: false,
    etiqueta: "A favor",
  },
  EN_CONTRA: {
    relleno: "#EF4444",
    borde: "#991B1B",
    dash: [],
    doble: true,
    etiqueta: "En contra",
  },
  NEUTRAL: {
    relleno: "#64748B",
    borde: "#1E293B",
    dash: [2, 3],
    doble: false,
    etiqueta: "Neutral",
  },
  ESCEPTICO: {
    relleno: "#F59E0B",
    borde: "#92400E",
    dash: [6, 3],
    doble: false,
    etiqueta: "Escéptico",
  },
};

export function estiloPostura(postura: Postura): EstiloPosturaCanvas {
  return ESTILOS_POSTURA[postura];
}

export function radioNodo(respuestasRecibidas: number): number {
  return 6 + 3 * Math.sqrt(Math.max(0, respuestasRecibidas));
}

export function alfaHalo(ultimoCambio: number | null, ahora: number): number {
  if (ultimoCambio === null) {
    return 0;
  }
  const transcurrido = ahora - ultimoCambio;
  if (transcurrido < 0 || transcurrido >= DURACION_HALO_MS) {
    return 0;
  }
  return 1 - transcurrido / DURACION_HALO_MS;
}

export function etiquetasVisibles(
  nodos: readonly NodoVista[],
  hover: string | null,
): Set<string> {
  const top5 = [...nodos]
    .sort((a, b) => b.influencia - a.influencia || a.id.localeCompare(b.id))
    .slice(0, 5)
    .map((n) => n.id);
  const visibles = new Set<string>(top5);
  if (hover !== null) {
    visibles.add(hover);
  }
  return visibles;
}

export function truncarEtiqueta(
  nombre: string,
  maxCaracteres: number = MAX_LARGO_ETIQUETA,
): string {
  const limpio = nombre.trim();
  if (limpio.length <= maxCaracteres) {
    return limpio;
  }
  return `${limpio.slice(0, Math.max(1, maxCaracteres - 1)).trimEnd()}…`;
}

export function seSuperponen(a: Rectangulo, b: Rectangulo): boolean {
  return a.x1 < b.x2 && a.x2 > b.x1 && a.y1 < b.y2 && a.y2 > b.y1;
}

export function etiquetasSinColision<T extends CandidataEtiqueta>(
  candidatas: readonly T[],
  medir: (candidata: T) => Rectangulo,
  obstaculosIniciales: readonly Rectangulo[] = [],
  limitesVisibles?: Rectangulo,
): Set<string> {
  const ordenadas = [...candidatas].sort((a, b) => {
    if (a.forzada !== b.forzada) {
      return a.forzada ? -1 : 1;
    }
    return b.influencia - a.influencia || a.id.localeCompare(b.id);
  });

  const ocupados: Rectangulo[] = [...obstaculosIniciales];
  const elegidas = new Set<string>();

  for (const cand of ordenadas) {
    const rect = medir(cand);
    if (cand.forzada) {
      elegidas.add(cand.id);
      ocupados.push(rect);
      continue;
    }

    if (
      limitesVisibles &&
      (rect.x1 < limitesVisibles.x1 ||
        rect.x2 > limitesVisibles.x2 ||
        rect.y1 < limitesVisibles.y1 ||
        rect.y2 > limitesVisibles.y2)
    ) {
      continue;
    }

    if (ocupados.some((otro) => seSuperponen(rect, otro))) {
      continue;
    }

    elegidas.add(cand.id);
    ocupados.push(rect);
  }

  return elegidas;
}

// ---------------------------------------------------------------------------
// Capa de rumor (T-014)
// ---------------------------------------------------------------------------

/**
 * Tres tonos validados para daltonismo con todos los pares en pantalla (paleta categórica,
 * huecos 1–3) más gris para "sin dato". El DIFUSOR lleva además un anillo oscuro (codificación
 * secundaria), así que creer y difundir no dependen solo del color.
 */
export const COLORES_RUMOR = {
  cree: "#f47230",
  duda: "#00b894",
  rechaza: "#257de0",
  sinDato: "#cbd5e1",
} as const;

export const LEYENDA_RUMOR: {
  clave: keyof typeof COLORES_RUMOR;
  etiqueta: string;
}[] = [
  { clave: "cree", etiqueta: "Lo cree (anillo oscuro: lo difunde)" },
  { clave: "duda", etiqueta: "Duda" },
  { clave: "rechaza", etiqueta: "Lo rechaza" },
  { clave: "sinDato", etiqueta: "Sin dato (ignorante o expuesto)" },
];

export function colorRumor(estado: string | undefined): string {
  if (estado === "CREYENTE" || estado === "DIFUSOR") return COLORES_RUMOR.cree;
  if (estado === "DUDOSO") return COLORES_RUMOR.duda;
  if (estado === "RECHAZA") return COLORES_RUMOR.rechaza;
  return COLORES_RUMOR.sinDato;
}
