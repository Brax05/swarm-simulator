import { render, screen, waitFor, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import fixtureRumorRaw from '../../pruebas/fixtures/corrida_real_rumor.jsonl?raw';
import { crearEstadoInicial, reducir, type EstadoSimulacion } from '../../estado/simulacion';
import type { Envoltura } from '../../protocolo/tipos';
import { Layout } from './Layout';

const enviar = vi.fn(() => true);
let estadoActual: EstadoSimulacion = crearEstadoInicial();
let conexionActual: 'conectando' | 'abierta' | 'reconectando' | 'cerrada' = 'abierta';

vi.mock('react-force-graph-2d', () => ({
  default: () => <div data-testid="force-graph-mock" />,
}));

vi.mock('../../estado/ContextoSimulacion', () => ({
  useSimulacion: () => ({ estado: estadoActual, conexion: conexionActual, enviar }),
}));

function estadoDeFixture(hasta?: number): EstadoSimulacion {
  const envolturas = fixtureRumorRaw
    .split('\n')
    .filter((l) => l.trim())
    .map((l) => JSON.parse(l) as Envoltura)
    .slice(0, hasta);
  return envolturas.reduce(
    (e, envoltura) => reducir(e, { tipo: 'ENVOLTURA', envoltura, ahora: 0 }),
    crearEstadoInicial(),
  );
}

function respuestas(ok: boolean) {
  return vi.fn(async (url: string) => {
    if (!ok) throw new Error('sin backend');
    const cuerpo = url.startsWith('/api/salud')
      ? {
          perfil: 'laptop-6gb',
          modelos: ['qwen2.5:7b'],
          max_agentes: 30,
          inferencia: {},
          simulacion_activa: null,
        }
      : url.startsWith('/api/escenarios')
        ? [{ id: 'minera_valle', titulo: 'Minera', texto: 'x'.repeat(80) }]
        : [
            {
              run_id: 'r1',
              creado_en: '2026-11-28',
              estado: 'completada',
              semilla: 42,
              eventos: 74,
            },
          ];
    return new Response(JSON.stringify(cuerpo), { status: 200 });
  });
}

beforeEach(() => {
  enviar.mockClear();
  conexionActual = 'abierta';
  vi.stubGlobal('fetch', respuestas(true));
});
afterEach(() => vi.unstubAllGlobals());

describe('Layout con el backend real', () => {
  it('muestra la corrida, el modo y los datos del perfil', async () => {
    estadoActual = estadoDeFixture();
    render(<Layout modo="real" />);
    expect(screen.getByLabelText('Modo')).toHaveTextContent('Corrida terminada');
    await waitFor(() =>
      expect(screen.getByLabelText('Estado de conexión')).toHaveTextContent('perfil laptop-6gb'),
    );
    expect(screen.getByRole('heading', { name: 'Rumores' })).toBeInTheDocument();
    expect(screen.getAllByTestId('feed-intervencion').length).toBe(3);
  });

  it('en vivo se puede intervenir y el comando va al backend', async () => {
    estadoActual = estadoDeFixture(40); // a mitad de corrida, sin informe
    render(<Layout modo="real" />);
    expect(screen.getByLabelText('Modo')).toHaveTextContent('En vivo');
    const usuario = userEvent.setup();
    await usuario.click(screen.getByRole('tab', { name: 'Intervenciones' }));
    const formulario = screen.getByRole('form', { name: 'Formulario de intervenciones' });
    await usuario.selectOptions(
      within(formulario).getByLabelText('Tipo de intervención'),
      'LIBERAR',
    );
    await usuario.selectOptions(within(formulario).getByLabelText('Agente'), 'a01');
    await usuario.click(within(formulario).getByRole('button', { name: 'Aplicar intervención' }));
    expect(enviar).toHaveBeenCalledWith({
      type: 'INTERVENE',
      intervencion: { tipo: 'LIBERAR', ronda: 1, agente: 'a01' },
    });
  });

  it('un COMMAND_ERROR aparece como aviso y se puede descartar', async () => {
    estadoActual = reducir(estadoDeFixture(10), {
      tipo: 'CONTROL',
      mensaje: {
        v: 1,
        type: 'COMMAND_ERROR',
        payload: {
          code: 'INTERVENCION_INVALIDA',
          message: 'No existe el agente a99',
          recoverable: true,
        },
      },
    });
    render(<Layout modo="real" />);
    const aviso = screen.getByText('INTERVENCION_INVALIDA: No existe el agente a99');
    await userEvent
      .setup()
      .click(within(aviso.parentElement as HTMLElement).getByRole('button', { name: 'Cerrar' }));
    expect(screen.queryByText(/INTERVENCION_INVALIDA/)).not.toBeInTheDocument();
  });

  it('sin backend ofrece la demostración', async () => {
    estadoActual = crearEstadoInicial();
    conexionActual = 'cerrada';
    vi.stubGlobal('fetch', respuestas(false));
    render(<Layout modo="real" />);
    await waitFor(() =>
      expect(screen.getByRole('alert')).toHaveTextContent('Sin conexión con el backend'),
    );
    expect(screen.getByRole('link', { name: /demostración/ })).toHaveAttribute('href', '?demo');
  });

  it('elegir un rumor muestra su tabla por ronda', async () => {
    estadoActual = estadoDeFixture();
    render(<Layout modo="real" />);
    await userEvent
      .setup()
      .selectOptions(screen.getByLabelText('Rumor a mostrar en el grafo'), 'r1');
    const tabla = screen.getByRole('table', { name: 'Estados del rumor r1 por ronda' });
    expect(within(tabla).getAllByRole('row').length).toBe(7); // cabecera + 6 estados
  });
});
