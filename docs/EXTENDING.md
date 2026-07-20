# Extending Carleton Club Finder

This repo is organized so new domains plug in without growing mega-files.

## Layout

```text
src/
  app/                 # Shell, routes, bottom tabs
  shared/              # HTTP client, session state, cross-feature UI + shell CSS
  api/                 # Domain API modules + client.ts barrel
  features/<domain>/   # Screens, feature UI, feature CSS, colocated tests

server/
  config.py            # Env-driven settings (Atlas URI, PORT, CORS, uploads)
  db.py                # pymongo / mongomock client + indexes
  blueprints/          # Domain Flask blueprints (URL paths unchanged under /api)
  queries/             # MongoDB collection access per domain
  seed.py              # Sample campus data → Atlas (or mock)
```

`server/DB_management/schema.sql` and SQLite migration files are **historical only**. The live database is **MongoDB Atlas**.

## Dependency rules

1. Features may import `shared/` and `src/api/`.
2. Features may import types/API from a “weaker” domain (e.g. social → events types).
3. Features must **not** import another feature’s pages/UI components.
4. Shared must not import feature folders.

## Add a backend entity (e.g. announcements)

1. Choose a collection name (e.g. `announcements`) and document shape.
2. Add indexes in [`server/db.py`](../server/db.py) `ensure_indexes()`.
3. Create `server/queries/announcement_queries.py` using `get_collection("announcements")`.
4. Create `server/blueprints/announcements.py` with `url_prefix="/api"` and register it in [`server/blueprints/__init__.py`](../server/blueprints/__init__.py).
5. Keep JSON field names camelCase to match existing frontend types.
6. Add tests under `server/tests/` (mongomock is used automatically).

## Add a frontend screen / domain

1. Create `src/features/<domain>/` (page, local components, `styles.css`, optional `__tests__/`).
2. Add API helpers in `src/api/<domain>.ts` (and types in `src/api/types.ts`); re-export from `src/api/client.ts` if useful.
3. Register the route in [`src/app/App.tsx`](../src/app/App.tsx).
4. Import feature CSS from [`src/styles/app.css`](../src/styles/app.css) (aggregator).
5. Prefer local React state for UI-only filters; keep session concerns (auth, follow, going, unread) in `shared/state/appState.ts`.

## Environment variables (backend)

| Variable | Default | Purpose |
|----------|---------|---------|
| `MONGODB_URI` | _(empty)_ | Atlas connection string (`mongodb+srv://...`) |
| `MONGODB_DB_NAME` | `clubfinder` | Database name in the cluster |
| `MONGODB_USE_MOCK` | `false` (auto if no URI) | Force in-memory mongomock |
| `FLASK_SECRET_KEY` | `dev-secret-change-me` | Session signing |
| `HOST` | `0.0.0.0` | Bind host |
| `PORT` | `5000` | Bind port |
| `FLASK_DEBUG` | `true` | Debug / reloader |
| `CORS_ORIGINS` | `http://localhost:5173,http://127.0.0.1:5173` | Comma-separated origins |
| `UPLOAD_FOLDER` | `server/uploads` | Image upload root |
| `MAX_IMAGE_BYTES` | `5242880` | Upload size limit |

Example:

```bash
set MONGODB_URI=mongodb+srv://user:pass@cluster.mongodb.net/?retryWrites=true&w=majority
set MONGODB_DB_NAME=clubfinder
python seed.py
python app.py
```

If you change the API port, point the Vite proxy in `vite.config.ts` at the same host/port.

## Seed / demo data

```bash
cd server
python seed.py
python app.py
```

Requires a working `MONGODB_URI` for persistent Atlas data. Events in the seed are relative to seed-run time — reseed when “now” filters look empty.

## Tests

```bash
npm run test:frontend
python -m pytest server/tests
```
