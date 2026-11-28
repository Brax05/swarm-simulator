/**
 * Datos derivados del estado para la vista (T-014): rumores, marcas de control,
 * intervenciones en el feed y construcción de intervenciones desde el formulario.
 * Funciones puras, sin React.
 */
import type {
  ActitudPublicacion,
  EstadoRumor,
  Intervencion,
  ModoControl,
} from '../protocolo/tipos';
import type { AccionVista, ActualizacionRumorVista, IntervencionVista } from './vista';

// ---------------------------------------------------------------------------
// Rumores
// ---------------------------------------------------------------------------

export const ORDEN_ESTADOS_RUMOR: EstadoRumor[] = [
  'IGNORANTE',
  'EXPUESTO',
  'CREYENTE',
  'DIFUSOR',
  'DUDOSO',
  'RECHAZA',
];

const DESDE_ACTITUD: Record<ActitudPublicacion, EstadoRumor> = {
  afirma: 'DIFUSOR',
  duda: 'DUDOSO',
  desmiente: 'RECHAZA',
};

/**
 * Estado conocido de cada agente en un rumor hasta `hastaRonda` (inclusive).
 *
 * `RUMOR_UPDATE` trae los conteos por estado, pero no a quién corresponde cada uno. Lo que sí
 * permite saber por agente: quién publicó sobre el rumor (y con qué actitud) y quién pasó a
 * creerlo (destino de una arista de la cascada). Los demás quedan fuera del mapa: la vista los
 * muestra neutros. Las rondas posteriores pisan a las anteriores.
 */
export function estadosRumorPorAgente(
  actualizaciones: readonly ActualizacionRumorVista[],
  hastaRonda: number,
): Record<string, EstadoRumor> {
  const estados: Record<string, EstadoRumor> = {};
  const ordenadas = [...actualizaciones]
    .filter((u) => u.round <= hastaRonda)
    .sort((a, b) => a.round - b.round);
  for (const u of ordenadas) {
    for (const arista of u.aristas_nuevas ?? []) {
      if (estados[arista.destino] !== 'DIFUSOR') {
        estados[arista.destino] = 'CREYENTE';
      }
    }
    for (const p of u.publicaciones ?? []) {
      estados[p.agent_id] = DESDE_ACTITUD[p.actitud];
    }
  }
  return estados;
}

export interface AristaRumorVista {
  origen: string;
  destino: string;
  ronda: number;
}

/** Aristas de la cascada acumuladas hasta `hastaRonda`, en orden de ronda. */
export function aristasCascada(
  actualizaciones: readonly ActualizacionRumorVista[],
  hastaRonda: number,
): AristaRumorVista[] {
  return [...actualizaciones]
    .filter((u) => u.round <= hastaRonda)
    .sort((a, b) => a.round - b.round)
    .flatMap((u) =>
      (u.aristas_nuevas ?? []).map((a) => ({
        origen: a.origen,
        destino: a.destino,
        ronda: a.round,
      })),
    );
}

export interface PuntoAdopcion {
  ronda: number;
  adopcion: number;
  conteos: Record<EstadoRumor, number>;
}

/** Adopción (CREYENTE + DIFUSOR sobre el total) y conteos por ronda. */
export function adopcionPorRonda(
  actualizaciones: readonly ActualizacionRumorVista[],
): PuntoAdopcion[] {
  return [...actualizaciones]
    .sort((a, b) => a.round - b.round)
    .map((u) => {
      const conteos = Object.fromEntries(
        ORDEN_ESTADOS_RUMOR.map((e) => [e, u.estados[e] ?? 0]),
      ) as Record<EstadoRumor, number>;
      const total = ORDEN_ESTADOS_RUMOR.reduce((suma, e) => suma + conteos[e], 0);
      return {
        ronda: u.round,
        adopcion: total > 0 ? (conteos.CREYENTE + conteos.DIFUSOR) / total : 0,
        conteos,
      };
    });
}

// ---------------------------------------------------------------------------
// Marcas de control
// ---------------------------------------------------------------------------

export interface MarcaControl {
  letra: string;
  etiqueta: string;
  color: string;
}

export const MARCAS_CONTROL: Record<ModoControl, MarcaControl> = {
  GUION: { letra: 'G', etiqueta: 'Títere (guion)', color: '#7c3aed' },
  DIRECTIVA: { letra: 'D', etiqueta: 'Agenda oculta', color: '#db2777' },
  FANATICO: { letra: 'F', etiqueta: 'Fanático', color: '#0f172a' },
};

export function marcaControl(modo: string | undefined): MarcaControl | null {
  return modo && modo in MARCAS_CONTROL ? MARCAS_CONTROL[modo as ModoControl] : null;
}

// ---------------------------------------------------------------------------
// Feed con intervenciones
// ---------------------------------------------------------------------------

export type ElementoFeed =
  | { tipo: 'accion'; clave: string; accion: AccionVista }
  | { tipo: 'intervencion'; clave: string; intervencion: IntervencionVista };

/**
 * Acciones e intervenciones en un solo orden: cada intervención va antes de la primera acción
 * de su ronda (se aplica al inicio de la ronda, antes de los turnos).
 */
export function mezclarFeed(
  acciones: readonly AccionVista[],
  intervenciones: readonly IntervencionVista[],
): ElementoFeed[] {
  const pendientes = [...intervenciones].sort((a, b) => a.round - b.round);
  const resultado: ElementoFeed[] = [];
  let n = 0;
  const agregarIntervencion = (intervencion: IntervencionVista) => {
    resultado.push({
      tipo: 'intervencion',
      clave: `i-${intervencion.intervention_id}-${n}`,
      intervencion,
    });
    n += 1;
  };
  for (const accion of acciones) {
    let siguiente = pendientes[0];
    while (siguiente !== undefined && siguiente.round <= accion.round) {
      agregarIntervencion(siguiente);
      pendientes.shift();
      siguiente = pendientes[0];
    }
    resultado.push({ tipo: 'accion', clave: `a-${accion.seq}`, accion });
  }
  pendientes.forEach(agregarIntervencion);
  return resultado;
}

// ---------------------------------------------------------------------------
// Formulario de intervenciones
// ---------------------------------------------------------------------------

export type TipoIntervencion = Intervencion['tipo'];

export interface FormularioIntervencion {
  tipo: TipoIntervencion;
  agente: string;
  modo: ModoControl;
  directiva: string;
  xFijo: string;
  accion: 'PUBLICAR' | 'RESPONDER';
  objetivo: string;
  contenido: string;
  rumorId: string;
  actitudRumor: ActitudPublicacion;
  puntaje: string;
  recuerdo: string;
  rumorTexto: string;
  rumorVeracidad: 'falso' | 'verdadero' | 'no_verificable';
  rumorDireccion: number;
  rumorFuerza: number;
}

export const FORMULARIO_VACIO: FormularioIntervencion = {
  tipo: 'CONTROLAR',
  agente: '',
  modo: 'GUION',
  directiva: '',
  xFijo: '',
  accion: 'PUBLICAR',
  objetivo: '',
  contenido: '',
  rumorId: '',
  actitudRumor: 'afirma',
  puntaje: '',
  recuerdo: '',
  rumorTexto: '',
  rumorVeracidad: 'falso',
  rumorDireccion: -0.6,
  rumorFuerza: 0.5,
};

export type ResultadoFormulario =
  | { ok: true; intervencion: Intervencion }
  | {
      ok: false;
      errores: Partial<Record<keyof FormularioIntervencion, string>>;
    };

function numero(texto: string): number | null {
  if (texto.trim() === '') return null;
  const valor = Number(texto.replace(',', '.'));
  return Number.isFinite(valor) ? valor : Number.NaN;
}

/**
 * Valida con las mismas reglas que el backend y arma la intervención. La ronda es 1: el
 * servidor la reemplaza por la siguiente a la actual (las intervenciones en vivo rigen desde la
 * ronda siguiente).
 */
export function construirIntervencion(
  f: FormularioIntervencion,
  idRumorNuevo: string,
): ResultadoFormulario {
  const errores: Partial<Record<keyof FormularioIntervencion, string>> = {};
  const necesitaAgente = f.tipo !== 'CREAR_RUMOR';
  if (necesitaAgente && !f.agente) errores.agente = 'Elige un agente o un selector.';

  if (f.tipo === 'CONTROLAR') {
    if (f.modo === 'DIRECTIVA' && f.directiva.trim().length < 5) {
      errores.directiva = 'La agenda oculta necesita al menos 5 caracteres.';
    }
    const x = numero(f.xFijo);
    if (f.modo === 'FANATICO' && x !== null && (Number.isNaN(x) || x < -1 || x > 1)) {
      errores.xFijo = 'El puntaje fijo va de −1 a 1.';
    }
    if (Object.keys(errores).length) return { ok: false, errores };
    return {
      ok: true,
      intervencion: {
        tipo: 'CONTROLAR',
        ronda: 1,
        agente: f.agente,
        modo: f.modo,
        directiva: f.modo === 'DIRECTIVA' ? f.directiva.trim() : null,
        x_fijo: f.modo === 'FANATICO' ? x : null,
      },
    };
  }
  if (f.tipo === 'LIBERAR') {
    if (Object.keys(errores).length) return { ok: false, errores };
    return {
      ok: true,
      intervencion: { tipo: 'LIBERAR', ronda: 1, agente: f.agente },
    };
  }
  if (f.tipo === 'PUBLICACION_GUIONADA') {
    if (!f.contenido.trim()) errores.contenido = 'Escribe lo que publicará el títere.';
    if (f.accion === 'RESPONDER' && !f.objetivo)
      errores.objetivo = 'Responder exige un destinatario.';
    if (Object.keys(errores).length) return { ok: false, errores };
    return {
      ok: true,
      intervencion: {
        tipo: 'PUBLICACION_GUIONADA',
        ronda: 1,
        agente: f.agente,
        accion: f.accion,
        objetivo: f.accion === 'RESPONDER' ? f.objetivo : null,
        contenido: f.contenido.trim(),
        rumor_id: f.rumorId || null,
        actitud_rumor: f.rumorId ? f.actitudRumor : 'afirma',
      },
    };
  }
  if (f.tipo === 'IMPLANTE') {
    const puntaje = numero(f.puntaje);
    if (puntaje === null && f.recuerdo.trim() === '') {
      errores.puntaje = 'Un implante necesita un puntaje, un recuerdo o ambos.';
    }
    if (puntaje !== null && (Number.isNaN(puntaje) || puntaje < -1 || puntaje > 1)) {
      errores.puntaje = 'El puntaje va de −1 a 1.';
    }
    if (f.recuerdo.trim() !== '' && f.recuerdo.trim().length < 5) {
      errores.recuerdo = 'El recuerdo necesita al menos 5 caracteres.';
    }
    if (Object.keys(errores).length) return { ok: false, errores };
    return {
      ok: true,
      intervencion: {
        tipo: 'IMPLANTE',
        ronda: 1,
        agente: f.agente,
        puntaje,
        recuerdo: f.recuerdo.trim() || null,
      },
    };
  }
  // CREAR_RUMOR
  if (f.rumorTexto.trim().length < 5)
    errores.rumorTexto = 'El rumor necesita al menos 5 caracteres.';
  if (Object.keys(errores).length) return { ok: false, errores };
  return {
    ok: true,
    intervencion: {
      tipo: 'CREAR_RUMOR',
      ronda: 1,
      rumor: {
        id: idRumorNuevo,
        texto: f.rumorTexto.trim(),
        veracidad: f.rumorVeracidad,
        direccion: f.rumorDireccion,
        fuerza: f.rumorFuerza,
      },
    },
  };
}

/** Siguiente id libre de rumor: r1, r2… */
export function siguienteIdRumor(existentes: readonly string[]): string {
  let n = 1;
  while (existentes.includes(`r${n}`)) n += 1;
  return `r${n}`;
}

export const SELECTORES_AGENTE: { valor: string; etiqueta: string }[] = [
  { valor: 'mas_central', etiqueta: 'El más central de la red' },
  { valor: 'menos_central', etiqueta: 'El más periférico' },
  { valor: 'mas_influyente', etiqueta: 'El más influyente' },
  { valor: 'menos_influyente', etiqueta: 'El menos influyente' },
  { valor: 'institucional', etiqueta: 'El actor institucional más central' },
];

/** Texto del rumor, tomado del detalle de la intervención que lo creó ("Rumor r1 (falso): «…»"). */
export function textoRumor(
  id: string,
  intervenciones: readonly IntervencionVista[],
): string | null {
  const creacion = intervenciones.find(
    (i) => i.tipo === 'CREAR_RUMOR' && i.detalle.startsWith(`Rumor ${id} `),
  );
  const coincidencia = creacion?.detalle.match(/«(.+)»/);
  return coincidencia?.[1] ?? null;
}
