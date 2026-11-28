import { render, screen, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { describe, expect, it } from 'vitest';
import type { AccionVista } from '../../estado/vista';
import { LiveFeed } from './LiveFeed';

function crearAccion(seq: number, cambios: Partial<AccionVista> = {}): AccionVista {
  return {
    seq,
    round: 1,
    agent_id: 'a01',
    action: 'PUBLICAR',
    target_id: null,
    thought: 'Pensamiento',
    content: `Publicación número ${seq}`,
    old_stance: 'A_FAVOR',
    new_stance: 'A_FAVOR',
    score: 0.7,
    declared_stance: 'A_FAVOR',
    nombreAutor: 'Minera Andalí',
    rolAutor: 'empresa minera',
    nombreObjetivo: null,
    ...cambios,
  };
}

describe('LiveFeed', () => {
  it('muestra el badge de cambio de postura solo cuando cambió la postura', () => {
    const acciones = [
      crearAccion(1, { old_stance: 'A_FAVOR', new_stance: 'A_FAVOR' }),
      crearAccion(2, {
        agent_id: 'a04',
        nombreAutor: 'Junta Vecinal de Villa Alborada',
        old_stance: 'NEUTRAL',
        new_stance: 'EN_CONTRA',
      }),
    ];

    render(<LiveFeed acciones={acciones} />);

    const badges = screen.getAllByTestId('badge-cambio-postura');
    expect(badges).toHaveLength(1);
    expect(badges[0]).toHaveTextContent('Neutral → En contra');
  });

  it('filtra por agente y por tipo de acción', async () => {
    const usuario = userEvent.setup();
    const acciones = [
      crearAccion(1, { agent_id: 'a01', nombreAutor: 'Minera Andalí', action: 'PUBLICAR' }),
      crearAccion(2, {
        agent_id: 'a06',
        nombreAutor: 'Colectivo Defensa del Torcaza',
        action: 'RESPONDER',
        target_id: 'a01',
        nombreObjetivo: 'Minera Andalí',
      }),
      crearAccion(3, {
        agent_id: 'a06',
        nombreAutor: 'Colectivo Defensa del Torcaza',
        action: 'OBSERVAR',
        content: '',
      }),
    ];

    render(<LiveFeed acciones={acciones} />);

    const lista = screen.getByRole('list', { name: /Publicaciones de la simulación/i });
    expect(within(lista).getAllByRole('listitem')).toHaveLength(3);

    await usuario.selectOptions(screen.getByLabelText(/Filtrar por agente/i), 'a06');
    expect(within(lista).getAllByRole('listitem')).toHaveLength(2);

    await usuario.selectOptions(screen.getByLabelText(/Filtrar por acción/i), 'RESPONDER');
    const items = within(lista).getAllByRole('listitem');
    expect(items).toHaveLength(1);
    expect(items[0]).toHaveTextContent('→ Minera Andalí');
  });

  it('renderiza como máximo las últimas 300 acciones', () => {
    const acciones = Array.from({ length: 350 }, (_, idx) => crearAccion(idx + 1));
    render(<LiveFeed acciones={acciones} />);

    const lista = screen.getByRole('list', { name: /Publicaciones de la simulación/i });
    const items = within(lista).getAllByRole('listitem');
    expect(items).toHaveLength(300);
    expect(items[0]).toHaveTextContent('Publicación número 51');
    expect(items[299]).toHaveTextContent('Publicación número 350');
  });
});
