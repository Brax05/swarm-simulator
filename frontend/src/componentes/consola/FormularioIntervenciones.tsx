import { useState, type FormEvent, type ReactNode } from "react";
import {
  FORMULARIO_VACIO,
  SELECTORES_AGENTE,
  construirIntervencion,
  siguienteIdRumor,
  type FormularioIntervencion,
  type TipoIntervencion,
} from "../../estado/derivados";
import type { Comando } from "../../protocolo/tipos";

export interface AgenteElegible {
  id: string;
  nombre: string;
  rol: string;
}

export interface PropsFormularioIntervenciones {
  agentes: AgenteElegible[];
  /** Ids de los rumores ya creados en la corrida. */
  rumores: string[];
  /** Solo se puede intervenir en una corrida en vivo. */
  habilitado: boolean;
  onEnviar: (comando: Comando) => void;
}

const TIPOS: { valor: TipoIntervencion; etiqueta: string; ayuda: string }[] = [
  {
    valor: "CONTROLAR",
    etiqueta: "Controlar agente",
    ayuda: "Títere, agenda oculta o fanático.",
  },
  {
    valor: "LIBERAR",
    etiqueta: "Liberar agente",
    ayuda: "Vuelve a su comportamiento normal.",
  },
  {
    valor: "PUBLICACION_GUIONADA",
    etiqueta: "Publicación guionada",
    ayuda: "Lo que publica un títere (modo GUION) en la ronda siguiente.",
  },
  {
    valor: "IMPLANTE",
    etiqueta: "Implante",
    ayuda: "Cambia su opinión o le agrega un recuerdo falso.",
  },
  {
    valor: "CREAR_RUMOR",
    etiqueta: "Crear rumor",
    ayuda: "Registra un rumor para seguir su propagación.",
  },
];

const CLASE_CAMPO =
  "rounded-md border border-[var(--borde-suave)] bg-[var(--bg-elevado)] px-2.5 py-1.5 text-xs text-[var(--texto-principal)]";

function direccionEnPalabras(valor: number): string {
  if (valor < -0.2) return `empuja en contra (${valor.toFixed(1)})`;
  if (valor > 0.2) return `empuja a favor (+${valor.toFixed(1)})`;
  return `neutral (${valor.toFixed(1)})`;
}

function Campo({
  etiqueta,
  error,
  children,
}: {
  etiqueta: string;
  error?: string;
  children: ReactNode;
}) {
  return (
    <label className="flex flex-col gap-1">
      <span className="font-medium text-[var(--texto-principal)]">
        {etiqueta}
      </span>
      {children}
      {error && (
        <p
          role="alert"
          className="text-xs font-medium text-[var(--postura-en-contra)]"
        >
          {error}
        </p>
      )}
    </label>
  );
}

export function FormularioIntervenciones({
  agentes,
  rumores,
  habilitado,
  onEnviar,
}: PropsFormularioIntervenciones) {
  const [f, setF] = useState<FormularioIntervencion>(FORMULARIO_VACIO);
  const [errores, setErrores] = useState<
    Partial<Record<keyof FormularioIntervencion, string>>
  >({});
  const [enviado, setEnviado] = useState<string | null>(null);
  const cambiar = <K extends keyof FormularioIntervencion>(
    clave: K,
    valor: FormularioIntervencion[K],
  ) => setF((previo) => ({ ...previo, [clave]: valor }));
  const idRumorNuevo = siguienteIdRumor(rumores);
  const tipo = TIPOS.find((t) => t.valor === f.tipo) ?? TIPOS[0];

  const enviar = (e: FormEvent) => {
    e.preventDefault();
    const resultado = construirIntervencion(f, idRumorNuevo);
    if (!resultado.ok) {
      setErrores(resultado.errores);
      setEnviado(null);
      return;
    }
    setErrores({});
    onEnviar({ type: "INTERVENE", intervencion: resultado.intervencion });
    setEnviado(
      `${tipo?.etiqueta ?? f.tipo} enviada: rige desde la ronda siguiente.`,
    );
  };

  const selectorAgente = (clave: "agente" | "objetivo", etiqueta: string) => (
    <Campo etiqueta={etiqueta} error={errores[clave]}>
      <select
        aria-label={etiqueta}
        value={f[clave]}
        onChange={(e) => cambiar(clave, e.target.value)}
        className={CLASE_CAMPO}
      >
        <option value="">Elegir…</option>
        <optgroup label="Agentes">
          {agentes.map((a) => (
            <option key={a.id} value={a.id}>
              {a.id} · {a.nombre} ({a.rol})
            </option>
          ))}
        </optgroup>
        {clave === "agente" && (
          <optgroup label="Selectores (se resuelven en el servidor)">
            {SELECTORES_AGENTE.map((s) => (
              <option key={s.valor} value={s.valor}>
                {s.etiqueta}
              </option>
            ))}
          </optgroup>
        )}
      </select>
    </Campo>
  );

  return (
    <form
      onSubmit={enviar}
      aria-label="Formulario de intervenciones"
      className="flex flex-col gap-3 text-xs"
    >
      <Campo etiqueta="Tipo de intervención">
        <select
          aria-label="Tipo de intervención"
          value={f.tipo}
          onChange={(e) => {
            setF({
              ...FORMULARIO_VACIO,
              tipo: e.target.value as TipoIntervencion,
            });
            setErrores({});
          }}
          className={CLASE_CAMPO}
        >
          {TIPOS.map((t) => (
            <option key={t.valor} value={t.valor}>
              {t.etiqueta}
            </option>
          ))}
        </select>
        <span className="text-[var(--texto-secundario)]">{tipo?.ayuda}</span>
      </Campo>

      {f.tipo !== "CREAR_RUMOR" && selectorAgente("agente", "Agente")}

      {f.tipo === "CONTROLAR" && (
        <>
          <Campo etiqueta="Modo">
            <select
              aria-label="Modo de control"
              value={f.modo}
              onChange={(e) =>
                cambiar(
                  "modo",
                  e.target.value as FormularioIntervencion["modo"],
                )
              }
              className={CLASE_CAMPO}
            >
              <option value="GUION">
                Títere: publica solo lo que le guionas (sin LLM)
              </option>
              <option value="DIRECTIVA">
                Agenda oculta: sigue siendo un LLM con una instrucción secreta
              </option>
              <option value="FANATICO">Fanático: su opinión no cambia</option>
            </select>
          </Campo>
          {f.modo === "DIRECTIVA" && (
            <Campo etiqueta="Agenda oculta" error={errores.directiva}>
              <textarea
                aria-label="Agenda oculta"
                rows={2}
                value={f.directiva}
                onChange={(e) => cambiar("directiva", e.target.value)}
                className={CLASE_CAMPO}
              />
            </Campo>
          )}
          {f.modo === "FANATICO" && (
            <Campo
              etiqueta="Puntaje fijo (−1 a 1; vacío = el actual)"
              error={errores.xFijo}
            >
              <input
                aria-label="Puntaje fijo"
                value={f.xFijo}
                onChange={(e) => cambiar("xFijo", e.target.value)}
                inputMode="decimal"
                className={CLASE_CAMPO}
              />
            </Campo>
          )}
        </>
      )}

      {f.tipo === "PUBLICACION_GUIONADA" && (
        <>
          <Campo etiqueta="Acción">
            <select
              aria-label="Acción guionada"
              value={f.accion}
              onChange={(e) =>
                cambiar(
                  "accion",
                  e.target.value as FormularioIntervencion["accion"],
                )
              }
              className={CLASE_CAMPO}
            >
              <option value="PUBLICAR">Publicar para todos</option>
              <option value="RESPONDER">Responder a un agente</option>
            </select>
          </Campo>
          {f.accion === "RESPONDER" &&
            selectorAgente("objetivo", "Destinatario")}
          <Campo etiqueta="Contenido" error={errores.contenido}>
            <textarea
              aria-label="Contenido guionado"
              rows={2}
              value={f.contenido}
              onChange={(e) => cambiar("contenido", e.target.value)}
              className={CLASE_CAMPO}
            />
          </Campo>
          <Campo etiqueta="Rumor (opcional)">
            <select
              aria-label="Rumor de la publicación"
              value={f.rumorId}
              onChange={(e) => cambiar("rumorId", e.target.value)}
              className={CLASE_CAMPO}
            >
              <option value="">Ninguno</option>
              {rumores.map((r) => (
                <option key={r} value={r}>
                  {r}
                </option>
              ))}
            </select>
          </Campo>
          {f.rumorId && (
            <Campo etiqueta="Qué hace con el rumor">
              <select
                aria-label="Actitud ante el rumor"
                value={f.actitudRumor}
                onChange={(e) =>
                  cambiar(
                    "actitudRumor",
                    e.target.value as FormularioIntervencion["actitudRumor"],
                  )
                }
                className={CLASE_CAMPO}
              >
                <option value="afirma">Lo afirma (difunde)</option>
                <option value="duda">Lo pone en duda</option>
                <option value="desmiente">Lo desmiente (verificador)</option>
              </select>
            </Campo>
          )}
        </>
      )}

      {f.tipo === "IMPLANTE" && (
        <>
          <Campo
            etiqueta="Nuevo puntaje (−1 a 1, opcional)"
            error={errores.puntaje}
          >
            <input
              aria-label="Puntaje implantado"
              value={f.puntaje}
              inputMode="decimal"
              onChange={(e) => cambiar("puntaje", e.target.value)}
              className={CLASE_CAMPO}
            />
          </Campo>
          <Campo
            etiqueta="Recuerdo falso (opcional; el agente lo verá como propio)"
            error={errores.recuerdo}
          >
            <textarea
              aria-label="Recuerdo implantado"
              rows={2}
              value={f.recuerdo}
              onChange={(e) => cambiar("recuerdo", e.target.value)}
              className={CLASE_CAMPO}
            />
          </Campo>
        </>
      )}

      {f.tipo === "CREAR_RUMOR" && (
        <>
          <p className="text-[var(--texto-secundario)]">
            Id del rumor: <strong className="font-mono">{idRumorNuevo}</strong>.
            Escribe solo rumores ficticios sobre el escenario: nunca sobre
            personas u organizaciones reales.
          </p>
          <Campo etiqueta="Texto del rumor" error={errores.rumorTexto}>
            <textarea
              aria-label="Texto del rumor"
              rows={2}
              value={f.rumorTexto}
              onChange={(e) => cambiar("rumorTexto", e.target.value)}
              className={CLASE_CAMPO}
            />
          </Campo>
          <Campo etiqueta="Veracidad">
            <select
              aria-label="Veracidad"
              value={f.rumorVeracidad}
              onChange={(e) =>
                cambiar(
                  "rumorVeracidad",
                  e.target.value as FormularioIntervencion["rumorVeracidad"],
                )
              }
              className={CLASE_CAMPO}
            >
              <option value="falso">Falso</option>
              <option value="verdadero">Verdadero</option>
              <option value="no_verificable">No verificable</option>
            </select>
          </Campo>
          <Campo
            etiqueta={`Dirección: ${direccionEnPalabras(f.rumorDireccion)}`}
          >
            <input
              aria-label="Dirección del rumor"
              type="range"
              min={-1}
              max={1}
              step={0.1}
              value={f.rumorDireccion}
              onChange={(e) =>
                cambiar("rumorDireccion", Number(e.target.value))
              }
            />
          </Campo>
          <Campo etiqueta={`Fuerza: ${f.rumorFuerza.toFixed(1)}`}>
            <input
              aria-label="Fuerza del rumor"
              type="range"
              min={0}
              max={1}
              step={0.1}
              value={f.rumorFuerza}
              onChange={(e) => cambiar("rumorFuerza", Number(e.target.value))}
            />
          </Campo>
        </>
      )}

      <div className="flex flex-wrap items-center gap-3">
        <button
          type="submit"
          disabled={!habilitado}
          className="rounded-md bg-[var(--foco-anillo)] px-3 py-1.5 font-medium text-white enabled:cursor-pointer disabled:cursor-not-allowed disabled:opacity-50"
        >
          Aplicar intervención
        </button>
        <span className="text-[var(--texto-secundario)]">
          {habilitado
            ? "Rige desde la ronda siguiente."
            : "Disponible durante una simulación en vivo."}
        </span>
      </div>
      {enviado && (
        <p role="status" className="text-[var(--texto-secundario)]">
          {enviado}
        </p>
      )}
    </form>
  );
}
