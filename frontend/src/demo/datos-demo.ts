import type { AccionVista, EnlaceVista, NodoVista, ResumenRonda } from '../estado/vista';
import type { Accion, Postura, TipoRelacion } from '../protocolo/tipos';

export interface DatosDemo {
  nodosIniciales: NodoVista[];
  enlaces: EnlaceVista[];
  acciones: AccionVista[];
  resumenes: ResumenRonda[];
}

const POSTURAS_TODAS: readonly Postura[] = ['A_FAVOR', 'EN_CONTRA', 'NEUTRAL', 'ESCEPTICO'];

function calcularResumenRonda(ronda: number, nodos: readonly NodoVista[], duracionS: number): ResumenRonda {
  const conteo: Record<Postura, number> = {
    A_FAVOR: 0,
    EN_CONTRA: 0,
    NEUTRAL: 0,
    ESCEPTICO: 0,
  };
  for (const nodo of nodos) {
    conteo[nodo.postura] += 1;
  }
  const total = nodos.length || 1;
  const distribucion: Record<string, number> = {};
  for (const postura of POSTURAS_TODAS) {
    distribucion[postura] = conteo[postura] / total;
  }

  let entropia = 0;
  for (const postura of POSTURAS_TODAS) {
    const p = distribucion[postura] ?? 0;
    if (p > 0) {
      entropia -= p * Math.log2(p);
    }
  }
  entropia = entropia / Math.log2(4);

  const puntajes = nodos.map((n) => n.puntaje);
  const media = puntajes.reduce((acc, x) => acc + x, 0) / total;
  const varianza = puntajes.reduce((acc, x) => acc + (x - media) ** 2, 0) / total;

  return {
    round: ronda,
    distribucion,
    entropia: Number(entropia.toFixed(4)),
    varianza: Number(varianza.toFixed(4)),
    bimodalidad: Number((0.42 + ronda * 0.05).toFixed(3)),
    homogeneizacion: Number((0.18 + ronda * 0.04).toFixed(3)),
    coherencia: Number((0.88 - ronda * 0.02).toFixed(3)),
    duracion_s: duracionS,
  };
}

interface PasoGuion {
  round: number;
  agent_id: string;
  action: Accion;
  target_id: string | null;
  thought: string;
  content: string;
  new_stance: Postura;
  score: number;
  declared_stance: Postura;
  fallback?: boolean;
  repetida?: boolean;
}

const NODOS_MINERA_VALLE: readonly NodoVista[] = [
  {
    id: 'a01',
    nombre: 'Minera Andalí',
    rol: 'empresa minera',
    postura: 'A_FAVOR',
    puntaje: 0.9,
    influencia: 0.95,
    origen: 'extraido',
    respuestasRecibidas: 0,
    ultimoCambio: null,
  },
  {
    id: 'a02',
    nombre: 'Sindicato de Trabajadores Mineros del Sur',
    rol: 'sindicato',
    postura: 'A_FAVOR',
    puntaje: 0.75,
    influencia: 0.72,
    origen: 'extraido',
    respuestasRecibidas: 0,
    ultimoCambio: null,
  },
  {
    id: 'a03',
    nombre: 'Municipalidad de Quillahue',
    rol: 'municipio',
    postura: 'A_FAVOR',
    puntaje: 0.45,
    influencia: 0.84,
    origen: 'extraido',
    respuestasRecibidas: 0,
    ultimoCambio: null,
  },
  {
    id: 'a04',
    nombre: 'Junta Vecinal de Villa Alborada',
    rol: 'comunidad',
    postura: 'ESCEPTICO',
    puntaje: -0.1,
    influencia: 0.68,
    origen: 'extraido',
    respuestasRecibidas: 0,
    ultimoCambio: null,
  },
  {
    id: 'a05',
    nombre: 'Asociación de Regantes de Quillahue',
    rol: 'agricultores',
    postura: 'EN_CONTRA',
    puntaje: -0.85,
    influencia: 0.82,
    origen: 'extraido',
    respuestasRecibidas: 0,
    ultimoCambio: null,
  },
  {
    id: 'a06',
    nombre: 'Colectivo Defensa del Torcaza',
    rol: 'organización ambiental',
    postura: 'EN_CONTRA',
    puntaje: -0.9,
    influencia: 0.88,
    origen: 'extraido',
    respuestasRecibidas: 0,
    ultimoCambio: null,
  },
  {
    id: 'a07',
    nombre: 'Gobernación Regional de Costamar',
    rol: 'autoridad regional',
    postura: 'NEUTRAL',
    puntaje: 0.0,
    influencia: 0.9,
    origen: 'extraido',
    respuestasRecibidas: 0,
    ultimoCambio: null,
  },
  {
    id: 'a08',
    nombre: 'Diario El Observador del Valle',
    rol: 'prensa local',
    postura: 'NEUTRAL',
    puntaje: 0.0,
    influencia: 0.76,
    origen: 'extraido',
    respuestasRecibidas: 0,
    ultimoCambio: null,
  },
  {
    id: 'a09',
    nombre: 'Cooperativa Agrícola El Estero',
    rol: 'productores locales',
    postura: 'EN_CONTRA',
    puntaje: -0.65,
    influencia: 0.58,
    origen: 'inferido',
    respuestasRecibidas: 0,
    ultimoCambio: null,
  },
  {
    id: 'a10',
    nombre: 'Cámara de Comercio de Quillahue',
    rol: 'comercio local',
    postura: 'A_FAVOR',
    puntaje: 0.55,
    influencia: 0.62,
    origen: 'inferido',
    respuestasRecibidas: 0,
    ultimoCambio: null,
  },
  {
    id: 'a11',
    nombre: 'Centro de Salud Rural Alborada',
    rol: 'salud local',
    postura: 'NEUTRAL',
    puntaje: 0.1,
    influencia: 0.52,
    origen: 'inferido',
    respuestasRecibidas: 0,
    ultimoCambio: null,
  },
  {
    id: 'a12',
    nombre: 'Comité de Agua Potable Rural',
    rol: 'servicios básicos',
    postura: 'ESCEPTICO',
    puntaje: -0.25,
    influencia: 0.66,
    origen: 'inferido',
    respuestasRecibidas: 0,
    ultimoCambio: null,
  },
];

const ENLACES_MINERA_VALLE: readonly EnlaceVista[] = [
  { origen: 'a02', destino: 'a01', tipo: 'dependencia', peso: 0.8, sintetica: false },
  { origen: 'a03', destino: 'a01', tipo: 'dependencia', peso: 0.65, sintetica: false },
  { origen: 'a05', destino: 'a06', tipo: 'alianza', peso: 0.9, sintetica: false },
  { origen: 'a05', destino: 'a01', tipo: 'conflicto', peso: 0.85, sintetica: false },
  { origen: 'a06', destino: 'a01', tipo: 'conflicto', peso: 0.9, sintetica: false },
  { origen: 'a07', destino: 'a01', tipo: 'jerarquia', peso: 0.8, sintetica: false },
  { origen: 'a07', destino: 'a03', tipo: 'jerarquia', peso: 0.65, sintetica: false },
  { origen: 'a06', destino: 'a04', tipo: 'informacion', peso: 0.6, sintetica: false },
  { origen: 'a08', destino: 'a04', tipo: 'informacion', peso: 0.75, sintetica: false },
  { origen: 'a09', destino: 'a05', tipo: 'alianza', peso: 0.7, sintetica: false },
  { origen: 'a10', destino: 'a03', tipo: 'alianza', peso: 0.6, sintetica: false },
  { origen: 'a11', destino: 'a03', tipo: 'dependencia', peso: 0.65, sintetica: false },
  { origen: 'a11', destino: 'a04', tipo: 'informacion', peso: 0.55, sintetica: false },
  { origen: 'a12', destino: 'a05', tipo: 'alianza', peso: 0.7, sintetica: false },
  { origen: 'a12', destino: 'a04', tipo: 'informacion', peso: 0.65, sintetica: false },
  { origen: 'a08', destino: 'a07', tipo: 'informacion', peso: 0.4, sintetica: true },
  { origen: 'a10', destino: 'a02', tipo: 'informacion', peso: 0.35, sintetica: true },
  { origen: 'a09', destino: 'a12', tipo: 'informacion', peso: 0.3, sintetica: true },
];

const GUION_MINERA_VALLE: readonly PasoGuion[] = [
  // Ronda 1 (10 acciones)
  {
    round: 1,
    agent_id: 'a01',
    action: 'PUBLICAR',
    target_id: null,
    thought: 'Presentar los beneficios económicos y de empleo.',
    content: 'Quebrada Alta creará seiscientos empleos directos y financiará la ampliación del consultorio local.',
    new_stance: 'A_FAVOR',
    score: 0.9,
    declared_stance: 'A_FAVOR',
  },
  {
    round: 1,
    agent_id: 'a06',
    action: 'RESPONDER',
    target_id: 'a01',
    thought: 'Cuestionar el impacto sobre el río Torcaza.',
    content: 'Las promesas de compensación no resuelven el riesgo real de contaminar la cabecera del río Torcaza.',
    new_stance: 'EN_CONTRA',
    score: -0.9,
    declared_stance: 'EN_CONTRA',
  },
  {
    round: 1,
    agent_id: 'a04',
    action: 'PUBLICAR',
    target_id: null,
    thought: 'Expresar cautela en nombre de los vecinos.',
    content: 'En Villa Alborada pedimos mediciones independientes de agua y polvo antes de fijar postura.',
    new_stance: 'ESCEPTICO',
    score: -0.15,
    declared_stance: 'ESCEPTICO',
  },
  {
    round: 1,
    agent_id: 'a02',
    action: 'RESPONDER',
    target_id: 'a01',
    thought: 'Respaldar los empleos y pedir prioridad local.',
    content: 'Apoyamos el proyecto Quebrada Alta siempre que se garantice contratación prioritaria para trabajadores del valle.',
    new_stance: 'A_FAVOR',
    score: 0.78,
    declared_stance: 'A_FAVOR',
  },
  {
    round: 1,
    agent_id: 'a05',
    action: 'RESPONDER',
    target_id: 'a06',
    thought: 'Reforzar la alianza con el colectivo ambiental.',
    content: 'Los regantes nos sumamos a la convocatoria: sin agua limpia se pierden las cosechas de frutales.',
    new_stance: 'EN_CONTRA',
    score: -0.88,
    declared_stance: 'EN_CONTRA',
  },
  {
    round: 1,
    agent_id: 'a03',
    action: 'RESPONDER',
    target_id: 'a01',
    thought: 'Valorar el fondo pero pedir garantías.',
    content: 'El concejo municipal necesita el fondo para el consultorio, pero exigiremos plazos y garantías ambientales escritas.',
    new_stance: 'A_FAVOR',
    score: 0.42,
    declared_stance: 'A_FAVOR',
  },
  {
    round: 1,
    agent_id: 'a07',
    action: 'PUBLICAR',
    target_id: null,
    thought: 'Mantener postura técnica e institucional.',
    content: 'La Gobernación Regional de Costamar revisará el estudio de impacto ambiental con estricto apego técnico.',
    new_stance: 'NEUTRAL',
    score: 0.0,
    declared_stance: 'NEUTRAL',
  },
  {
    round: 1,
    agent_id: 'a08',
    action: 'RESPONDER',
    target_id: 'a04',
    thought: 'Cubrir la postura vecinal.',
    content: 'El Observador del Valle recoge la inquietud de Villa Alborada y abrirá espacio para todos los sectores.',
    new_stance: 'NEUTRAL',
    score: -0.02,
    declared_stance: 'NEUTRAL',
  },
  {
    round: 1,
    agent_id: 'a10',
    action: 'RESPONDER',
    target_id: 'a03',
    thought: 'Apoyar el dinamismo comercial.',
    content: 'El comercio local respalda la iniciativa: la inversión reactivará los servicios y caminos rurales.',
    new_stance: 'A_FAVOR',
    score: 0.58,
    declared_stance: 'A_FAVOR',
  },
  {
    round: 1,
    agent_id: 'a11',
    action: 'OBSERVAR',
    target_id: null,
    thought: 'Esperar definiciones sobre el consultorio y la salud respiratoria.',
    content: '',
    new_stance: 'NEUTRAL',
    score: 0.08,
    declared_stance: 'NEUTRAL',
  },

  // Ronda 2 (10 acciones, con cambios de postura)
  {
    round: 2,
    agent_id: 'a06',
    action: 'RESPONDER',
    target_id: 'a04',
    thought: 'Advertir a los vecinos sobre los sondajes.',
    content: 'Vecinos de Villa Alborada, revisemos juntos las observaciones técnicas sobre napas y polvo este sábado.',
    new_stance: 'EN_CONTRA',
    score: -0.92,
    declared_stance: 'EN_CONTRA',
  },
  {
    round: 2,
    agent_id: 'a12',
    action: 'RESPONDER',
    target_id: 'a04',
    thought: 'Alertar sobre el abastecimiento rural.',
    content: 'Los pozos de agua potable rural dependen de la misma cuenca; no podemos arriesgar el suministro.',
    new_stance: 'EN_CONTRA',
    score: -0.48,
    declared_stance: 'EN_CONTRA',
  },
  {
    round: 2,
    agent_id: 'a09',
    action: 'RESPONDER',
    target_id: 'a05',
    thought: 'Coordinar con los regantes.',
    content: 'La cooperativa agrícola respalda las acciones legales para proteger el caudal del río Torcaza.',
    new_stance: 'EN_CONTRA',
    score: -0.72,
    declared_stance: 'EN_CONTRA',
  },
  {
    round: 2,
    agent_id: 'a03',
    action: 'RESPONDER',
    target_id: 'a07',
    thought: 'Volverse más cauteloso ante las dudas técnicas.',
    content: 'Pedimos a la gobernación ampliar la consulta ciudadana antes de comprometernos con el cronograma minero.',
    new_stance: 'ESCEPTICO',
    score: 0.18,
    declared_stance: 'ESCEPTICO',
  },
  {
    round: 2,
    agent_id: 'a11',
    action: 'RESPONDER',
    target_id: 'a04',
    thought: 'Priorizar salud respiratoria sobre fondos inciertos.',
    content: 'Aunque necesitamos ampliar el consultorio, los riesgos de polvo en suspensión requieren estudios serios.',
    new_stance: 'ESCEPTICO',
    score: -0.18,
    declared_stance: 'ESCEPTICO',
  },
  {
    round: 2,
    agent_id: 'a01',
    action: 'RESPONDER',
    target_id: 'a05',
    thought: 'Asegurar recirculación de agua.',
    content: 'Quebrada Alta operará con circuito cerrado de agua y monitoreo público permanente del río Torcaza.',
    new_stance: 'A_FAVOR',
    score: 0.88,
    declared_stance: 'A_FAVOR',
  },
  {
    round: 2,
    agent_id: 'a02',
    action: 'RESPONDER',
    target_id: 'a10',
    thought: 'Sumar apoyo del comercio.',
    content: 'Con fiscalización seria, minería y agricultura pueden convivir y generar empleo estable en Quillahue.',
    new_stance: 'A_FAVOR',
    score: 0.74,
    declared_stance: 'A_FAVOR',
  },
  {
    round: 2,
    agent_id: 'a08',
    action: 'RESPONDER',
    target_id: 'a07',
    thought: 'Consultar a la autoridad por las versiones del pueblo.',
    content: 'Consultamos a la Gobernación de Costamar sobre las versiones que circulan acerca de los sondajes.',
    new_stance: 'NEUTRAL',
    score: -0.04,
    declared_stance: 'NEUTRAL',
  },
  {
    round: 2,
    agent_id: 'a07',
    action: 'OBSERVAR',
    target_id: null,
    thought: 'Recopilar antecedentes antes de pronunciarse.',
    content: '',
    new_stance: 'NEUTRAL',
    score: 0.0,
    declared_stance: 'NEUTRAL',
    fallback: true,
  },
  {
    round: 2,
    agent_id: 'a10',
    action: 'PUBLICAR',
    target_id: null,
    thought: 'Insistir en la oportunidad económica.',
    content: 'No dejemos pasar una inversión que mejoraría los caminos y la actividad comercial del valle.',
    new_stance: 'A_FAVOR',
    score: 0.54,
    declared_stance: 'A_FAVOR',
    repetida: true,
  },

  // Ronda 3 (10 acciones, cierre con varios cambios)
  {
    round: 3,
    agent_id: 'a04',
    action: 'RESPONDER',
    target_id: 'a06',
    thought: 'El riesgo hídrico inclina la balanza en Villa Alborada.',
    content: 'Tras escuchar al comité de agua potable y revisar los antecedentes, la mayoría en Villa Alborada rechaza la faena.',
    new_stance: 'EN_CONTRA',
    score: -0.46,
    declared_stance: 'EN_CONTRA',
  },
  {
    round: 3,
    agent_id: 'a07',
    action: 'RESPONDER',
    target_id: 'a01',
    thought: 'Solicitar pruebas adicionales por cautela.',
    content: 'Solicitamos a Minera Andalí entregar los respaldos completos de laboratorio de sus sondajes exploratorios.',
    new_stance: 'ESCEPTICO',
    score: -0.15,
    declared_stance: 'ESCEPTICO',
  },
  {
    round: 3,
    agent_id: 'a10',
    action: 'RESPONDER',
    target_id: 'a03',
    thought: 'Moderar el entusiasmo frente al conflicto social.',
    content: 'Sin licencia social ni claridad sobre el agua, la inversión podría estancarse; conviene revisar condiciones.',
    new_stance: 'NEUTRAL',
    score: 0.14,
    declared_stance: 'NEUTRAL',
  },
  {
    round: 3,
    agent_id: 'a05',
    action: 'RESPONDER',
    target_id: 'a12',
    thought: 'Consolidar el bloque por el agua.',
    content: 'Regantes y agua potable rural presentaremos un informe conjunto ante la autoridad regional.',
    new_stance: 'EN_CONTRA',
    score: -0.9,
    declared_stance: 'EN_CONTRA',
  },
  {
    round: 3,
    agent_id: 'a01',
    action: 'RESPONDER',
    target_id: 'a07',
    thought: 'Entregar documentación oficial.',
    content: 'Entregamos hoy todos los análisis certificados a la Gobernación de Costamar y desmentimos cualquier filtración.',
    new_stance: 'A_FAVOR',
    score: 0.85,
    declared_stance: 'A_FAVOR',
  },
  {
    round: 3,
    agent_id: 'a02',
    action: 'RESPONDER',
    target_id: 'a01',
    thought: 'Mantener respaldo al empleo local.',
    content: 'Celebramos la transparencia de los análisis; las familias mineras siguen esperando esta fuente laboral.',
    new_stance: 'A_FAVOR',
    score: 0.72,
    declared_stance: 'A_FAVOR',
  },
  {
    round: 3,
    agent_id: 'a03',
    action: 'RESPONDER',
    target_id: 'a11',
    thought: 'Alinear postura con salud rural.',
    content: 'El municipio no apoyará ningún permiso mientras no exista certeza técnica sobre la salud de los vecinos.',
    new_stance: 'ESCEPTICO',
    score: -0.05,
    declared_stance: 'ESCEPTICO',
  },
  {
    round: 3,
    agent_id: 'a09',
    action: 'RESPONDER',
    target_id: 'a12',
    thought: 'Apoyar el documento conjunto.',
    content: 'La cooperativa agrícola firma el petitorio para exigir auditoría externa independiente del río Torcaza.',
    new_stance: 'EN_CONTRA',
    score: -0.78,
    declared_stance: 'EN_CONTRA',
  },
  {
    round: 3,
    agent_id: 'a08',
    action: 'RESPONDER',
    target_id: 'a04',
    thought: 'Informar el giro de la junta vecinal.',
    content: 'Villa Alborada endurece su postura mientras la gobernación abre una nueva revisión técnica en Quillahue.',
    new_stance: 'NEUTRAL',
    score: -0.05,
    declared_stance: 'NEUTRAL',
  },
  {
    round: 3,
    agent_id: 'a11',
    action: 'OBSERVAR',
    target_id: null,
    thought: 'Aguardar los resultados certificados de la gobernación.',
    content: '',
    new_stance: 'ESCEPTICO',
    score: -0.2,
    declared_stance: 'ESCEPTICO',
  },
];

function compilarDemo(
  nodosBase: readonly NodoVista[],
  enlaces: readonly EnlaceVista[],
  pasos: readonly PasoGuion[],
): DatosDemo {
  const nodosIniciales = nodosBase.map((n) => ({ ...n }));
  const estadoActual = new Map(nodosBase.map((n) => [n.id, { ...n }]));
  const acciones: AccionVista[] = [];
  const resumenes: ResumenRonda[] = [];

  const rondasUnicas = [...new Set(pasos.map((p) => p.round))].sort((a, b) => a - b);
  let seq = 1;

  for (const ronda of rondasUnicas) {
    const pasosRonda = pasos.filter((p) => p.round === ronda);
    for (const paso of pasosRonda) {
      const autor = estadoActual.get(paso.agent_id);
      if (!autor) {
        continue;
      }
      const objetivo = paso.target_id ? estadoActual.get(paso.target_id) : undefined;
      const oldStance = autor.postura;
      autor.postura = paso.new_stance;
      autor.puntaje = paso.score;
      if (paso.action === 'RESPONDER' && objetivo) {
        objetivo.respuestasRecibidas += 1;
      }

      acciones.push({
        seq: seq++,
        round: paso.round,
        agent_id: paso.agent_id,
        action: paso.action,
        target_id: paso.target_id,
        thought: paso.thought,
        content: paso.content,
        old_stance: oldStance,
        new_stance: paso.new_stance,
        score: paso.score,
        declared_stance: paso.declared_stance,
        eventos_en_contexto: ronda === 3 ? ['Revisión técnica de sondajes'] : [],
        reintentos: 0,
        fallback: paso.fallback ?? false,
        repetida: paso.repetida ?? false,
        nombreAutor: autor.nombre,
        rolAutor: autor.rol,
        nombreObjetivo: objetivo ? objetivo.nombre : null,
      });
    }

    resumenes.push(calcularResumenRonda(ronda, [...estadoActual.values()], 14.5 + ronda * 1.2));
  }

  return {
    nodosIniciales,
    enlaces: enlaces.map((e) => ({ ...e })),
    acciones,
    resumenes,
  };
}

export const DEMO_MINERA_VALLE: DatosDemo = compilarDemo(
  NODOS_MINERA_VALLE,
  ENLACES_MINERA_VALLE,
  GUION_MINERA_VALLE,
);

const ROLES_SINTETICOS = [
  'comunidad',
  'agricultores',
  'empresa minera',
  'sindicato',
  'municipio',
  'organización ambiental',
  'prensa local',
  'autoridad regional',
] as const;

const TIPOS_RELACION: readonly TipoRelacion[] = [
  'alianza',
  'conflicto',
  'dependencia',
  'informacion',
  'jerarquia',
];

export function generarDemo(n: number): DatosDemo {
  const total = Math.max(4, Math.floor(n));
  const nodosBase: NodoVista[] = [];
  const enlaces: EnlaceVista[] = [];
  const adyacencia = new Map<string, string[]>();

  for (let i = 0; i < total; i++) {
    const id = `a${String(i + 1).padStart(2, '0')}`;
    const postura = POSTURAS_TODAS[i % POSTURAS_TODAS.length]!;
    const puntajeBase =
      postura === 'A_FAVOR'
        ? 0.7
        : postura === 'EN_CONTRA'
          ? -0.7
          : postura === 'ESCEPTICO'
            ? -0.2
            : 0.0;
    nodosBase.push({
      id,
      nombre: `Actor Sintético ${i + 1}`,
      rol: ROLES_SINTETICOS[i % ROLES_SINTETICOS.length]!,
      postura,
      puntaje: puntajeBase,
      influencia: Number((0.35 + ((i * 7) % 10) * 0.065).toFixed(2)),
      origen: i < 8 ? 'extraido' : 'inferido',
      respuestasRecibidas: 0,
      ultimoCambio: null,
    });
    adyacencia.set(id, []);
  }

  const pares = new Set<string>();
  const agregarEnlace = (i: number, j: number, sintetica: boolean) => {
    if (i === j) {
      return;
    }
    const a = nodosBase[i]!.id;
    const b = nodosBase[j]!.id;
    const clave = a < b ? `${a}-${b}` : `${b}-${a}`;
    if (pares.has(clave)) {
      return;
    }
    pares.add(clave);
    enlaces.push({
      origen: a,
      destino: b,
      tipo: TIPOS_RELACION[(i + j) % TIPOS_RELACION.length]!,
      peso: Number((0.4 + ((i + j) % 5) * 0.12).toFixed(2)),
      sintetica,
    });
    adyacencia.get(a)!.push(b);
    adyacencia.get(b)!.push(a);
  };

  // Ciclo base para garantizar conectividad (grado >= 2 para todos).
  for (let i = 0; i < total; i++) {
    agregarEnlace(i, (i + 1) % total, false);
  }
  // Cuerdas deterministas adicionales para mayor densidad.
  for (let i = 0; i < total; i += 2) {
    agregarEnlace(i, (i + 3) % total, i % 4 === 0);
  }

  const pasos: PasoGuion[] = [];
  for (let ronda = 1; ronda <= 3; ronda++) {
    for (let i = 0; i < total; i++) {
      const autor = nodosBase[i]!;
      const vecinos = adyacencia.get(autor.id) ?? [];
      const mod = (i + ronda) % 5;
      const esResponder = mod !== 0 && mod !== 4 && vecinos.length > 0;
      const esObservar = mod === 4;
      const targetId = esResponder ? vecinos[ronda % vecinos.length]! : null;
      const cambia = (i + ronda) % 4 === 0;
      const nuevaPostura = cambia
        ? POSTURAS_TODAS[(i + ronda) % POSTURAS_TODAS.length]!
        : autor.postura;
      const nuevoPuntaje =
        nuevaPostura === 'A_FAVOR'
          ? 0.65
          : nuevaPostura === 'EN_CONTRA'
            ? -0.65
            : nuevaPostura === 'ESCEPTICO'
              ? -0.2
              : 0.05;

      pasos.push({
        round: ronda,
        agent_id: autor.id,
        action: esObservar ? 'OBSERVAR' : esResponder ? 'RESPONDER' : 'PUBLICAR',
        target_id: targetId,
        thought: `Evaluación sintética de la ronda ${ronda}.`,
        content: esObservar
          ? ''
          : `Intervención de ${autor.nombre} en la ronda ${ronda} sobre el proyecto en el Valle de Quillahue.`,
        new_stance: nuevaPostura,
        score: nuevoPuntaje,
        declared_stance: nuevaPostura,
      });
    }
  }

  return compilarDemo(nodosBase, enlaces, pasos);
}
