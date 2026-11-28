"""Pruebas de la memoria de agentes (M9 / T-007)."""

from __future__ import annotations

from app.memoria import EntradaMemoria, Memoria
from app.schemas import Accion


def test_memoria_vacia() -> None:
    mem = Memoria()
    assert mem.entradas == ()
    assert mem.texto() == "Aún no has participado en la conversación."


def test_menos_de_n_literal_sin_linea_antes() -> None:
    mem = Memoria(n_literal=3)
    mem.agregar(EntradaMemoria(ronda=1, accion=Accion.PUBLICAR, contenido="Hola valle"))
    mem.agregar(
        EntradaMemoria(
            ronda=2,
            accion=Accion.RESPONDER,
            contenido="Coincido contigo",
            objetivo_nombre="Minera Andalí",
        )
    )
    mem.agregar(EntradaMemoria(ronda=3, accion=Accion.OBSERVAR, contenido=""))

    texto = mem.texto()
    assert not texto.startswith("Antes:")
    assert texto.splitlines() == [
        "- Ronda 1: publicaste: «Hola valle»",
        "- Ronda 2: respondiste a Minera Andalí: «Coincido contigo»",
        "- Ronda 3: observaste sin publicar",
    ]


def test_resumen_comprimido_y_corte_80_caracteres() -> None:
    mem = Memoria(n_literal=2, max_resumen=600)
    largo = "a" * 95
    exacto_80 = "b" * 80
    mem.agregar(EntradaMemoria(ronda=1, accion=Accion.PUBLICAR, contenido=largo))
    mem.agregar(
        EntradaMemoria(
            ronda=2,
            accion=Accion.RESPONDER,
            contenido=exacto_80,
            objetivo_nombre="Regantes",
        )
    )
    mem.agregar(EntradaMemoria(ronda=3, accion=Accion.OBSERVAR, contenido=""))
    mem.agregar(EntradaMemoria(ronda=4, accion=Accion.PUBLICAR, contenido="Reciente 1"))
    mem.agregar(EntradaMemoria(ronda=5, accion=Accion.PUBLICAR, contenido="Reciente 2"))

    lineas = mem.texto().splitlines()
    assert len(lineas) == 3
    assert lineas[0] == (
        f"Antes: R1 publicaste: «{'a' * 80}…»; "
        f"R2 respondiste a Regantes: «{exacto_80}»; "
        "R3 observaste sin publicar"
    )
    assert lineas[1] == "- Ronda 4: publicaste: «Reciente 1»"
    assert lineas[2] == "- Ronda 5: publicaste: «Reciente 2»"


def test_tope_max_resumen_elimina_mas_antiguos_primero() -> None:
    mem = Memoria(n_literal=1, max_resumen=75)
    for r in range(1, 5):
        mem.agregar(EntradaMemoria(ronda=r, accion=Accion.PUBLICAR, contenido=f"Mensaje ronda {r}"))
    mem.agregar(EntradaMemoria(ronda=5, accion=Accion.PUBLICAR, contenido="Última"))

    lineas = mem.texto().splitlines()
    assert lineas[0].startswith("Antes: …; ")
    assert len(lineas[0]) <= 75
    assert "R4 publicaste" in lineas[0]
    assert "R1 publicaste" not in lineas[0]
    assert lineas[1] == "- Ronda 5: publicaste: «Última»"

    # Caso extremo: un único fragmento supera max_resumen y se recorta al límite.
    mem_chica = Memoria(n_literal=0, max_resumen=20)
    mem_chica.agregar(EntradaMemoria(ronda=1, accion=Accion.PUBLICAR, contenido="X" * 50))
    assert len(mem_chica.texto()) == 20


def test_entradas_desordenadas_se_ordenan_por_ronda_conservando_orden_interno() -> None:
    mem = Memoria(n_literal=6)
    mem.agregar(EntradaMemoria(ronda=3, accion=Accion.PUBLICAR, contenido="Tercera"))
    mem.agregar(EntradaMemoria(ronda=1, accion=Accion.PUBLICAR, contenido="Primera A"))
    mem.agregar(EntradaMemoria(ronda=1, accion=Accion.PUBLICAR, contenido="Primera B"))
    mem.agregar(EntradaMemoria(ronda=2, accion=Accion.OBSERVAR, contenido=""))

    assert mem.texto().splitlines() == [
        "- Ronda 1: publicaste: «Primera A»",
        "- Ronda 1: publicaste: «Primera B»",
        "- Ronda 2: observaste sin publicar",
        "- Ronda 3: publicaste: «Tercera»",
    ]


def test_copia_independiente() -> None:
    original = Memoria(n_literal=4)
    original.agregar(EntradaMemoria(ronda=1, accion=Accion.PUBLICAR, contenido="Inicial"))

    clon = original.copia()
    clon.agregar(EntradaMemoria(ronda=2, accion=Accion.PUBLICAR, contenido="Solo en copia"))

    assert len(original.entradas) == 1
    assert len(clon.entradas) == 2
    assert "Solo en copia" not in original.texto()
    assert "Solo en copia" in clon.texto()


def test_implante_produce_exactamente_el_mismo_texto_que_entrada_propia() -> None:
    mem_propia = Memoria(n_literal=2)
    mem_implante = Memoria(n_literal=2)

    for r in (1, 2, 3):
        mem_propia.agregar(
            EntradaMemoria(
                ronda=r,
                accion=Accion.PUBLICAR,
                contenido=f"Recuerdo de la ronda {r}",
                origen="propia",
            )
        )
        mem_implante.agregar(
            EntradaMemoria(
                ronda=r,
                accion=Accion.PUBLICAR,
                contenido=f"Recuerdo de la ronda {r}",
                origen="implante",
            )
        )

    assert mem_implante.texto() == mem_propia.texto()
