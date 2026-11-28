import { useEffect, useMemo, useRef, useState } from 'react';
import { marcaControl, mezclarFeed } from '../../estado/derivados';
import type { AccionVista, IntervencionVista } from '../../estado/vista';
import type { Accion } from '../../protocolo/tipos';
import { MAPA_POSTURAS_VISUALES } from '../../tema/posturas';

export interface PropsLiveFeed {
  acciones: AccionVista[];
  onSeleccionarAgente?: (id: string) => void;
  /** Intervenciones y eventos aplicados (M9B); se intercalan al inicio de su ronda. */
  intervenciones?: IntervencionVista[];
}

const MAX_ACCIONES_RENDER = 300;
const UMBRAL_FONDO_PX = 40;

export function LiveFeed({ acciones, onSeleccionarAgente, intervenciones = [] }: PropsLiveFeed) {
  const [filtroAgente, setFiltroAgente] = useState<string>('TODOS');
  const [filtroAccion, setFiltroAccion] = useState<'TODAS' | Accion>('TODAS');
  const listaRef = useRef<HTMLDivElement | null>(null);
  const seguirAlFinalRef = useRef<boolean>(true);

  const agentesDisponibles = useMemo(() => {
    const mapa = new Map<string, string>();
    for (const a of acciones) {
      mapa.set(a.agent_id, a.nombreAutor);
    }
    return [...mapa.entries()].sort((a, b) => a[1].localeCompare(b[1]));
  }, [acciones]);

  const accionesVisibles = useMemo(() => {
    const filtradas = acciones.filter((a) => {
      if (filtroAgente !== 'TODOS' && a.agent_id !== filtroAgente) {
        return false;
      }
      if (filtroAccion !== 'TODAS' && a.action !== filtroAccion) {
        return false;
      }
      return true;
    });
    return filtradas.slice(-MAX_ACCIONES_RENDER);
  }, [acciones, filtroAgente, filtroAccion]);

  const elementos = useMemo(() => {
    const intervencionesVisibles =
      filtroAccion !== 'TODAS'
        ? []
        : intervenciones.filter((i) => filtroAgente === 'TODOS' || i.agent_id === filtroAgente);
    const primeraRonda = accionesVisibles[0]?.round ?? 0;
    return mezclarFeed(
      accionesVisibles,
      intervencionesVisibles.filter((i) => i.round >= primeraRonda),
    );
  }, [accionesVisibles, intervenciones, filtroAgente, filtroAccion]);

  // Dónde dejó la lista el último desplazamiento automático.
  const posicionAutomaticaRef = useRef<number>(0);

  useEffect(() => {
    const el = listaRef.current;
    if (!el || !seguirAlFinalRef.current) {
      return;
    }
    el.scrollTop = el.scrollHeight;
    posicionAutomaticaRef.current = el.scrollTop;
  }, [elementos.length]);

  function manejarScroll() {
    const el = listaRef.current;
    if (!el) {
      return;
    }
    // El evento de un desplazamiento automático llega tarde: si entretanto se agregaron
    // publicaciones, la lista ya no está "en el fondo", pero el usuario no subió. Solo se deja
    // de seguir el final si la lista quedó por encima de donde la dejó el desplazamiento
    // automático, y se vuelve a seguir al bajar hasta el fondo.
    const distanciaAlFondo = el.scrollHeight - el.scrollTop - el.clientHeight;
    const subioElUsuario = el.scrollTop < posicionAutomaticaRef.current - 1;
    seguirAlFinalRef.current = distanciaAlFondo <= UMBRAL_FONDO_PX || !subioElUsuario;
    if (!seguirAlFinalRef.current) {
      posicionAutomaticaRef.current = Infinity;
    }
  }

  return (
    <div className="flex min-h-0 flex-1 flex-col gap-3">
      <div className="flex flex-wrap items-center gap-2">
        <select
          aria-label="Filtrar por agente"
          value={filtroAgente}
          onChange={(e) => setFiltroAgente(e.target.value)}
          className="min-w-0 flex-1 rounded-md border border-[var(--borde-suave)] bg-[var(--bg-elevado)] px-2 py-1 text-xs text-[var(--texto-principal)]"
        >
          <option value="TODOS">Todos los agentes</option>
          {agentesDisponibles.map(([id, nombre]) => (
            <option key={id} value={id}>
              {nombre}
            </option>
          ))}
        </select>

        <select
          aria-label="Filtrar por acción"
          value={filtroAccion}
          onChange={(e) => setFiltroAccion(e.target.value as 'TODAS' | Accion)}
          className="rounded-md border border-[var(--borde-suave)] bg-[var(--bg-elevado)] px-2 py-1 text-xs text-[var(--texto-principal)]"
        >
          <option value="TODAS">Todas las acciones</option>
          <option value="PUBLICAR">PUBLICAR</option>
          <option value="RESPONDER">RESPONDER</option>
          <option value="OBSERVAR">OBSERVAR</option>
        </select>
      </div>

      <div
        ref={listaRef}
        onScroll={manejarScroll}
        className="max-h-[460px] flex-1 overflow-y-auto pr-1"
      >
        {elementos.length === 0 ? (
          <p className="rounded-lg border border-dashed border-[var(--borde-suave)] bg-[var(--bg-elevado)] p-4 text-center text-xs text-[var(--texto-secundario)]">
            Sin publicaciones para los filtros seleccionados.
          </p>
        ) : (
          <ul className="flex flex-col gap-2.5" aria-label="Publicaciones de la simulación">
            {elementos.map((elemento) => {
              if (elemento.tipo === 'intervencion') {
                const i = elemento.intervencion;
                const esEvento = i.tipo === 'EVENTO_EXTERNO';
                return (
                  <li
                    key={elemento.clave}
                    data-testid="feed-intervencion"
                    className="rounded-lg border border-[var(--aviso-borde)] bg-[var(--aviso-bg)] px-3 py-2 text-xs text-[var(--aviso-texto)]"
                  >
                    <p className="font-semibold">
                      {esEvento ? '◆ Evento externo' : `⚑ Intervención ${i.intervention_id}`} · R
                      {i.round}
                      {i.origen === 'en_vivo' ? ' · en vivo' : ''}
                    </p>
                    <p className="mt-1 break-words leading-relaxed">{i.detalle}</p>
                  </li>
                );
              }
              const accion = elemento.accion;
              const marca = marcaControl(accion.controlado ?? undefined);
              const infoNueva = MAPA_POSTURAS_VISUALES[accion.new_stance];
              const infoAnterior = MAPA_POSTURAS_VISUALES[accion.old_stance];
              const cambioPostura = accion.old_stance !== accion.new_stance;
              const esObservar = accion.action === 'OBSERVAR';

              return (
                <li
                  key={elemento.clave}
                  className={
                    esObservar
                      ? 'rounded-lg border border-[var(--borde-suave)] bg-[var(--bg-pagina)] px-3 py-2 text-[var(--texto-secundario)]'
                      : 'rounded-lg border border-[var(--borde-suave)] bg-[var(--bg-elevado)] p-3'
                  }
                >
                  <div className="flex flex-wrap items-start justify-between gap-2">
                    <div className="min-w-0">
                      {onSeleccionarAgente ? (
                        <button
                          type="button"
                          onClick={() => onSeleccionarAgente(accion.agent_id)}
                          className="cursor-pointer break-words text-left text-sm font-semibold text-[var(--texto-principal)] hover:underline"
                        >
                          {accion.nombreAutor}
                        </button>
                      ) : (
                        <p className="break-words text-sm font-semibold text-[var(--texto-principal)]">
                          {accion.nombreAutor}
                        </p>
                      )}
                      <p className="text-xs text-[var(--texto-secundario)]">
                        {accion.rolAutor} · R{accion.round} · {accion.action}
                        {accion.nombreObjetivo ? ` → ${accion.nombreObjetivo}` : ''}
                      </p>
                    </div>

                    <span
                      className={`shrink-0 rounded-md px-2 py-0.5 text-xs font-medium ${infoNueva.claseCss}`}
                    >
                      {infoNueva.etiqueta}
                    </span>
                  </div>

                  {esObservar ? (
                    <p className="mt-1 text-xs italic text-[var(--texto-secundario)]">
                      Observa la conversación sin publicar.
                    </p>
                  ) : (
                    <p className="mt-2 break-words text-xs leading-relaxed text-[var(--texto-principal)]">
                      {accion.content}
                    </p>
                  )}

                  {(cambioPostura || accion.fallback || accion.repetida || marca) && (
                    <div className="mt-2 flex flex-wrap items-center gap-1.5 text-[11px]">
                      {cambioPostura && (
                        <span
                          data-testid="badge-cambio-postura"
                          className="rounded border border-[var(--borde-suave)] bg-[var(--bg-superficie)] px-2 py-0.5 font-medium text-[var(--texto-principal)]"
                        >
                          {infoAnterior.etiqueta} → {infoNueva.etiqueta}
                        </span>
                      )}
                      {accion.fallback && (
                        <span className="rounded border border-[var(--aviso-borde)] bg-[var(--aviso-bg)] px-1.5 py-0.5 text-[var(--aviso-texto)]">
                          Respaldo
                        </span>
                      )}
                      {marca && (
                        <span
                          className="rounded px-1.5 py-0.5 font-semibold text-white"
                          style={{ backgroundColor: marca.color }}
                        >
                          {marca.letra} · {marca.etiqueta}
                        </span>
                      )}
                      {accion.repetida && (
                        <span className="rounded border border-[var(--borde-suave)] bg-[var(--bg-superficie)] px-1.5 py-0.5 text-[var(--texto-secundario)]">
                          Repetida
                        </span>
                      )}
                    </div>
                  )}
                </li>
              );
            })}
          </ul>
        )}
      </div>
    </div>
  );
}
