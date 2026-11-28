import { render, screen, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { describe, expect, it, vi } from 'vitest';
import { Layout } from './Layout';

vi.mock('react-force-graph-2d', () => ({
  default: () => <div data-testid="force-graph-mock" />,
}));

describe('Layout base del simulador', () => {
  it('renderiza las 4 zonas principales con landmarks semánticos', () => {
    render(<Layout modo="demo" />);

    // 1. Barra superior (<header>)
    const barraSuperior = screen.getByRole('banner');
    expect(barraSuperior).toBeInTheDocument();
    expect(within(barraSuperior).getByText(/Simulador Multi-Agente Local/i)).toBeInTheDocument();
    expect(within(barraSuperior).getByLabelText(/Estado de conexión/i)).toBeInTheDocument();
    expect(within(barraSuperior).getByLabelText(/Ronda actual/i)).toBeInTheDocument();

    // 2. Área del grafo (<main>)
    const areaPrincipal = screen.getByRole('main');
    expect(areaPrincipal).toBeInTheDocument();
    expect(within(areaPrincipal).getByRole('heading', { name: 'Grafo' })).toBeInTheDocument();

    // 3. Panel de feed (<aside>) con 3 tarjetas estáticas de ejemplo
    const panelFeed = screen.getByRole('complementary', { name: /Feed en vivo/i });
    expect(panelFeed).toBeInTheDocument();
    const tarjetas = within(panelFeed).getAllByRole('listitem');
    expect(tarjetas).toHaveLength(3);

    // 4. Panel de consola con las 3 pestañas
    const consola = screen.getByRole('region', { name: /Consola de control/i });
    expect(consola).toBeInTheDocument();
    expect(within(consola).getByRole('tab', { name: 'Simulación' })).toBeInTheDocument();
    expect(within(consola).getByRole('tab', { name: 'Intervenciones' })).toBeInTheDocument();
    expect(within(consola).getByRole('tab', { name: 'Replay' })).toBeInTheDocument();
  });

  it('muestra el aviso fijo de simulación según §16', () => {
    render(<Layout modo="demo" />);

    const aviso = screen.getByRole('note', { name: /Aviso de simulación/i });
    expect(aviso).toBeInTheDocument();
    expect(aviso).toHaveTextContent(/patrones del modelo de lenguaje/i);
    expect(aviso).toHaveTextContent(/no representan a poblaciones reales/i);
  });

  it('permite cambiar entre las pestañas de la consola usando el teclado', async () => {
    const usuario = userEvent.setup();
    render(<Layout modo="demo" />);

    const tabSimulacion = screen.getByRole('tab', { name: 'Simulación' });
    const tabIntervenciones = screen.getByRole('tab', { name: 'Intervenciones' });
    const tabReplay = screen.getByRole('tab', { name: 'Replay' });

    expect(tabSimulacion).toHaveAttribute('aria-selected', 'true');
    expect(screen.getByRole('tabpanel')).toHaveAttribute('aria-labelledby', 'tab-simulacion');

    tabSimulacion.focus();
    await usuario.keyboard('{ArrowRight}');
    expect(tabIntervenciones).toHaveFocus();
    expect(tabIntervenciones).toHaveAttribute('aria-selected', 'true');
    expect(screen.getByRole('tabpanel')).toHaveAttribute('aria-labelledby', 'tab-intervenciones');

    await usuario.keyboard('{ArrowRight}');
    expect(tabReplay).toHaveFocus();
    expect(tabReplay).toHaveAttribute('aria-selected', 'true');
    expect(screen.getByRole('tabpanel')).toHaveAttribute('aria-labelledby', 'tab-replay');

    await usuario.keyboard('{Home}');
    expect(tabSimulacion).toHaveFocus();
    expect(tabSimulacion).toHaveAttribute('aria-selected', 'true');

    await usuario.keyboard('{End}');
    expect(tabReplay).toHaveFocus();
    expect(tabReplay).toHaveAttribute('aria-selected', 'true');

    await usuario.keyboard('{ArrowLeft}');
    expect(tabIntervenciones).toHaveFocus();
    expect(tabIntervenciones).toHaveAttribute('aria-selected', 'true');
  });
});
