import { MAPA_POSTURAS_VISUALES, type PosturaVisual } from '../../tema/posturas';

interface TarjetaEjemplo {
  id: string;
  autor: string;
  rol: string;
  accion: string;
  postura: PosturaVisual;
  contenido: string;
}

const TARJETAS_EJEMPLO: readonly TarjetaEjemplo[] = [
  {
    id: 'ej-1',
    autor: 'Minera Andalí',
    rol: 'empresa minera',
    accion: 'PUBLICAR',
    postura: 'A_FAVOR',
    contenido:
      'El proyecto Quebrada Alta contempla seiscientos empleos directos y un fondo anual de compensación para el consultorio local.',
  },
  {
    id: 'ej-2',
    autor: 'Colectivo Defensa del Torcaza',
    rol: 'organización ambiental',
    accion: 'RESPONDER',
    postura: 'EN_CONTRA',
    contenido:
      'Convocamos a un taller abierto este sábado para revisar el impacto del proyecto sobre el caudal del río Torcaza.',
  },
  {
    id: 'ej-3',
    autor: 'Junta Vecinal de Villa Alborada',
    rol: 'comunidad',
    accion: 'PUBLICAR',
    postura: 'ESCEPTICO',
    contenido:
      'Valoramos las propuestas de empleo, pero pedimos mediciones independientes de agua y polvo antes de fijar postura.',
  },
];

export function PanelFeed() {
  return (
    <aside
      aria-labelledby="titulo-panel-feed"
      className="flex min-w-0 flex-col rounded-xl border border-[var(--borde-suave)] bg-[var(--bg-superficie)] p-4"
    >
      <div className="flex items-center justify-between gap-2 border-b border-[var(--borde-suave)] pb-3">
        <h2 id="titulo-panel-feed" className="text-sm font-semibold">
          Feed en vivo
        </h2>
        <span className="text-xs text-[var(--texto-secundario)]">3 ejemplos</span>
      </div>

      <ul className="mt-3 flex flex-col gap-3" aria-label="Publicaciones de ejemplo">
        {TARJETAS_EJEMPLO.map((tarjeta) => {
          const infoPostura = MAPA_POSTURAS_VISUALES[tarjeta.postura];
          return (
            <li
              key={tarjeta.id}
              className="rounded-lg border border-[var(--borde-suave)] bg-[var(--bg-elevado)] p-3"
            >
              <div className="flex flex-wrap items-start justify-between gap-2">
                <div className="min-w-0">
                  <p className="break-words text-sm font-semibold text-[var(--texto-principal)]">
                    {tarjeta.autor}
                  </p>
                  <p className="text-xs text-[var(--texto-secundario)]">
                    {tarjeta.rol} · {tarjeta.accion}
                  </p>
                </div>

                <span
                  className={`shrink-0 rounded-md px-2 py-0.5 text-xs font-medium ${infoPostura.claseCss}`}
                >
                  {infoPostura.etiqueta}
                </span>
              </div>

              <p className="mt-2 break-words text-xs leading-relaxed text-[var(--texto-principal)]">
                {tarjeta.contenido}
              </p>
            </li>
          );
        })}
      </ul>
    </aside>
  );
}
