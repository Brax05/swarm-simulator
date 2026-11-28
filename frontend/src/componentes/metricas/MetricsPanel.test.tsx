import { render, screen, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { describe, expect, it } from 'vitest';
import type { ResumenRonda } from '../../estado/vista';
import { MetricsPanel } from './MetricsPanel';

const RONDAS: ResumenRonda[] = [
  {
    round: 1,
    distribucion: { A_FAVOR: 0.4, NEUTRAL: 0.2, ESCEPTICO: 0.1, EN_CONTRA: 0.3 },
    entropia: 0.912,
    varianza: 0.345,
    bimodalidad: null,
    homogeneizacion: null,
    duracion_s: 12,
  },
  {
    round: 2,
    distribucion: { A_FAVOR: 0.3, NEUTRAL: 0.2, ESCEPTICO: 0.1, EN_CONTRA: 0.4 },
    entropia: 0.876,
    varianza: 0.412,
    bimodalidad: 0.59,
    homogeneizacion: 0.234,
    duracion_s: 13,
  },
  {
    round: 3,
    distribucion: { A_FAVOR: 0.25, NEUTRAL: 0.15, ESCEPTICO: 0.15, EN_CONTRA: 0.45 },
    entropia: 0.845,
    varianza: 0.489,
    bimodalidad: 0.62,
    homogeneizacion: 0.301,
    duracion_s: 14,
  },
];

describe('MetricsPanel', () => {
  it('renderiza los 4 gráficos independientes y la referencia del umbral de bimodalidad', () => {
    render(<MetricsPanel rondas={RONDAS} eventos={[]} />);

    expect(screen.getByTestId('grafico-entropia')).toBeInTheDocument();
    expect(screen.getByTestId('grafico-varianza')).toBeInTheDocument();
    expect(screen.getByTestId('grafico-bimodalidad')).toBeInTheDocument();
    expect(screen.getByTestId('grafico-homogeneizacion')).toBeInTheDocument();
    expect(screen.getByTestId('umbral-bimodalidad')).toHaveTextContent('umbral de bimodalidad');
  });

  it('no genera punto cuando un valor es nulo', () => {
    render(<MetricsPanel rondas={RONDAS} eventos={[]} />);

    expect(screen.queryByTestId('punto-homogeneizacion-r1')).toBeNull();
    expect(screen.getByTestId('punto-homogeneizacion-r2')).toBeInTheDocument();
    expect(screen.getByTestId('punto-homogeneizacion-r3')).toBeInTheDocument();

    expect(screen.queryByTestId('punto-bimodalidad-r1')).toBeNull();
    expect(screen.getByTestId('punto-bimodalidad-r2')).toBeInTheDocument();
  });

  it('marca los eventos externos con líneas y etiquetas en los gráficos', () => {
    render(
      <MetricsPanel
        rondas={RONDAS}
        eventos={[{ ronda: 2, texto: 'Filtración hídrica' }]}
      />,
    );

    const marca = screen.getByTestId('marca-evento-entropia');
    expect(marca).toBeInTheDocument();
    expect(marca).toHaveTextContent('Filtración hídrica');
  });

  it('muestra los mismos valores en la vista accesible como tabla', async () => {
    const usuario = userEvent.setup();
    render(<MetricsPanel rondas={RONDAS} eventos={[]} />);

    await usuario.click(screen.getByRole('button', { name: 'Ver como tabla' }));

    const tabla = screen.getByRole('table');
    const filas = within(tabla).getAllByRole('row');
    expect(filas).toHaveLength(4); // cabecera + 3 rondas
    expect(filas[1]).toHaveTextContent('R1');
    expect(filas[1]).toHaveTextContent('0.912');
    expect(filas[1]).toHaveTextContent('0.345');
    expect(filas[1]).toHaveTextContent('—');
    expect(filas[2]).toHaveTextContent('0.590');
    expect(filas[2]).toHaveTextContent('0.234');
  });
});
