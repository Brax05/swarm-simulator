import { render, screen } from '@testing-library/react';
import { describe, expect, it } from 'vitest';
import { INFORME_FINAL_DEMO } from '../../demo/extras-demo';
import { FinalReportView } from './FinalReportView';

describe('FinalReportView', () => {
  it('muestra estado vacío cuando informe es null', () => {
    render(<FinalReportView informe={null} nombres={{}} />);
    expect(
      screen.getByText(/El informe final estará disponible cuando concluyan todas las rondas/i),
    ).toBeInTheDocument();
  });

  it('muestra el aviso antes que el resumen y resuelve los nombres de los líderes', () => {
    render(
      <FinalReportView
        informe={INFORME_FINAL_DEMO}
        nombres={{
          a06: 'Colectivo Defensa del Torcaza',
          a01: 'Minera Andalí',
        }}
      />,
    );

    const aviso = screen.getByTestId('aviso-informe-final');
    const resumen = screen.getByText(/Síntesis narrativa/i);

    // El aviso aparece en el DOM antes que la síntesis narrativa
    expect(
      aviso.compareDocumentPosition(resumen) & Node.DOCUMENT_POSITION_FOLLOWING,
    ).toBeTruthy();

    expect(aviso).toHaveTextContent(INFORME_FINAL_DEMO.aviso);
    expect(screen.getByText('Colectivo Defensa del Torcaza')).toBeInTheDocument();
    expect(screen.getByText('Minera Andalí')).toBeInTheDocument();
    expect(screen.getByText(/Ronda 2:/i)).toBeInTheDocument();
  });
});
