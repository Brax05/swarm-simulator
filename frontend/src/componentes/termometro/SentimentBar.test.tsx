import { render, screen } from '@testing-library/react';
import { describe, expect, it } from 'vitest';
import type { ResumenRonda } from '../../estado/vista';
import { SentimentBar } from './SentimentBar';

const RONDAS: ResumenRonda[] = [
  {
    round: 1,
    distribucion: { A_FAVOR: 0.4, NEUTRAL: 0.2, ESCEPTICO: 0.1, EN_CONTRA: 0.3 },
    entropia: 0.89,
    varianza: 0.41,
    duracion_s: 12.1,
  },
  {
    round: 2,
    distribucion: { A_FAVOR: 0.25, NEUTRAL: 0.15, ESCEPTICO: 0.2, EN_CONTRA: 0.4 },
    entropia: 0.94,
    varianza: 0.48,
    duracion_s: 13.4,
  },
];

describe('SentimentBar', () => {
  it('muestra estado vacío cuando no hay rondas', () => {
    render(<SentimentBar rondas={[]} />);
    expect(screen.getByText(/Esperando la primera ronda/i)).toBeInTheDocument();
  });

  it('muestra los 4 porcentajes como texto de la última ronda y anuncia en aria-live', () => {
    const { container } = render(<SentimentBar rondas={RONDAS} />);

    expect(screen.getByText(/Al cierre de la ronda 2/i)).toBeInTheDocument();
    expect(screen.getByText('25 %')).toBeInTheDocument();
    expect(screen.getByText('15 %')).toBeInTheDocument();
    expect(screen.getByText('20 %')).toBeInTheDocument();
    expect(screen.getByText('40 %')).toBeInTheDocument();
    expect(screen.getByText('R1')).toBeInTheDocument();

    const regionLive = container.querySelector('[aria-live="polite"]');
    expect(regionLive).not.toBeNull();
    expect(regionLive).toHaveTextContent(
      'Ronda 2: 25 % a favor, 15 % neutral, 20 % escéptico, 40 % en contra.',
    );
  });
});
