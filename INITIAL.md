## FEATURE:

REST API en FastAPI para gestión de usuarios (CRUD completo) con
persistencia SQLite vía SQLModel y contraseñas hasheadas con bcrypt.

- **Modelo `User`** (tabla):
  - `id`: int, primary key, autoincremental.
  - `email`: str, único, validado como email (pydantic `EmailStr`),
    indexado.
  - `full_name`: str, no vacío.
  - `password_hash`: str, generado con bcrypt; **nunca** se acepta ni se
    devuelve la contraseña en claro fuera de `POST /users` y
    `PATCH /users/{id}`.

- **Schemas pydantic separados del modelo de tabla:**
  - `UserCreate`: `email`, `full_name`, `password` (en claro, solo entrada).
  - `UserRead`: `id`, `email`, `full_name` (sin password).
  - `UserUpdate`: todos los campos opcionales (`email`, `full_name`,
    `password`). Si `password` viene, se rehashea.

- **Endpoints:**
  - `POST /users` → 201, body `UserRead`. 409 si `email` duplicado.
    422 si falla validación (password débil, email mal formado).
  - `GET /users` → 200, lista paginada (`limit`, `offset` con defaults
    sensatos). Devuelve `list[UserRead]`.
  - `GET /users/{id}` → 200 / 404.
  - `PATCH /users/{id}` → 200 / 404 / 409 (si nuevo email choca).
  - `DELETE /users/{id}` → 204 / 404.

- **Persistencia:** SQLite local (archivo) vía SQLModel. Sesión inyectada
  con `Depends(get_session)`. Tablas creadas al startup.

- **Tests pytest** (en `tests/`, reflejando `app/`): por cada endpoint,
  como mínimo 1 camino feliz + 1 borde + 1 fallo. Usar SQLite en memoria
  con override de dependencia por test.

## EXAMPLES:

La carpeta `examples/` de este repo está **vacía** hoy. No existe ningún
archivo allí que se pueda usar como referencia, por lo que el PRP debe
basarse en la documentación oficial listada abajo en lugar de imitar
código local.

Si más adelante se agrega un ejemplo FastAPI + SQLModel a `examples/`,
regenerar el PRP para incorporarlo.

## DOCUMENTATION:

- FastAPI (tutorial + dependencias): https://fastapi.tiangolo.com/
- SQLModel (FastAPI + SQLite, sesiones, relaciones):
  https://sqlmodel.tiangolo.com/
- Pydantic v2 `EmailStr`:
  https://docs.pydantic.dev/latest/api/networks/#pydantic.networks.EmailStr
- Passlib bcrypt:
  https://passlib.readthedocs.io/en/stable/lib/passlib.hash.bcrypt.html
- pytest + FastAPI `TestClient`:
  https://fastapi.tiangolo.com/tutorial/testing/

## OTHER CONSIDERATIONS:

- **Versión de Python: [VERIFICAR]** — sin preferencia explícita del
  usuario; usar 3.11+ por defecto salvo indicación contraria.
- **`venv_linux` no existe todavía** en el repo. El PRP debe crearlo
  (`python -m venv venv_linux`), activarlo y usarlo para `pip install`
  y para correr `pytest`. Agregar `venv_linux/` a `.gitignore`.
- **`.env.example`** en la raíz con:
  ```
  DATABASE_URL=sqlite:///./users.db
  ```
  Cargar con `python-dotenv` (`load_dotenv()`) antes de leer settings.
- **`.gitignore`** debe incluir: `venv_linux/`, `users.db`, `__pycache__/`,
  `.pytest_cache/`, `.env`.
- **Seguridad de contraseñas:**
  - Hashear con `passlib.hash.bcrypt` antes de persistir.
  - `UserRead` jamás incluye `password` ni `password_hash`.
  - **Política mínima de password: [VERIFICAR]** — sin política definida
    por el usuario; aplicar mínimo razonable (longitud ≥ 8) y dejar
    documentado para revisión.
- **Email duplicado:** índice único en la columna `email`; capturar
  `IntegrityError` de SQLAlchemy y traducirlo a `HTTPException(409)`.
- **Estructura del paquete** (cada archivo < 500 LOC, regla de CLAUDE.md):
  - `app/main.py` — instancia FastAPI, startup, routers.
  - `app/db.py` — engine, `get_session`, creación de tablas.
  - `app/models.py` — modelo SQLModel `User` (tabla).
  - `app/schemas.py` — `UserCreate`, `UserRead`, `UserUpdate`.
  - `app/security.py` — `hash_password`, `verify_password`.
  - `app/routers/users.py` — endpoints.
- **Tests** en `tests/` reflejando `app/`:
  - `tests/conftest.py` — fixture de cliente con SQLite en memoria y
    override de `get_session`.
  - `tests/test_users.py` — un test por endpoint × {happy, edge, fail}.
- **Convenciones (CLAUDE.md):** PEP8, type hints en todas las firmas
  públicas, docstrings estilo Google, formato con `black`, comentarios
  `# Reason:` solo donde el porqué no sea obvio.
- **README** debe documentar: cómo crear `venv_linux`, instalar deps,
  correr la API (`uvicorn app.main:app --reload`), correr tests
  (`pytest`), y la estructura del proyecto.
- **Fuera de alcance de esta feature** (no implementar todavía):
  - Login / JWT / sesiones / OAuth.
  - Roles o permisos.
  - Recuperación de contraseña / verificación de email.
  - Migraciones (Alembic); `create_all` al startup es suficiente por
    ahora.
