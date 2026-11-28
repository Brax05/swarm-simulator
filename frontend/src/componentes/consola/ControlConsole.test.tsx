import { render, screen } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { describe, expect, it, vi } from 'vitest';
import {
  ESCENARIOS_DEMO,
  MODELOS_DEMO,
  SIMULACIONES_GUARDADAS_DEMO,
} from '../../demo/extras-demo';
import { ControlConsole } from './ControlConsole';

describe('ControlConsole', () => {
  it('emite START_SIMULATION con los valores del formulario y type correcto', async () => {
    const usuario = userEvent.setup();
    const onEnviar = vi.fn();

    render(
      <ControlConsole
        escenarios={[...ESCENARIOS_DEMO]}
        modelos={[...MODELOS_DEMO]}
        maxAgentes={30}
        enCurso={false}
        pausado={false}
        simulaciones={[...SIMULACIONES_GUARDADAS_DEMO]}
        onEnviar={onEnviar}
      />,
    );

    const inputAgentes = screen.getByLabelText('Cantidad de agentes');
    await usuario.clear(inputAgentes);
    await usuario.type(inputAgentes, '24');

    const inputRondas = screen.getByLabelText('Rondas');
    await usuario.clear(inputRondas);
    await usuario.type(inputRondas, '6');

    await usuario.selectOptions(screen.getByLabelText('Variante de regla'), 'minima');
    await usuario.click(screen.getByRole('button', { name: 'Iniciar' }));

    expect(onEnviar).toHaveBeenCalledTimes(1);
    expect(onEnviar).toHaveBeenCalledWith({
      type: 'START_SIMULATION',
      texto_semilla: ESCENARIOS_DEMO[0]!.texto,
      agentes: 24,
      rondas: 6,
      semilla: 42,
      modelo: 'qwen2.5:3b',
      regla: { variante: 'minima' },
    });
  });

  it('muestra errores y no emite nada si el texto es corto o los agentes están fuera de rango', async () => {
    const usuario = userEvent.setup();
    const onEnviar = vi.fn();

    render(
      <ControlConsole
        escenarios={[...ESCENARIOS_DEMO]}
        modelos={[...MODELOS_DEMO]}
        maxAgentes={30}
        enCurso={false}
        pausado={false}
        simulaciones={[...SIMULACIONES_GUARDADAS_DEMO]}
        onEnviar={onEnviar}
      />,
    );

    const textarea = screen.getByLabelText('Texto semilla');
    await usuario.clear(textarea);
    await usuario.type(textarea, 'Texto muy corto');

    const inputAgentes = screen.getByLabelText('Cantidad de agentes');
    await usuario.clear(inputAgentes);
    await usuario.type(inputAgentes, '45');

    await usuario.click(screen.getByRole('button', { name: 'Iniciar' }));

    expect(onEnviar).not.toHaveBeenCalled();
    const alertas = screen.getAllByRole('alert');
    expect(alertas).toHaveLength(2);
    expect(screen.getByText(/entre 50 y 10 000 caracteres/i)).toBeInTheDocument();
    expect(screen.getByText(/entre 15 y 30/i)).toBeInTheDocument();
  });

  it('deshabilita Inyectar y Pausar cuando no hay simulación en curso y los habilita en curso', async () => {
    const usuario = userEvent.setup();
    const onEnviar = vi.fn();

    const { rerender } = render(
      <ControlConsole
        escenarios={[...ESCENARIOS_DEMO]}
        modelos={[...MODELOS_DEMO]}
        maxAgentes={30}
        enCurso={false}
        pausado={false}
        simulaciones={[...SIMULACIONES_GUARDADAS_DEMO]}
        onEnviar={onEnviar}
      />,
    );

    expect(screen.getByRole('button', { name: 'Pausar' })).toBeDisabled();
    expect(screen.getByRole('button', { name: 'Inyectar' })).toBeDisabled();

    rerender(
      <ControlConsole
        escenarios={[...ESCENARIOS_DEMO]}
        modelos={[...MODELOS_DEMO]}
        maxAgentes={30}
        enCurso={true}
        pausado={false}
        simulaciones={[...SIMULACIONES_GUARDADAS_DEMO]}
        onEnviar={onEnviar}
      />,
    );

    await usuario.click(screen.getByRole('button', { name: 'Pausar' }));
    expect(onEnviar).toHaveBeenCalledWith({ type: 'PAUSE_RESUME', pausar: true });

    await usuario.type(
      screen.getByLabelText('Texto del evento'),
      'Se filtra auditoría independiente del río',
    );
    await usuario.click(screen.getByRole('button', { name: 'Inyectar' }));
    expect(onEnviar).toHaveBeenCalledWith({
      type: 'INJECT_EVENT',
      texto: 'Se filtra auditoría independiente del río',
      direccion: 0,
      intensidad: 0.6,
    });
  });

  it('emite REPLAY con la corrida y velocidad elegidas, y muestra el formulario de intervenciones', async () => {
    const usuario = userEvent.setup();
    const onEnviar = vi.fn();

    render(
      <ControlConsole
        escenarios={[...ESCENARIOS_DEMO]}
        modelos={[...MODELOS_DEMO]}
        maxAgentes={30}
        enCurso={false}
        pausado={false}
        simulaciones={[...SIMULACIONES_GUARDADAS_DEMO]}
        onEnviar={onEnviar}
      />,
    );

    await usuario.click(screen.getByRole('tab', { name: 'Intervenciones' }));
    expect(screen.getByRole('form', { name: 'Formulario de intervenciones' })).toBeInTheDocument();

    await usuario.click(screen.getByRole('tab', { name: 'Replay' }));
    await usuario.click(
      screen.getByLabelText(`Seleccionar ${SIMULACIONES_GUARDADAS_DEMO[1]!.run_id}`),
    );
    await usuario.selectOptions(screen.getByLabelText('Velocidad de reproducción'), '2');
    await usuario.click(screen.getByRole('button', { name: 'Reproducir' }));

    expect(onEnviar).toHaveBeenCalledWith({
      type: 'REPLAY',
      run_id: SIMULACIONES_GUARDADAS_DEMO[1]!.run_id,
      velocidad: 2,
    });
  });
});

describe('ControlConsole con datos que llegan después', () => {
  it('toma el primer escenario cuando llegan por REST', () => {
    const props = {
      modelos: [], maxAgentes: 30, enCurso: false, pausado: false, simulaciones: [], onEnviar: () => undefined,
    };
    const { rerender } = render(<ControlConsole escenarios={[]} {...props} />);
    expect(screen.getByLabelText('Texto semilla')).toHaveValue('');
    const texto = 'Texto del escenario de prueba, con más de cincuenta caracteres para ser válido.';
    rerender(<ControlConsole escenarios={[{ id: 'minera_valle', titulo: 'Minera', texto }]} {...props} />);
    expect(screen.getByLabelText('Texto semilla')).toHaveValue(texto);
  });
});

