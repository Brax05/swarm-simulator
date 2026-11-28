export type PosturaVisual = 'A_FAVOR' | 'EN_CONTRA' | 'NEUTRAL' | 'ESCEPTICO';

export interface InfoPosturaVisual {
  clave: PosturaVisual;
  etiqueta: string;
  bordeDescripcion: string;
  claseCss: string;
}

export const POSTURAS_VISUALES: readonly InfoPosturaVisual[] = [
  {
    clave: 'A_FAVOR',
    etiqueta: 'A favor',
    bordeDescripcion: 'borde continuo',
    claseCss: 'postura-a-favor',
  },
  {
    clave: 'EN_CONTRA',
    etiqueta: 'En contra',
    bordeDescripcion: 'borde doble',
    claseCss: 'postura-en-contra',
  },
  {
    clave: 'NEUTRAL',
    etiqueta: 'Neutral',
    bordeDescripcion: 'borde punteado',
    claseCss: 'postura-neutral',
  },
  {
    clave: 'ESCEPTICO',
    etiqueta: 'Escéptico',
    bordeDescripcion: 'borde discontinuo',
    claseCss: 'postura-esceptico',
  },
] as const;

export const MAPA_POSTURAS_VISUALES: Record<PosturaVisual, InfoPosturaVisual> = {
  A_FAVOR: POSTURAS_VISUALES[0]!,
  EN_CONTRA: POSTURAS_VISUALES[1]!,
  NEUTRAL: POSTURAS_VISUALES[2]!,
  ESCEPTICO: POSTURAS_VISUALES[3]!,
};
