import { useRef, useState, type FormEvent, type KeyboardEvent } from "react";
import type { Comando, Variante } from "../../protocolo/tipos";
import {
  FormularioIntervenciones,
  type AgenteElegible,
} from "./FormularioIntervenciones";

export interface EscenarioDisponible {
  id: string;
  titulo: string;
  texto: string;
}

export interface SimulacionGuardada {
  run_id: string;
  creado_en: string;
  estado: string;
  eventos: number;
}

export interface PropsControlConsole {
  escenarios: EscenarioDisponible[];
  modelos: string[];
  maxAgentes: number;
  enCurso: boolean;
  pausado: boolean;
  simulaciones: SimulacionGuardada[];
  onEnviar: (comando: Comando) => void;
  /** Agentes de la corrida, para el formulario de intervenciones. */
  agentes?: AgenteElegible[];
  /** Ids de los rumores ya creados. */
  rumores?: string[];
  /** Si se puede intervenir (corrida en vivo). Por defecto, `enCurso`. */
  puedeIntervenir?: boolean;
}

type IdPestana = "simulacion" | "intervenciones" | "replay";

const PESTANAS: ReadonlyArray<{ id: IdPestana; etiqueta: string }> = [
  { id: "simulacion", etiqueta: "Simulación" },
  { id: "intervenciones", etiqueta: "Intervenciones" },
  { id: "replay", etiqueta: "Replay" },
];

const DESCRIPCION_VARIANTE: Record<Variante, string> = {
  completa:
    "Influencia ponderada por persuasión, ancla al sesgo inicial y umbral de confianza.",
  minima:
    "Promedio ponderado clásico (DeGroot): tiende a converger al consenso.",
  solo_prompt:
    "Sin regla numérica: el puntaje sigue la postura declarada por el modelo.",
};

const VELOCIDADES_REPLAY = [
  { valor: 0.5, etiqueta: "0,5×" },
  { valor: 1, etiqueta: "1×" },
  { valor: 2, etiqueta: "2×" },
  { valor: 5, etiqueta: "5×" },
] as const;

function describirDireccion(valor: number): string {
  if (valor < -0.2) {
    return `En contra (${valor.toFixed(1)})`;
  }
  if (valor > 0.2) {
    return `A favor (+${valor.toFixed(1)})`;
  }
  return `Neutral (${valor.toFixed(1)})`;
}

export function ControlConsole({
  escenarios,
  modelos,
  maxAgentes,
  enCurso,
  pausado,
  simulaciones,
  onEnviar,
  agentes = [],
  rumores = [],
  puedeIntervenir,
}: PropsControlConsole) {
  const minAgentes = Math.min(15, Math.max(2, maxAgentes));
  const [indicePestana, setIndicePestana] = useState(0);
  const refsPestanas = useRef<Array<HTMLButtonElement | null>>([]);

  // Estado del formulario de simulación
  const primerEscenario = escenarios[0];
  const [escenarioId, setEscenarioId] = useState<string>(
    primerEscenario?.id ?? "",
  );
  const [textoSemilla, setTextoSemilla] = useState<string>(
    primerEscenario?.texto ?? "",
  );
  const [agentesInput, setAgentesInput] = useState<string>(
    String(Math.min(20, Math.max(minAgentes, maxAgentes))),
  );
  const [rondasInput, setRondasInput] = useState<string>("5");
  const [semillaInput, setSemillaInput] = useState<string>("42");
  const [modelo, setModelo] = useState<string>(modelos[0] ?? "");
  const [variante, setVariante] = useState<Variante>("completa");
  const [erroresSim, setErroresSim] = useState<{
    texto?: string;
    agentes?: string;
    rondas?: string;
    semilla?: string;
  }>({});

  // Estado de inyección de eventos
  const [textoEvento, setTextoEvento] = useState<string>("");
  const [direccionEvento, setDireccionEvento] = useState<number>(0);
  const [intensidadEvento, setIntensidadEvento] = useState<number>(0.6);
  const [errorEvento, setErrorEvento] = useState<string | null>(null);

  // Estado de Replay
  const [runSeleccionado, setRunSeleccionado] = useState<string>(
    simulaciones[0]?.run_id ?? "",
  );
  const [velocidadReplay, setVelocidadReplay] = useState<number>(1);

  const pestanaActual = PESTANAS[indicePestana] ?? PESTANAS[0]!;

  function activarPestana(nuevoIndice: number) {
    setIndicePestana(nuevoIndice);
    refsPestanas.current[nuevoIndice]?.focus();
  }

  function manejarTecladoPestana(
    evento: KeyboardEvent<HTMLButtonElement>,
    indice: number,
  ) {
    const total = PESTANAS.length;
    if (evento.key === "ArrowRight") {
      evento.preventDefault();
      activarPestana((indice + 1) % total);
    } else if (evento.key === "ArrowLeft") {
      evento.preventDefault();
      activarPestana((indice - 1 + total) % total);
    } else if (evento.key === "Home") {
      evento.preventDefault();
      activarPestana(0);
    } else if (evento.key === "End") {
      evento.preventDefault();
      activarPestana(total - 1);
    }
  }

  function cambiarEscenario(nuevoId: string) {
    setEscenarioId(nuevoId);
    const encontrado = escenarios.find((e) => e.id === nuevoId);
    if (encontrado) {
      setTextoSemilla(encontrado.texto);
      setErroresSim((prev) => ({ ...prev, texto: undefined }));
    }
  }

  function generarSemillaAleatoria() {
    const aleatoria = Math.floor(Math.random() * 1_000_000);
    setSemillaInput(String(aleatoria));
  }

  function manejarIniciar(e: FormEvent) {
    e.preventDefault();
    const nuevosErrores: typeof erroresSim = {};
    const largoTexto = textoSemilla.trim().length;
    if (largoTexto < 50 || largoTexto > 10_000) {
      nuevosErrores.texto = `El texto semilla debe tener entre 50 y 10 000 caracteres (actual: ${largoTexto}).`;
    }

    const agentesNum = Number(agentesInput);
    if (
      !Number.isInteger(agentesNum) ||
      agentesNum < minAgentes ||
      agentesNum > maxAgentes
    ) {
      nuevosErrores.agentes = `La cantidad de agentes debe estar entre ${minAgentes} y ${maxAgentes}.`;
    }

    const rondasNum = Number(rondasInput);
    if (!Number.isInteger(rondasNum) || rondasNum < 1 || rondasNum > 20) {
      nuevosErrores.rondas = "Las rondas deben estar entre 1 y 20.";
    }

    const semillaNum = Number(semillaInput);
    if (
      !Number.isInteger(semillaNum) ||
      semillaNum < 0 ||
      semillaNum > 2_147_483_647
    ) {
      nuevosErrores.semilla =
        "La semilla debe ser un entero mayor o igual a 0.";
    }

    setErroresSim(nuevosErrores);
    if (Object.keys(nuevosErrores).length > 0) {
      return;
    }

    onEnviar({
      type: "START_SIMULATION",
      texto_semilla: textoSemilla.trim(),
      agentes: agentesNum,
      rondas: rondasNum,
      semilla: semillaNum,
      modelo: modelo || null,
      regla: { variante },
    });
  }

  function manejarPausa() {
    if (!enCurso) {
      return;
    }
    onEnviar({
      type: "PAUSE_RESUME",
      pausar: !pausado,
    });
  }

  function manejarInyectarEvento(e: FormEvent) {
    e.preventDefault();
    if (!enCurso) {
      return;
    }
    const limpio = textoEvento.trim();
    if (limpio.length < 5 || limpio.length > 500) {
      setErrorEvento(
        "El texto del evento debe tener entre 5 y 500 caracteres.",
      );
      return;
    }
    setErrorEvento(null);
    onEnviar({
      type: "INJECT_EVENT",
      texto: limpio,
      direccion: direccionEvento,
      intensidad: intensidadEvento,
    });
    setTextoEvento("");
  }

  function manejarReplay() {
    const idEfectivo = runSeleccionado || simulaciones[0]?.run_id;
    if (!idEfectivo) {
      return;
    }
    onEnviar({
      type: "REPLAY",
      run_id: idEfectivo,
      velocidad: velocidadReplay,
    });
  }

  const agentesSlider = Math.min(
    maxAgentes,
    Math.max(
      minAgentes,
      Number.isFinite(Number(agentesInput)) ? Number(agentesInput) : minAgentes,
    ),
  );

  return (
    <div className="flex flex-col gap-3">
      <div className="flex flex-wrap items-center justify-between gap-3 border-b border-[var(--borde-suave)] pb-3">
        <h2 id="titulo-panel-consola" className="text-sm font-semibold">
          Consola de control
        </h2>

        <div
          role="tablist"
          aria-label="Secciones de la consola"
          className="flex flex-wrap gap-1.5"
        >
          {PESTANAS.map((pestana, indice) => {
            const seleccionada = indice === indicePestana;
            return (
              <button
                key={pestana.id}
                ref={(el) => {
                  refsPestanas.current[indice] = el;
                }}
                type="button"
                role="tab"
                id={`tab-${pestana.id}`}
                aria-selected={seleccionada}
                aria-controls={`panel-${pestana.id}`}
                tabIndex={seleccionada ? 0 : -1}
                onClick={() => setIndicePestana(indice)}
                onKeyDown={(ev) => manejarTecladoPestana(ev, indice)}
                className={`cursor-pointer rounded-md border px-3 py-1.5 text-xs font-medium transition-colors ${
                  seleccionada
                    ? "border-[var(--foco-anillo)] bg-[var(--bg-elevado)] text-[var(--texto-principal)]"
                    : "border-transparent bg-transparent text-[var(--texto-secundario)] hover:border-[var(--borde-suave)] hover:text-[var(--texto-principal)]"
                }`}
              >
                {pestana.etiqueta}
              </button>
            );
          })}
        </div>
      </div>

      <div
        role="tabpanel"
        id={`panel-${pestanaActual.id}`}
        aria-labelledby={`tab-${pestanaActual.id}`}
        tabIndex={0}
        className="text-xs"
      >
        {pestanaActual.id === "simulacion" && (
          <div className="grid grid-cols-1 gap-4 lg:grid-cols-[minmax(0,1.4fr)_minmax(0,1fr)]">
            <form
              onSubmit={manejarIniciar}
              noValidate
              className="flex flex-col gap-3"
            >
              <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
                <label className="flex flex-col gap-1">
                  <span className="font-medium text-[var(--texto-principal)]">
                    Escenario de ejemplo
                  </span>
                  <select
                    aria-label="Escenario de ejemplo"
                    value={escenarioId}
                    onChange={(e) => cambiarEscenario(e.target.value)}
                    className="rounded-md border border-[var(--borde-suave)] bg-[var(--bg-elevado)] px-2.5 py-1.5 text-xs text-[var(--texto-principal)]"
                  >
                    {escenarios.map((esc) => (
                      <option key={esc.id} value={esc.id}>
                        {esc.titulo}
                      </option>
                    ))}
                  </select>
                </label>

                <label className="flex flex-col gap-1">
                  <span className="font-medium text-[var(--texto-principal)]">
                    Modelo
                  </span>
                  <select
                    aria-label="Modelo"
                    value={modelo}
                    onChange={(e) => setModelo(e.target.value)}
                    className="rounded-md border border-[var(--borde-suave)] bg-[var(--bg-elevado)] px-2.5 py-1.5 text-xs text-[var(--texto-principal)]"
                  >
                    {modelos.map((m) => (
                      <option key={m} value={m}>
                        {m}
                      </option>
                    ))}
                  </select>
                </label>
              </div>

              <label className="flex flex-col gap-1">
                <span className="font-medium text-[var(--texto-principal)]">
                  Texto semilla
                </span>
                <textarea
                  aria-label="Texto semilla"
                  rows={4}
                  value={textoSemilla}
                  onChange={(e) => setTextoSemilla(e.target.value)}
                  className="w-full rounded-md border border-[var(--borde-suave)] bg-[var(--bg-elevado)] p-2.5 text-xs leading-relaxed text-[var(--texto-principal)]"
                />
                {erroresSim.texto && (
                  <p
                    role="alert"
                    className="text-xs font-medium text-[var(--postura-en-contra)]"
                  >
                    {erroresSim.texto}
                  </p>
                )}
              </label>

              <div className="grid grid-cols-1 gap-3 sm:grid-cols-3">
                <div className="flex flex-col gap-1">
                  <label
                    htmlFor="campo-agentes-numero"
                    className="font-medium text-[var(--texto-principal)]"
                  >
                    Agentes ({minAgentes}–{maxAgentes})
                  </label>
                  <div className="flex items-center gap-2">
                    <input
                      type="range"
                      aria-label="Control deslizante de agentes"
                      min={minAgentes}
                      max={maxAgentes}
                      value={agentesSlider}
                      onChange={(e) => setAgentesInput(e.target.value)}
                      className="min-w-0 flex-1"
                    />
                    <input
                      id="campo-agentes-numero"
                      type="number"
                      aria-label="Cantidad de agentes"
                      min={minAgentes}
                      max={maxAgentes}
                      value={agentesInput}
                      onChange={(e) => setAgentesInput(e.target.value)}
                      className="w-16 rounded-md border border-[var(--borde-suave)] bg-[var(--bg-elevado)] px-2 py-1 text-xs text-[var(--texto-principal)]"
                    />
                  </div>
                  {erroresSim.agentes && (
                    <p
                      role="alert"
                      className="text-xs font-medium text-[var(--postura-en-contra)]"
                    >
                      {erroresSim.agentes}
                    </p>
                  )}
                </div>

                <label className="flex flex-col gap-1">
                  <span className="font-medium text-[var(--texto-principal)]">
                    Rondas (1–20)
                  </span>
                  <input
                    type="number"
                    aria-label="Rondas"
                    min={1}
                    max={20}
                    value={rondasInput}
                    onChange={(e) => setRondasInput(e.target.value)}
                    className="rounded-md border border-[var(--borde-suave)] bg-[var(--bg-elevado)] px-2.5 py-1 text-xs text-[var(--texto-principal)]"
                  />
                  {erroresSim.rondas && (
                    <p
                      role="alert"
                      className="text-xs font-medium text-[var(--postura-en-contra)]"
                    >
                      {erroresSim.rondas}
                    </p>
                  )}
                </label>

                <div className="flex flex-col gap-1">
                  <label
                    htmlFor="campo-semilla"
                    className="font-medium text-[var(--texto-principal)]"
                  >
                    Semilla
                  </label>
                  <div className="flex items-center gap-1.5">
                    <input
                      id="campo-semilla"
                      type="number"
                      aria-label="Semilla"
                      min={0}
                      value={semillaInput}
                      onChange={(e) => setSemillaInput(e.target.value)}
                      className="min-w-0 flex-1 rounded-md border border-[var(--borde-suave)] bg-[var(--bg-elevado)] px-2 py-1 text-xs text-[var(--texto-principal)]"
                    />
                    <button
                      type="button"
                      onClick={generarSemillaAleatoria}
                      className="cursor-pointer rounded-md border border-[var(--borde-suave)] bg-[var(--bg-elevado)] px-2 py-1 text-xs text-[var(--texto-secundario)] hover:text-[var(--texto-principal)]"
                    >
                      Aleatoria
                    </button>
                  </div>
                  {erroresSim.semilla && (
                    <p
                      role="alert"
                      className="text-xs font-medium text-[var(--postura-en-contra)]"
                    >
                      {erroresSim.semilla}
                    </p>
                  )}
                </div>
              </div>

              <div className="flex flex-col gap-1">
                <label
                  htmlFor="selector-variante"
                  className="font-medium text-[var(--texto-principal)]"
                >
                  Variante de regla
                </label>
                <select
                  id="selector-variante"
                  aria-label="Variante de regla"
                  value={variante}
                  onChange={(e) => setVariante(e.target.value as Variante)}
                  className="rounded-md border border-[var(--borde-suave)] bg-[var(--bg-elevado)] px-2.5 py-1.5 text-xs text-[var(--texto-principal)]"
                >
                  <option value="completa">
                    Completa (DeGroot + Friedkin-Johnsen + HK)
                  </option>
                  <option value="minima">Mínima (solo DeGroot)</option>
                  <option value="solo_prompt">
                    Solo prompt (sin regla en código)
                  </option>
                </select>
                <p className="text-[11px] text-[var(--texto-secundario)]">
                  {DESCRIPCION_VARIANTE[variante]}
                </p>
              </div>

              <div className="flex flex-wrap items-center gap-2 pt-1">
                <button
                  type="submit"
                  className="cursor-pointer rounded-md border border-[var(--foco-anillo)] bg-[var(--foco-anillo)] px-3.5 py-1.5 font-semibold text-white hover:opacity-95"
                >
                  Iniciar
                </button>

                <button
                  type="button"
                  disabled={!enCurso}
                  onClick={manejarPausa}
                  className="rounded-md border border-[var(--borde-suave)] bg-[var(--bg-elevado)] px-3 py-1.5 font-medium text-[var(--texto-principal)] enabled:cursor-pointer disabled:cursor-not-allowed disabled:opacity-50"
                >
                  {pausado ? "Reanudar" : "Pausar"}
                </button>
              </div>
            </form>

            <form
              onSubmit={manejarInyectarEvento}
              noValidate
              className="flex flex-col justify-between gap-3 rounded-lg border border-[var(--borde-suave)] bg-[var(--bg-elevado)] p-3"
            >
              <div className="flex flex-col gap-2.5">
                <div className="flex items-center justify-between gap-2">
                  <h3 className="font-semibold text-[var(--texto-principal)]">
                    Inyectar evento externo
                  </h3>
                  <span className="text-[11px] text-[var(--texto-secundario)]">
                    Rige desde la ronda siguiente
                  </span>
                </div>

                <label className="flex flex-col gap-1">
                  <span className="font-medium text-[var(--texto-principal)]">
                    Descripción del evento
                  </span>
                  <input
                    type="text"
                    aria-label="Texto del evento"
                    placeholder="Ej.: Se filtra una auditoría hídrica preliminar"
                    value={textoEvento}
                    onChange={(e) => setTextoEvento(e.target.value)}
                    className="rounded-md border border-[var(--borde-suave)] bg-[var(--bg-superficie)] px-2.5 py-1.5 text-xs text-[var(--texto-principal)]"
                  />
                  {errorEvento && (
                    <p
                      role="alert"
                      className="text-xs font-medium text-[var(--postura-en-contra)]"
                    >
                      {errorEvento}
                    </p>
                  )}
                </label>

                <label className="flex flex-col gap-1">
                  <div className="flex justify-between">
                    <span className="font-medium text-[var(--texto-principal)]">
                      Dirección
                    </span>
                    <span className="text-[var(--texto-secundario)]">
                      {describirDireccion(direccionEvento)}
                    </span>
                  </div>
                  <input
                    type="range"
                    aria-label="Dirección del evento"
                    min={-1}
                    max={1}
                    step={0.1}
                    value={direccionEvento}
                    onChange={(e) => setDireccionEvento(Number(e.target.value))}
                  />
                  <div className="flex justify-between text-[10px] text-[var(--texto-secundario)]">
                    <span>−1 En contra</span>
                    <span>0 Neutral</span>
                    <span>+1 A favor</span>
                  </div>
                </label>

                <label className="flex flex-col gap-1">
                  <div className="flex justify-between">
                    <span className="font-medium text-[var(--texto-principal)]">
                      Intensidad
                    </span>
                    <span className="text-[var(--texto-secundario)]">
                      {intensidadEvento.toFixed(2)}
                    </span>
                  </div>
                  <input
                    type="range"
                    aria-label="Intensidad del evento"
                    min={0}
                    max={1}
                    step={0.05}
                    value={intensidadEvento}
                    onChange={(e) =>
                      setIntensidadEvento(Number(e.target.value))
                    }
                  />
                </label>
              </div>

              <button
                type="submit"
                disabled={!enCurso}
                className="self-start rounded-md border border-[var(--borde-suave)] bg-[var(--bg-superficie)] px-3 py-1.5 font-medium text-[var(--texto-principal)] enabled:cursor-pointer disabled:cursor-not-allowed disabled:opacity-50"
              >
                Inyectar
              </button>
            </form>
          </div>
        )}

        {pestanaActual.id === "intervenciones" && (
          <FormularioIntervenciones
            agentes={agentes}
            rumores={rumores}
            habilitado={puedeIntervenir ?? enCurso}
            onEnviar={onEnviar}
          />
        )}

        {pestanaActual.id === "replay" && (
          <div className="flex flex-col gap-3">
            {simulaciones.length === 0 ? (
              <p className="rounded-lg border border-dashed border-[var(--borde-suave)] bg-[var(--bg-elevado)] p-4 text-[var(--texto-secundario)]">
                No hay simulaciones guardadas todavía.
              </p>
            ) : (
              <>
                <div className="overflow-x-auto rounded-lg border border-[var(--borde-suave)]">
                  <table className="w-full border-collapse text-left text-xs">
                    <thead className="bg-[var(--bg-elevado)] text-[var(--texto-secundario)]">
                      <tr>
                        <th className="px-3 py-2 font-medium">Selección</th>
                        <th className="px-3 py-2 font-medium">Corrida</th>
                        <th className="px-3 py-2 font-medium">Fecha</th>
                        <th className="px-3 py-2 font-medium">Estado</th>
                        <th className="px-3 py-2 font-medium">Eventos</th>
                      </tr>
                    </thead>
                    <tbody>
                      {simulaciones.map((sim) => {
                        const activa =
                          (runSeleccionado || simulaciones[0]?.run_id) ===
                          sim.run_id;
                        return (
                          <tr
                            key={sim.run_id}
                            onClick={() => setRunSeleccionado(sim.run_id)}
                            className={`cursor-pointer border-t border-[var(--borde-suave)] ${
                              activa
                                ? "bg-[var(--bg-elevado)]"
                                : "bg-[var(--bg-superficie)]"
                            }`}
                          >
                            <td className="px-3 py-2">
                              <input
                                type="radio"
                                name="simulacion-replay"
                                aria-label={`Seleccionar ${sim.run_id}`}
                                checked={activa}
                                onChange={() => setRunSeleccionado(sim.run_id)}
                              />
                            </td>
                            <td className="px-3 py-2 font-mono">
                              {sim.run_id}
                            </td>
                            <td className="px-3 py-2">{sim.creado_en}</td>
                            <td className="px-3 py-2">{sim.estado}</td>
                            <td className="px-3 py-2">{sim.eventos}</td>
                          </tr>
                        );
                      })}
                    </tbody>
                  </table>
                </div>

                <div className="flex flex-wrap items-center gap-3">
                  <label className="flex items-center gap-2">
                    <span className="font-medium text-[var(--texto-principal)]">
                      Velocidad
                    </span>
                    <select
                      aria-label="Velocidad de reproducción"
                      value={String(velocidadReplay)}
                      onChange={(e) =>
                        setVelocidadReplay(Number(e.target.value))
                      }
                      className="rounded-md border border-[var(--borde-suave)] bg-[var(--bg-elevado)] px-2.5 py-1.5 text-xs text-[var(--texto-principal)]"
                    >
                      {VELOCIDADES_REPLAY.map((v) => (
                        <option key={v.valor} value={String(v.valor)}>
                          {v.etiqueta}
                        </option>
                      ))}
                    </select>
                  </label>

                  <button
                    type="button"
                    onClick={manejarReplay}
                    className="cursor-pointer rounded-md border border-[var(--foco-anillo)] bg-[var(--foco-anillo)] px-3.5 py-1.5 font-semibold text-white hover:opacity-95"
                  >
                    Reproducir
                  </button>
                </div>
              </>
            )}
          </div>
        )}
      </div>
    </div>
  );
}
