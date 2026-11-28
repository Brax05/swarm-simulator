import { useMemo } from 'react';
import { leerTamanoDemoDesdeUrl } from '../../demo/useReproductorDemo';
import { useFuenteDemo } from '../../fuentes/useFuenteDemo';
import { useFuenteReal } from '../../fuentes/useFuenteReal';
import { VistaSimulacion } from './VistaSimulacion';

export interface PropsLayout {
  /** `demo`: datos de ejemplo sin backend. Por defecto, `demo` si la URL tiene `?demo`. */
  modo?: 'demo' | 'real';
  tamanoDemo?: number | null;
}

function modoDesdeUrl(): 'demo' | 'real' {
  if (typeof window === 'undefined') return 'real';
  return new URLSearchParams(window.location.search).has('demo') ? 'demo' : 'real';
}

/** Elige la fuente de datos (T-014): la demo con `?demo`; si no, el backend real. */
export function Layout({ modo, tamanoDemo }: PropsLayout = {}) {
  const resuelto = useMemo(() => modo ?? modoDesdeUrl(), [modo]);
  return resuelto === 'demo' ? <VistaDemo tamanoDemo={tamanoDemo} /> : <VistaReal />;
}

function VistaDemo({ tamanoDemo }: { tamanoDemo?: number | null }) {
  const tamano = useMemo(
    () => (tamanoDemo !== undefined ? tamanoDemo : leerTamanoDemoDesdeUrl()),
    [tamanoDemo],
  );
  return <VistaSimulacion datos={useFuenteDemo(tamano)} />;
}

function VistaReal() {
  return <VistaSimulacion datos={useFuenteReal()} />;
}
