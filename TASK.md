# TASK

> Registro vivo de trabajo. Reglas (de `CLAUDE.md`):
> - Antes de empezar una tarea, verifica que esté listada aquí. Si no,
>   agrégala con una descripción breve y la fecha de hoy.
> - Marca como hecha (`[x]`) en el momento en que termine.
> - Las cosas que aparezcan a mitad de camino van en
>   **Descubierto durante el trabajo**.

## Activas

_(ninguna en este momento)_

## Hechas

- [x] `2026-05-19` Crear `PLANNING.md` y `TASK.md` base alineados con la
  estructura real del repo (template de Context Engineering, no app
  FastAPI). Stack por defecto Python + FastAPI registrado en `PLANNING.md`.
- [x] `2026-05-19` Redactar `INITIAL.md` para API de usuarios
  (FastAPI + SQLModel + SQLite + bcrypt, CRUD completo). Marcadas como
  `[VERIFICAR]` versión de Python y política mínima de password.
  Próximo paso del flujo: correr `/generate-prp INITIAL.md`.
- [x] `2026-05-19` Fijar decisiones pendientes en `INITIAL.md`:
  Python 3.12 y política mínima de password ≥ 8 caracteres. Sin más
  `[VERIFICAR]` pendientes para esta feature.

## Pendientes conocidas

- [ ] Crear `venv_linux` en la raíz del repo y dejarlo ignorado por git.
  Bloquea cualquier feature que requiera ejecutar Python o `pytest`.
- [ ] Definir la primera feature real en `INITIAL.md` (hoy contiene solo
  placeholders).
- [ ] Crear carpeta `tests/` con configuración base de `pytest` cuando
  aparezca el primer módulo Python.
- [ ] Poblar `examples/` con al menos un ejemplo de código de referencia
  antes de pedir features que dependan de imitarlo.

## Descubierto durante el trabajo

_(vacío — agregar aquí TODOs y sub-tareas que surjan mientras se trabaja
en otra cosa)_
