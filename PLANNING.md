# PLANNING

> Documento vivo. Léelo al inicio de cada sesión (regla de `CLAUDE.md`).
> Si algo aquí ya no es cierto, actualízalo en el mismo PR que cambia la realidad.

## Propósito del repo

Este repositorio es un **template de Context Engineering**, no una aplicación
en producción. Su entregable principal son artefactos de contexto (reglas,
ejemplos, PRPs, casos de uso) que otros proyectos consumen para que un
asistente de IA pueda implementar features end-to-end.

Hoy **no** hay una aplicación FastAPI ejecutándose desde este repo. Si en el
futuro se agrega código de aplicación, esta sección debe actualizarse antes
de escribir ese código.

## Arquitectura del flujo de trabajo

El ciclo de trabajo que el repo modela es:

1. Escribir un brief de feature en `INITIAL.md` (ver `INITIAL_EXAMPLE.md`).
2. Generar un PRP (Product Requirements Prompt) con `/generate-prp INITIAL.md`.
3. El PRP queda en `PRPs/` (plantillas en `PRPs/templates/`).
4. Ejecutar con `/execute-prp PRPs/<nombre>.md`.
5. Validar con los comandos de `validation/`.

Ubicaciones clave:

- `CLAUDE.md` — reglas globales del proyecto (estilo, testing, estructura).
- `INITIAL.md` / `INITIAL_EXAMPLE.md` — formato del brief de feature.
- `PRPs/` — PRPs generados y `templates/` base.
- `examples/` — ejemplos de código que el asistente debe imitar (hoy vacío).
- `use-cases/` — casos completos (`mcp-server`, `pydantic-ai`, etc.).
- `validation/` — comandos de validación reutilizables.
- `claude-code-full-guide/` — guía de referencia.

## Stack por defecto para features Python

Cuando una feature requiera código Python, salvo que el brief diga lo
contrario, usar:

- **Lenguaje:** Python (versión a fijar en `INITIAL.md` de la feature).
- **Entorno:** `venv_linux` para todos los comandos de Python y tests.
  Hoy **no existe** todavía; crearlo es una tarea pendiente en `TASK.md`.
- **Framework web:** FastAPI.
- **Validación de datos:** pydantic.
- **ORM (si aplica):** SQLAlchemy o SQLModel.
- **Variables de entorno:** `python-dotenv` con `load_dotenv()`.
- **Formato:** `black`.
- **Tests:** `pytest`, en `/tests` reflejando la estructura del paquete.

## Convenciones

- PEP8, type hints en toda firma pública.
- Docstrings estilo Google en cada función.
- Imports relativos dentro de un paquete.
- Naming: `snake_case` para módulos, funciones y variables; `PascalCase`
  para clases.
- Comentarios solo cuando el *por qué* no es obvio; usar el prefijo
  `# Reason:` para justificar lógica no trivial.

## Restricciones de estructura

- **Ningún archivo supera 500 LOC.** Si se acerca, refactorizar en módulos
  por responsabilidad antes de seguir agregando.
- Para agentes, separar por responsabilidad:
  - `agent.py` — definición y ejecución del agente.
  - `tools.py` — funciones-herramienta.
  - `prompts.py` — system prompts.
- Tests en `/tests`, con al menos: 1 camino feliz, 1 borde, 1 fallo.

## Fuera de alcance hoy

- No hay app FastAPI desplegada ni endpoints definidos en este repo.
- No hay `venv_linux` creado (pendiente en `TASK.md`).
- No hay base de datos configurada.
- `examples/` está vacío; agregar ejemplos antes de pedir features que
  los necesiten como referencia.

Cuando alguno de estos puntos deje de ser cierto, mover la entrada a la
sección correspondiente y actualizar el resto del documento.
