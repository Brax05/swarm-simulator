import type { EscenarioDisponible, SimulacionGuardada } from '../componentes/consola/ControlConsole';
import type { EventoMarcado } from '../componentes/metricas/MetricsPanel';
import type { FinalReport } from '../protocolo/tipos';

export const ESCENARIOS_DEMO: readonly EscenarioDisponible[] = [
  {
    id: 'minera_valle',
    titulo: 'Proyecto minero en el Valle de Quillahue',
    texto:
      'La empresa Minera Andalí presentó ante la Gobernación Regional de Costamar el estudio de impacto ambiental para construir la faena de cobre Quebrada Alta en la cabecera del Valle de Quillahue. La compañía promete crear seiscientos empleos directos, pavimentar los caminos rurales y entregar un fondo anual de compensación a la Municipalidad de Quillahue, mientras la Asociación de Regantes de Quillahue y el Colectivo Defensa del Torcaza advierten riesgos para el caudal del río Torcaza.',
  },
  {
    id: 'reforma_universidad',
    titulo: 'Reforma curricular en la Universidad del Pacífico Norte',
    texto:
      'La Rectoría de la Universidad del Pacífico Norte anunció un plan para reducir la duración formal de sus carreras de ingeniería de seis a cuatro años y reemplazar parte de los ramos teóricos por prácticas tempranas en empresas aliadas del Consejo de Empleadores del Norte, enfrentando el rechazo de la Federación de Estudiantes de la UPN y la Asociación de Docentes de Ciencias Básicas.',
  },
  {
    id: 'huelga_reparto',
    titulo: 'Paro de repartidores en Puerto Brisa',
    texto:
      'El Colectivo de Repartidores Unidos inició un paro indefinido en Puerto Brisa para exigir a la plataforma TramoExpress una tarifa mínima por kilómetro y un seguro contra accidentes viales, generando pérdidas en el Gremio de Restaurantes de Puerto Brisa y opiniones divididas en la Comunidad de Clientes Habituales.',
  },
];

export const MODELOS_DEMO: readonly string[] = ['qwen2.5:3b', 'qwen2.5:7b'];

export const SIMULACIONES_GUARDADAS_DEMO: readonly SimulacionGuardada[] = [
  {
    run_id: '2026-11-28T11-40-12_a4c9',
    creado_en: '2026-11-28 11:40 UTC',
    estado: 'completada',
    eventos: 108,
  },
  {
    run_id: '2026-11-28T10-15-03_f18b',
    creado_en: '2026-11-28 10:15 UTC',
    estado: 'completada',
    eventos: 64,
  },
];

export const EVENTOS_MARCADOS_DEMO: readonly EventoMarcado[] = [
  {
    ronda: 2,
    texto: 'Revisión hídrica',
  },
];

export const INFORME_FINAL_DEMO: FinalReport = {
  aviso:
    'Simulación ejecutada con agentes sintéticos locales: las opiniones generadas reproducen patrones lingüísticos del modelo y no representan a comunidades reales ni constituyen predicción social.',
  resumen:
    'A lo largo de las tres rondas en el Valle de Quillahue se consolidaron dos bloques contrapuestos en torno a la seguridad hídrica del río Torcaza frente a la promesa de empleo minero. La cautela inicial de los actores intermedios se desplazó hacia el escepticismo y el rechazo tras sumarse las alertas del comité de agua potable rural y abrirse una revisión técnica regional.',
  consensos: [
    'Necesidad de contar con mediciones hídricas y de calidad del aire auditadas por organismos independientes.',
    'Reconocimiento transversal de las carencias de infraestructura en el consultorio rural de Quillahue.',
  ],
  lideres: [
    {
      agent_id: 'a06',
      motivo:
        'Articuló la alianza con los regantes y movilizó la postura de la junta vecinal mediante argumentos sobre la cabecera de cuenca.',
    },
    {
      agent_id: 'a01',
      motivo:
        'Sostuvo la cohesión del bloque favorable vinculando empleo local y aportes directos al municipio.',
    },
  ],
  puntos_inflexion: [
    {
      round: 2,
      descripcion:
        'La Municipalidad de Quillahue y el Centro de Salud Rural pasaron a postura escéptica al priorizar garantías sanitarias.',
    },
    {
      round: 3,
      descripcion:
        'La Junta Vecinal de Villa Alborada giró hacia el rechazo tras ponderar el riesgo sobre los pozos de agua potable rural.',
    },
  ],
  limitaciones: [
    'Población acotada a 12 actores y horizonte corto de 3 rondas de demostración.',
    'Parámetros de susceptibilidad, terquedad y apertura fijados por diseño, sin calibración empírica.',
  ],
};
