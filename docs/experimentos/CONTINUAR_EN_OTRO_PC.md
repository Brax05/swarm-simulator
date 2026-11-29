# Continuar la batería de experimentos en otro PC

La batería (E1–E10, `make bateria`) se puede detener en un PC y retomar en otro. El runner salta toda corrida cuya clave (`condicion/escenario/semilla`) ya aparece en `experimentos/resultados/<experimento>/corridas.csv`. Esos CSV están en git, así que el avance viaja con un `git push` y un `git pull`.

## 1. En el PC de origen

```bash
make progreso          # confirma que la batería no está corriendo
git add docs/experimentos/RESULTADOS.md experimentos/resultados/
git commit -m "data(m14): avance de la batería"
git push
```

Una corrida que quedó a medias no llegó al CSV, así que se repite desde cero en el otro PC.

Lo que **no** viaja por git y hay que copiar a mano (USB, red) si se necesita:

| Archivo | Para qué sirve | ¿Necesario para seguir? |
|---|---|---|
| `experimentos/resultados/*/corridas.db` | Log completo de cada corrida (Replay, informes) | No |
| `GEMINI.md`, `PLAN_MODULOS.md`, `colaboracion/` | Coordinación interna del desarrollo | No |

## 2. En el PC de destino

Si el equipo no tiene nada instalado, sigue primero [Instalación en un PC nuevo](../../README.md#instalación-en-un-pc-nuevo-linux) del README. Si el repositorio ya estaba clonado, basta con `git pull`.

## 3. Perfil de hardware

Con más VRAM conviene crear un perfil propio, pero **solo para ganar velocidad, sin cambiar el modelo**. Si cambian los modelos o `num_ctx`, las corridas nuevas dejan de ser comparables con las ya hechas.

```bash
cp backend/perfiles/laptop-6gb.yaml backend/perfiles/escritorio-12gb-bateria.yaml
```

Qué cambiar y qué no en el archivo nuevo:

| Campo | Valor |
|---|---|
| `nombre` | Igual al nombre del archivo (`escritorio-12gb-bateria`) |
| `descripcion` | La GPU real del equipo |
| `endpoints[0].paralelo` y `OLLAMA_NUM_PARALLEL` | Más alto que 2: 4 con 12 GB; con más VRAM se puede probar más |
| `modelos` (`qwen2.5:7b` en todos los roles) | **No cambiar** |
| `num_ctx: 3072` | **No cambiar** |
| `medido_en` | La fecha, si se midió con `uv run python -m scripts.benchmark` |

No uses `escritorio-12gb.yaml` tal cual para la batería: sube `num_ctx` a 4096 y usa `qwen2.5:14b` como analista.

## 4. Lanzar la batería

```bash
sudo systemctl stop ollama                      # si Ollama corre como servicio
SIM_PERFIL=escritorio-12gb-bateria make bateria
make progreso
```

Si Ollama ya está corriendo, `make bateria` lo usa tal cual y no aplica las variables del perfil. Por eso hay que detener antes el servicio.

La batería corre en segundo plano y sigue aunque se cierre la terminal. Tras un reinicio basta con volver a ejecutar `make bateria`. El registro queda en `backend/data/bateria.log`.

## 5. Subir el avance

`RESULTADOS.md` se regenera solo al terminar cada experimento. Para guardar el avance (a mitad o al final):

```bash
git add docs/experimentos/RESULTADOS.md experimentos/resultados/ backend/perfiles/
git commit -m "data(m14): avance de la batería"
git push
```

`git push` pide credenciales. Lo más cómodo es iniciar sesión una vez con `gh auth login` ([GitHub CLI](https://cli.github.com)), que deja git autenticado.

## Reglas

- **No correr la batería en dos PC a la vez**: los dos escribirían los mismos `corridas.csv` y habría conflictos al hacer pull.
- Antes de lanzar en cualquier PC, `git pull` para tener el último avance.
- El perfil usado no queda en `corridas.csv`; si se cambia de equipo a mitad de la batería, anotar en el commit desde qué experimento se usó el perfil nuevo.
