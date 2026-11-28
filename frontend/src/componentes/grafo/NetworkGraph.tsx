/// <reference types="vite/client" />
import { useCallback, useEffect, useMemo, useRef, useState } from 'react';
import ForceGraph2D, {
  type ForceGraphMethods,
  type LinkObject,
  type NodeObject,
} from 'react-force-graph-2d';
import type { AccionVista, EnlaceVista, NodoVista } from '../../estado/vista';
import { alfaHalo, estiloPostura, etiquetasVisibles, radioNodo } from './logicaGrafo';

export interface PropsNetworkGraph {
  nodos: NodoVista[];
  enlaces: EnlaceVista[];
  ultimaAccion: AccionVista | null;
  seleccionado: string | null;
  onSeleccionar: (id: string | null) => void;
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
}: PropsNetworkGraph) {
  const contenedorRef = useRef<HTMLDivElement | null>(null);
  const fgRef = useRef<ForceGraphMethods<NodoGrafo, EnlaceGrafo> | undefined>(undefined);
  const [dimensiones, setDimensiones] = useState({ ancho: 640, alto: 420 });
  const [hoverId, setHoverId] = useState<string | null>(null);
  const [fps, setFps] = useState<number | null>(null);
  const ultimoSeqAnimadoRef = useRef<number | null>(null);

  // Mantiene el mismo objeto graphData mientras no cambie la topología, preservando posiciones.
  const graphDataRef = useRef<{ nodes: NodoGrafo[]; links: EnlaceGrafo[] }>({
    nodes: [],
    links: [],
  });
  const firmaTopologiaRef = useRef<string>('');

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

  useEffect(() => {
    const el = contenedorRef.current;
    if (!el || typeof ResizeObserver === 'undefined') {
      return;
    }
    const actualizar = () => {
      const rect = el.getBoundingClientRect();
      if (rect.width > 0 && rect.height > 0) {
        setDimensiones({
          ancho: Math.floor(rect.width),
          alto: Math.max(320, Math.floor(rect.height)),
        });
      }
    };
    actualizar();
    const obs = new ResizeObserver(actualizar);
    obs.observe(el);
    return () => obs.disconnect();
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
      const radio = radioNodo(nodo.respuestasRecibidas);
      const estilo = estiloPostura(nodo.postura);
      const ahora = performance.now();
      const alfa = alfaHalo(nodo.ultimoCambio, ahora);

      ctx.save();

      // Halo expansivo al cambiar de postura (< 800 ms)
      if (alfa > 0) {
        const progreso = 1 - alfa;
        const radioHalo = radio + 4 + progreso * 14;
        ctx.beginPath();
        ctx.arc(x, y, radioHalo, 0, Math.PI * 2);
        ctx.strokeStyle = estilo.relleno;
        ctx.globalAlpha = alfa * 0.85;
        ctx.lineWidth = Math.max(1.5, 3 / globalScale);
        ctx.setLineDash([]);
        ctx.stroke();
        ctx.globalAlpha = 1;
      }

      // Círculo principal
      ctx.beginPath();
      ctx.arc(x, y, radio, 0, Math.PI * 2);
      ctx.fillStyle = estilo.relleno;
      ctx.fill();

      // Borde accesible según postura
      ctx.strokeStyle = estilo.borde;
      ctx.lineWidth = Math.max(1.5, 2 / globalScale);
      ctx.setLineDash(estilo.dash);
      ctx.stroke();

      if (estilo.doble) {
        ctx.beginPath();
        ctx.arc(x, y, Math.max(2, radio - 2.5), 0, Math.PI * 2);
        ctx.setLineDash([]);
        ctx.stroke();
      }

      // Resaltado del nodo seleccionado
      if (seleccionado === nodo.id) {
        ctx.beginPath();
        ctx.arc(x, y, radio + 3.5, 0, Math.PI * 2);
        ctx.strokeStyle = '#1D4ED8';
        ctx.lineWidth = Math.max(2, 2.5 / globalScale);
        ctx.setLineDash([]);
        ctx.stroke();
      }

      // Etiqueta visible para top-5 influencia, hover o seleccionado
      if (visibles.has(nodo.id) || seleccionado === nodo.id) {
        const tamFuente = Math.max(10, 12 / globalScale);
        ctx.font = `600 ${tamFuente}px system-ui, sans-serif`;
        ctx.textAlign = 'center';
        ctx.textBaseline = 'top';
        const texto = nodo.nombre;
        const anchoTexto = ctx.measureText(texto).width;
        const py = y + radio + 3;
        ctx.fillStyle = 'rgba(15, 23, 42, 0.78)';
        ctx.fillRect(x - anchoTexto / 2 - 4, py - 1, anchoTexto + 8, tamFuente + 4);
        ctx.fillStyle = '#F8FAFC';
        ctx.fillText(texto, x, py + 1);
      }

      ctx.restore();
    },
    [seleccionado, visibles],
  );

  const areaPuntero = useCallback(
    (nodo: NodoGrafo, color: string, ctx: CanvasRenderingContext2D) => {
      const x = nodo.x ?? 0;
      const y = nodo.y ?? 0;
      const radio = radioNodo(nodo.respuestasRecibidas) + 4;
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
      className="relative min-h-[320px] w-full flex-1 overflow-hidden rounded-lg border border-[var(--borde-suave)] bg-[var(--bg-elevado)]"
    >
      <ForceGraph2D
        ref={fgRef}
        width={dimensiones.ancho}
        height={dimensiones.alto}
        graphData={graphData}
        nodeId="id"
        nodeCanvasObject={dibujarNodo}
        nodePointerAreaPaint={areaPuntero}
        linkColor={(link) => (link.sintetica ? 'rgba(100, 116, 139, 0.35)' : 'rgba(100, 116, 139, 0.65)')}
        linkWidth={(link) => (link.sintetica ? 1 : 1.2 + link.peso * 1.4)}
        linkLineDash={(link) => (link.sintetica ? [4, 4] : null)}
        linkDirectionalParticleWidth={4}
        linkDirectionalParticleSpeed={0.012}
        linkDirectionalParticleColor={() => '#38BDF8'}
        onNodeHover={(nodo) => setHoverId(nodo ? String(nodo.id) : null)}
        onNodeClick={(nodo) => onSeleccionar(String(nodo.id))}
        onBackgroundClick={() => onSeleccionar(null)}
        cooldownTicks={120}
      />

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
