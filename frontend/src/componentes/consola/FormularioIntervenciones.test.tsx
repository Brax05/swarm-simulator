import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it, vi } from "vitest";
import { FormularioIntervenciones } from "./FormularioIntervenciones";

const AGENTES = [
  { id: "a01", nombre: "Minera Andalí", rol: "empresa" },
  { id: "a03", nombre: "Asociación de Regantes", rol: "agricultores" },
];

function montar(habilitado = true, rumores: string[] = []) {
  const onEnviar = vi.fn();
  render(
    <FormularioIntervenciones
      agentes={AGENTES}
      rumores={rumores}
      habilitado={habilitado}
      onEnviar={onEnviar}
    />,
  );
  return { onEnviar, usuario: userEvent.setup() };
}

describe("FormularioIntervenciones", () => {
  it("pone a un agente en modo fanático con puntaje fijo", async () => {
    const { onEnviar, usuario } = montar();
    await usuario.selectOptions(screen.getByLabelText("Agente"), "a03");
    await usuario.selectOptions(
      screen.getByLabelText("Modo de control"),
      "FANATICO",
    );
    await usuario.type(screen.getByLabelText("Puntaje fijo"), "-0.8");
    await usuario.click(
      screen.getByRole("button", { name: "Aplicar intervención" }),
    );
    expect(onEnviar).toHaveBeenCalledWith({
      type: "INTERVENE",
      intervencion: {
        tipo: "CONTROLAR",
        ronda: 1,
        agente: "a03",
        modo: "FANATICO",
        directiva: null,
        x_fijo: -0.8,
      },
    });
    expect(screen.getByRole("status")).toHaveTextContent(
      "rige desde la ronda siguiente",
    );
  });

  it("crea un rumor con el siguiente id libre", async () => {
    const { onEnviar, usuario } = montar(true, ["r1"]);
    await usuario.selectOptions(
      screen.getByLabelText("Tipo de intervención"),
      "CREAR_RUMOR",
    );
    expect(screen.getByText("r2")).toBeInTheDocument();
    await usuario.type(
      screen.getByLabelText("Texto del rumor"),
      "La empresa ocultó un informe",
    );
    await usuario.click(
      screen.getByRole("button", { name: "Aplicar intervención" }),
    );
    const comando = onEnviar.mock.calls[0]?.[0];
    expect(comando.intervencion.tipo).toBe("CREAR_RUMOR");
    expect(comando.intervencion.rumor).toMatchObject({
      id: "r2",
      texto: "La empresa ocultó un informe",
    });
  });

  it("un títere puede desmentir un rumor existente", async () => {
    const { onEnviar, usuario } = montar(true, ["r1"]);
    await usuario.selectOptions(
      screen.getByLabelText("Tipo de intervención"),
      "PUBLICACION_GUIONADA",
    );
    await usuario.selectOptions(
      screen.getByLabelText("Agente"),
      "institucional",
    );
    await usuario.type(
      screen.getByLabelText("Contenido guionado"),
      "No existe tal informe.",
    );
    await usuario.selectOptions(
      screen.getByLabelText("Rumor de la publicación"),
      "r1",
    );
    await usuario.selectOptions(
      screen.getByLabelText("Actitud ante el rumor"),
      "desmiente",
    );
    await usuario.click(
      screen.getByRole("button", { name: "Aplicar intervención" }),
    );
    expect(onEnviar.mock.calls[0]?.[0].intervencion).toMatchObject({
      tipo: "PUBLICACION_GUIONADA",
      agente: "institucional",
      rumor_id: "r1",
      actitud_rumor: "desmiente",
    });
  });

  it("muestra los errores junto al campo y no envía", async () => {
    const { onEnviar, usuario } = montar();
    await usuario.selectOptions(
      screen.getByLabelText("Tipo de intervención"),
      "IMPLANTE",
    );
    await usuario.click(
      screen.getByRole("button", { name: "Aplicar intervención" }),
    );
    expect(onEnviar).not.toHaveBeenCalled();
    const alertas = screen.getAllByRole("alert").map((a) => a.textContent);
    expect(alertas).toContain("Elige un agente o un selector.");
    expect(alertas).toContain(
      "Un implante necesita un puntaje, un recuerdo o ambos.",
    );
  });

  it("fuera de una corrida en vivo el botón está deshabilitado", () => {
    montar(false);
    expect(
      screen.getByRole("button", { name: "Aplicar intervención" }),
    ).toBeDisabled();
    expect(
      screen.getByText("Disponible durante una simulación en vivo."),
    ).toBeInTheDocument();
  });
});
