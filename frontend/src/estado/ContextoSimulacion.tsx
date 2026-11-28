/// <reference types="vite/client" />
import { createContext, useContext, useEffect, type ReactNode } from 'react';
import {
  useSimulacionWS,
  type OpcionesUseSimulacionWS,
  type ResultadoUseSimulacionWS,
} from '../hooks/useSimulacionWS';

const ContextoSimulacion = createContext<ResultadoUseSimulacionWS | null>(null);

export interface PropsProveedorSimulacion extends OpcionesUseSimulacionWS {
  children: ReactNode;
}

declare global {
  interface Window {
    __simulador?: ResultadoUseSimulacionWS;
  }
}

export function ProveedorSimulacion({ children, url, crearSocket }: PropsProveedorSimulacion) {
  const valor = useSimulacionWS({ url, crearSocket });

  useEffect(() => {
    if (!import.meta.env.DEV || typeof window === 'undefined') {
      return;
    }
    window.__simulador = valor;
    return () => {
      delete window.__simulador;
    };
  }, [valor]);

  return <ContextoSimulacion.Provider value={valor}>{children}</ContextoSimulacion.Provider>;
}

// eslint-disable-next-line react-refresh/only-export-components
export function useSimulacion(): ResultadoUseSimulacionWS {
  const ctx = useContext(ContextoSimulacion);
  if (!ctx) {
    throw new Error('useSimulacion debe usarse dentro de un ProveedorSimulacion');
  }
  return ctx;
}
