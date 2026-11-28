/// <reference types="vite/client" />
import { useCallback, useEffect, useMemo, useRef, useState } from 'react';
import ForceGraph2D, {
  type ForceGraphMethods,
  type LinkObject,
  type NodeObject,
} from 'react-force-graph-2d';
import { marcaControl, type AristaRumorVista } from '../../estado/derivados';
import type { AccionVista, EnlaceVista, NodoVista } from '../../estado/vista';
import {
  alfaHalo,
  colorRumor,
  estiloPostura,
  etiquetasSinColision,
  etiquetasVisibles,
  radioNodo,
  truncarEtiqueta,
  type CandidataEtiqueta,
  type Rectangulo,
} from './logicaGrafo';

export interface PropsNetworkGraph {
  nodos: NodoVista[];
  enlaces: EnlaceVista[];
  ultimaAccion: AccionVista | null;
  seleccionado: string | null;
  onSeleccionar: (id: string | null) => void;
  /** Agente → modo de control (GUION, DIRECTIVA, FANATICO), para su marca. */
  controlados?: Record<string, string>;
  /** Si hay un rumor elegido: estado conocido de cada agente y aristas de la cascada. */
  capaRumor?: CapaRumor | null;
}

export interface CapaRumor {
  estados: Record<string, string>;
  aristas: AristaRumorVista[];
}

type NodoGrafo = NodeObject<NodoVista>;

interface EnlaceInterno {
  source: string | NodoGrafo;
  target: string | NodoGrafo;
  origen: string;
  destino: string;
  peso: number;
  tipo: EnlaceVista['tipo'];
  sintetica?: boolean;
}

type EnlaceGrafo = LinkObject<NodoVista, EnlaceInterno>;

interface CandidataRender extends CandidataEtiqueta {
  nodo: NodoGrafo;
  texto: string;
}

function extraerIdExtremo(extremo: string | number | NodoGrafo | undefined): string {
  if (typeof extremo === 'string') {
    return extremo;
  }
  if (typeof extremo === 'number') {
    return String(extremo);
  }
  return extremo?.id !== undefined ? String(extremo.id) : '';
}

export function NetworkGraph({
  nodos,
  enlaces,
  ultimaAccion,
  seleccionado,
  onSeleccionar,
  controlados,
  capaRumor = null,
}: PropsNetworkGraph) {
  const contenedorRef = useRef<HTMLDivElement | null>(null);
  const fgRef = useRef<ForceGraphMethods<NodoGrafo, EnlaceGrafo> | undefined>(undefined);
  const [dimensiones, setDimensiones] = useState({ ancho: 640, alto: 400 });
  const [hoverId, setHoverId] = useState<string | null>(null);
  const [fps, setFps] = useState<number | null>(null);
  const ultimoSeqAnimadoRef = useRef<number | null>(null);

  // Anillo del difusor con el color de texto del tema: oscuro en claro, claro en oscuro.
  const colorAnilloRef = useRef<string>('#0f172a');
  useEffect(() => {
    if (typeof window === 'undefined' || typeof window.matchMedia !== 'function') return;
    const leer = () => {
      const valor = getComputedStyle(document.documentElement)
        .getPropertyValue('--texto-principal')
        .trim();
      colorAnilloRef.current = valor || '#0f172a';
    };
    leer();
    const consulta = window.matchMedia('(prefers-color-scheme: dark)');
    consulta.addEventListener('change', leer);
    return () => consulta.removeEventListener('change', leer);
  }, []);

  const graphDataRef = useRef<{ nodes: NodoGrafo[]; links: EnlaceGrafo[] }>({
    nodes: [],
    links: [],
  });
  const firmaTopologiaRef = useRef<string>('');
  const cantidadNodosRef = useRef<number>(0);
  const pendienteZoomRef = useRef<boolean>(true);

  const firmaTopologia = useMemo(() => {
    const idsNodos = nodos.map((n) => n.id).join(',');
    const idsEnlaces = enlaces.map((e) => `${e.origen}-${e.destino}`).join(',');
    return `${idsNodos}|${idsEnlaces}`;
  }, [nodos, enlaces]);

  const graphData = useMemo(() => {
    if (firmaTopologia !== firmaTopologiaRef.current) {
      firmaTopologiaRef.current = firmaTopologia;
      graphDataRef.current = {
        nodes: nodos.map((n) => ({ ...n })),
        links: enlaces.map((e) => ({
          ...e,
          source: e.origen,
          target: e.destino,
        })),
      };
    } else {
      const porId = new Map(nodos.map((n) => [n.id, n]));
      for (const nodoActual of graphDataRef.current.nodes) {
        const actualizado = porId.get(String(nodoActual.id));
        if (actualizado) {
          nodoActual.postura = actualizado.postura;
          nodoActual.puntaje = actualizado.puntaje;
          nodoActual.influencia = actualizado.influencia;
          nodoActual.respuestasRecibidas = actualizado.respuestasRecibidas;
          nodoActual.ultimoCambio = actualizado.ultimoCambio;
        }
      }
    }
    return graphDataRef.current;
  }, [nodos, enlaces, firmaTopologia]);

  const visibles = useMemo(() => etiquetasVisibles(nodos, hoverId), [nodos, hoverId]);

  const nodoHover = useMemo(
    () => (hoverId ? nodos.find((n) => n.id === hoverId) ?? null : null),
    [nodos, hoverId],
  );

  // Observar dimensiones reales del contenedor acotado.
  useEffect(() => {
    const el = contenedorRef.current;
    if (!el || typeof ResizeObserver === 'undefined') {
      return;
    }
    const actualizar = () => {
      const rect = el.getBoundingClientRect();
      if (rect.width > 0 && rect.height > 0) {
        const nuevoAncho = Math.floor(rect.width);
        const nuevoAlto = Math.floor(rect.height);
        setDimensiones((prev) => {
          if (Math.abs(prev.ancho - nuevoAncho) > 24 || Math.abs(prev.alto - nuevoAlto) > 24) {
            pendienteZoomRef.current = true;
          }
          return prev.ancho === nuevoAncho && prev.alto === nuevoAlto
            ? prev
            : { ancho: nuevoAncho, alto: nuevoAlto };
        });
      }
    };
    actualizar();
    const obs = new ResizeObserver(actualizar);
    obs.observe(el);
    return () => obs.disconnect();
  }, []);

  // Ajustar fuerzas y encuadrar cuando cambia la cantidad de nodos (no en acciones normales).
  useEffect(() => {
    if (nodos.length === 0) {
      cantidadNodosRef.current = 0;
      return;
    }
    if (nodos.length !== cantidadNodosRef.current) {
      cantidadNodosRef.current = nodos.length;
      pendienteZoomRef.current = true;
      const charge = fgRef.current?.d3Force('charge') as
        | { strength?: (val: number) => void }
        | undefined;
      charge?.strength?.(-160);
      const timer = window.setTimeout(() => {
        fgRef.current?.zoomToFit(400, 40);
      }, 180);
      return () => window.clearTimeout(timer);
    }
  }, [nodos.length]);

  // Re-encuadrar suavemente solo si cambió el tamaño del contenedor (ej. 1280px <-> 400px).
  useEffect(() => {
    if (!pendienteZoomRef.current || nodos.length === 0) {
      return;
    }
    const timer = window.setTimeout(() => {
      if (pendienteZoomRef.current) {
        fgRef.current?.zoomToFit(400, 40);
      }
    }, 120);
    return () => window.clearTimeout(timer);
  }, [dimensiones.ancho, dimensiones.alto, nodos.length]);

  const manejarEngineStop = useCallback(() => {
    if (pendienteZoomRef.current && graphDataRef.current.nodes.length > 0) {
      pendienteZoomRef.current = false;
      fgRef.current?.zoomToFit(400, 40);
    }
  }, []);

  // Emite partícula al llegar una nueva acción RESPONDER sobre un enlace existente.
  useEffect(() => {
    if (!ultimaAccion || ultimaAccion.seq === ultimoSeqAnimadoRef.current) {
      return;
    }
    ultimoSeqAnimadoRef.current = ultimaAccion.seq;

    if (ultimaAccion.action !== 'RESPONDER' || !ultimaAccion.target_id) {
      return;
    }

    const origen = ultimaAccion.agent_id;
    const destino = ultimaAccion.target_id;
    const enlace = graphDataRef.current.links.find((l) => {
      const s = extraerIdExtremo(l.source);
      const t = extraerIdExtremo(l.target);
      return (s === origen && t === destino) || (s === destino && t === origen);
    });

    if (enlace) {
      fgRef.current?.emitParticle(enlace);
    }
  }, [ultimaAccion]);

  // Medición discreta de FPS (promedio móvil de 1 s) solo en desarrollo.
  useEffect(() => {
    if (!import.meta.env.DEV) {
      return;
    }
    let activo = true;
    let rafId = 0;
    const marcas: number[] = [];

    const tick = (ahora: number) => {
      if (!activo) {
        return;
      }
      marcas.push(ahora);
      const limite = ahora - 1000;
      while (marcas.length > 0 && (marcas[0] ?? 0) < limite) {
        marcas.shift();
      }
      setFps(marcas.length);
      rafId = window.requestAnimationFrame(tick);
    };

    rafId = window.requestAnimationFrame(tick);
    return () => {
      activo = false;
      window.cancelAnimationFrame(rafId);
    };
  }, []);

  const dibujarNodo = useCallback(
    (nodo: NodoGrafo, ctx: CanvasRenderingContext2D, globalScale: number) => {
      const x = nodo.x ?? 0;
      const y = nodo.y ?? 0;
      const escala = Math.max(0.25, globalScale);
      const radio = radioNodo(nodo.respuestasRecibidas) / Math.sqrt(escala);
      const estilo = estiloPostura(nodo.postura);
      const estadoRumor = capaRumor ? capaRumor.estados[String(nodo.id)] : undefined;
      const relleno = capaRumor ? colorRumor(estadoRumor) : estilo.relleno;
      const ahora = performance.now();
      const alfa = alfaHalo(nodo.ultimoCambio, ahora);

      ctx.save();

      if (alfa > 0) {
        const progreso = 1 - alfa;
        const radioHalo = radio + (4 + progreso * 14) / escala;
        ctx.beginPath();
        ctx.arc(x, y, radioHalo, 0, Math.PI * 2);
        ctx.strokeStyle = estilo.relleno;
        ctx.globalAlpha = alfa * 0.85;
        ctx.lineWidth = 2.5 / escala;
        ctx.setLineDash([]);
        ctx.stroke();
        ctx.globalAlpha = 1;
      }

      ctx.beginPath();
      ctx.arc(x, y, radio, 0, Math.PI * 2);
      ctx.fillStyle = relleno;
      ctx.fill();

      ctx.strokeStyle = estilo.borde;
      ctx.lineWidth = 2 / escala;
      ctx.setLineDash(estilo.dash.map((d) => d / escala));
      ctx.stroke();

      if (estilo.doble) {
        ctx.beginPath();
        ctx.arc(x, y, Math.max(1.5 / escala, radio - 2.5 / escala), 0, Math.PI * 2);
        ctx.setLineDash([]);
        ctx.stroke();
      }

      if (estadoRumor === 'DIFUSOR') {
        ctx.beginPath();
        ctx.arc(x, y, radio + 2 / escala, 0, Math.PI * 2);
        ctx.strokeStyle = colorAnilloRef.current;
        ctx.lineWidth = 3 / escala;
        ctx.setLineDash([]);
        ctx.stroke();
      }

      const marca = marcaControl(controlados?.[String(nodo.id)]);
      if (marca) {
        ctx.beginPath();
        ctx.arc(x, y, radio + 5 / escala, 0, Math.PI * 2);
        ctx.strokeStyle = marca.color;
        ctx.lineWidth = 2.5 / escala;
        ctx.setLineDash([]);
        ctx.stroke();
        const rInsignia = 6 / escala;
        const ix = x + radio * 0.8;
        const iy = y - radio * 0.8;
        ctx.beginPath();
        ctx.arc(ix, iy, rInsignia, 0, Math.PI * 2);
        ctx.fillStyle = marca.color;
        ctx.fill();
        ctx.fillStyle = '#ffffff';
        ctx.font = `700 ${8 / escala}px system-ui, sans-serif`;
        ctx.textAlign = 'center';
        ctx.textBaseline = 'middle';
        ctx.fillText(marca.letra, ix, iy + 0.5 / escala);
      }

      if (seleccionado === nodo.id) {
        ctx.beginPath();
        ctx.arc(x, y, radio + 3.5 / escala, 0, Math.PI * 2);
        ctx.strokeStyle = '#1D4ED8';
        ctx.lineWidth = 2.5 / escala;
        ctx.setLineDash([]);
        ctx.stroke();
      }

      ctx.restore();
    },
    [seleccionado, controlados, capaRumor],
  );

  // Flechas de la cascada del rumor elegido: de quien lo contó a quien lo creyó.
  const dibujarCascada = useCallback(
    (ctx: CanvasRenderingContext2D, globalScale: number) => {
      if (!capaRumor || capaRumor.aristas.length === 0) return;
      const escala = Math.max(0.25, globalScale);
      const posiciones = new Map(graphDataRef.current.nodes.map((n) => [String(n.id), n]));
      ctx.save();
      ctx.strokeStyle = '#c2410c';
      ctx.fillStyle = '#c2410c';
      ctx.lineWidth = 2.5 / escala;
      ctx.setLineDash([]);
      for (const arista of capaRumor.aristas) {
        const a = posiciones.get(arista.origen);
        const b = posiciones.get(arista.destino);
        if (a?.x === undefined || a.y === undefined || b?.x === undefined || b.y === undefined) {
          continue;
        }
        const angulo = Math.atan2(b.y - a.y, b.x - a.x);
        const rDestino = radioNodo(b.respuestasRecibidas) / Math.sqrt(escala) + 6 / escala;
        const fx = b.x - Math.cos(angulo) * rDestino;
        const fy = b.y - Math.sin(angulo) * rDestino;
        ctx.beginPath();
        ctx.moveTo(a.x, a.y);
        ctx.lineTo(fx, fy);
        ctx.stroke();
        const punta = 7 / escala;
        ctx.beginPath();
        ctx.moveTo(fx, fy);
        ctx.lineTo(fx - punta * Math.cos(angulo - 0.45), fy - punta * Math.sin(angulo - 0.45));
        ctx.lineTo(fx - punta * Math.cos(angulo + 0.45), fy - punta * Math.sin(angulo + 0.45));
        ctx.closePath();
        ctx.fill();
      }
      ctx.restore();
    },
    [capaRumor],
  );

  // Dibuja etiquetas debajo de los nodos tras pintar todos los círculos, evitando colisiones y cortes.
  const dibujarEtiquetasPost = useCallback(
    (ctx: CanvasRenderingContext2D, globalScale: number) => {
      const escala = Math.max(0.25, globalScale);
      const tamFuente = Math.max(11 / escala, 12 / escala);
      const padX = 4 / escala;
      const padY = 2 / escala;
      const separacionY = 4 / escala;

      ctx.save();
      ctx.font = `600 ${tamFuente}px system-ui, sans-serif`;
      ctx.textAlign = 'center';
      ctx.textBaseline = 'top';

      let limites: Rectangulo | undefined;
      if (fgRef.current?.screen2GraphCoords) {
        const supIzq = fgRef.current.screen2GraphCoords(6, 6);
        const infDer = fgRef.current.screen2GraphCoords(
          dimensiones.ancho - 6,
          dimensiones.alto - 6,
        );
        limites = {
          x1: Math.min(supIzq.x, infDer.x),
          y1: Math.min(supIzq.y, infDer.y),
          x2: Math.max(supIzq.x, infDer.x),
          y2: Math.max(supIzq.y, infDer.y),
        };
      }

      const todosLosNodos = graphDataRef.current.nodes;
      const obstaculosNodos: Rectangulo[] = todosLosNodos.map((n) => {
        const nx = n.x ?? 0;
        const ny = n.y ?? 0;
        const r = radioNodo(n.respuestasRecibidas) / Math.sqrt(escala);
        return { x1: nx - r, y1: ny - r, x2: nx + r, y2: ny + r };
      });

      const candidatas: CandidataRender[] = [];
      for (const n of todosLosNodos) {
        const id = String(n.id);
        const forzada = id === hoverId || id === seleccionado;
        if (!visibles.has(id) && !forzada) {
          continue;
        }
        candidatas.push({
          id,
          influencia: n.influencia,
          forzada,
          nodo: n,
          texto: truncarEtiqueta(n.nombre),
        });
      }

      const rectsCalculados = new Map<string, Rectangulo>();
      const medir = (c: CandidataRender): Rectangulo => {
        const x = c.nodo.x ?? 0;
        const y = c.nodo.y ?? 0;
        const r = radioNodo(c.nodo.respuestasRecibidas) / Math.sqrt(escala);
        const anchoTexto = ctx.measureText(c.texto).width;
        const totalAncho = anchoTexto + padX * 2;
        const totalAlto = tamFuente + padY * 2;

        let cx = x;
        if (c.forzada && limites) {
          const minCx = limites.x1 + totalAncho / 2;
          const maxCx = limites.x2 - totalAncho / 2;
          if (minCx <= maxCx) {
            cx = Math.max(minCx, Math.min(maxCx, cx));
          }
        }

        const py = y + r + separacionY;
        const rect = {
          x1: cx - totalAncho / 2,
          y1: py,
          x2: cx + totalAncho / 2,
          y2: py + totalAlto,
        };
        rectsCalculados.set(c.id, rect);
        return rect;
      };

      const elegidas = etiquetasSinColision(candidatas, medir, obstaculosNodos, limites);

      for (const c of candidatas) {
        if (!elegidas.has(c.id)) {
          continue;
        }
        const rect = rectsCalculados.get(c.id);
        if (!rect) {
          continue;
        }
        ctx.fillStyle = 'rgba(15, 23, 42, 0.84)';
        ctx.fillRect(rect.x1, rect.y1, rect.x2 - rect.x1, rect.y2 - rect.y1);
        ctx.fillStyle = '#F8FAFC';
        ctx.fillText(c.texto, (rect.x1 + rect.x2) / 2, rect.y1 + padY);
      }

      ctx.restore();
    },
    [dimensiones.alto, dimensiones.ancho, hoverId, seleccionado, visibles],
  );

  const areaPuntero = useCallback(
    (nodo: NodoGrafo, color: string, ctx: CanvasRenderingContext2D, globalScale: number) => {
      const x = nodo.x ?? 0;
      const y = nodo.y ?? 0;
      const escala = Math.max(0.25, globalScale);
      const radio = radioNodo(nodo.respuestasRecibidas) / Math.sqrt(escala) + 4 / escala;
      ctx.fillStyle = color;
      ctx.beginPath();
      ctx.arc(x, y, radio, 0, Math.PI * 2);
      ctx.fill();
    },
    [],
  );

  return (
    <div
      ref={contenedorRef}
      data-testid="network-graph-container"
      className="relative h-[clamp(280px,55vh,420px)] w-full overflow-hidden rounded-lg border border-[var(--borde-suave)] bg-[var(--bg-elevado)] lg:h-[clamp(320px,60vh,640px)]"
    >
      <ForceGraph2D
        ref={fgRef}
        width={dimensiones.ancho}
        height={dimensiones.alto}
        graphData={graphData}
        nodeId="id"
        nodeCanvasObject={dibujarNodo}
        nodePointerAreaPaint={areaPuntero}
        onRenderFramePost={(ctx, escala) => {
          dibujarCascada(ctx, escala);
          dibujarEtiquetasPost(ctx, escala);
        }}
        onEngineStop={manejarEngineStop}
        linkColor={(link) =>
          link.sintetica ? 'rgba(100, 116, 139, 0.35)' : 'rgba(100, 116, 139, 0.65)'
        }
        linkWidth={(link) => (link.sintetica ? 1 : 1.2 + link.peso * 1.4)}
        linkLineDash={(link) => (link.sintetica ? [4, 4] : null)}
        linkDirectionalParticleWidth={4}
        linkDirectionalParticleSpeed={0.012}
        linkDirectionalParticleColor={() => '#38BDF8'}
        onNodeHover={(nodo) => setHoverId(nodo ? String(nodo.id) : null)}
        onNodeClick={(nodo) => onSeleccionar(String(nodo.id))}
        onBackgroundClick={() => onSeleccionar(null)}
        cooldownTicks={90}
      />

      {nodoHover && (
        <div
          role="tooltip"
          data-testid="tooltip-nodo-hover"
          className="pointer-events-none absolute bottom-2 left-2 max-w-[calc(100%-1rem)] rounded-md border border-[var(--borde-suave)] bg-[var(--bg-superficie)]/95 px-2.5 py-1 text-xs text-[var(--texto-principal)] shadow-sm"
        >
          <span className="font-semibold">{nodoHover.nombre}</span>{' '}
          <span className="text-[var(--texto-secundario)]">({nodoHover.rol})</span>
        </div>
      )}

      {import.meta.env.DEV && fps !== null && (
        <div
          data-testid="fps-overlay"
          data-fps={fps}
          aria-hidden="true"
          className="pointer-events-none absolute top-2 right-2 rounded bg-[var(--bg-superficie)]/90 px-2 py-0.5 font-mono text-[11px] text-[var(--texto-secundario)] shadow-sm"
        >
          {fps} FPS
        </div>
      )}
    </div>
  );
}
