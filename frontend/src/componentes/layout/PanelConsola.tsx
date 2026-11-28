import {
  ControlConsole,
  type PropsControlConsole,
} from '../consola/ControlConsole';
import {
  ESCENARIOS_DEMO,
  MODELOS_DEMO,
  SIMULACIONES_GUARDADAS_DEMO,
} from '../../demo/extras-demo';

export type PropsPanelConsola = Partial<PropsControlConsole>;

export function PanelConsola({
  escenarios = [...ESCENARIOS_DEMO],
  modelos = [...MODELOS_DEMO],
  maxAgentes = 30,
  enCurso = false,
  pausado = false,
  simulaciones = [...SIMULACIONES_GUARDADAS_DEMO],
  onEnviar = (cmd) => {
    console.info('[Demo comando]', cmd);
  },
  ...resto
}: PropsPanelConsola = {}) {
  return (
    <section
      aria-labelledby="titulo-panel-consola"
      className="rounded-xl border border-[var(--borde-suave)] bg-[var(--bg-superficie)] p-4"
    >
      <ControlConsole
        escenarios={escenarios}
        modelos={modelos}
        maxAgentes={maxAgentes}
        enCurso={enCurso}
        pausado={pausado}
        simulaciones={simulaciones}
        onEnviar={onEnviar}
        {...resto}
      />
    </section>
  );
}
