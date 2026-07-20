# Carleton Club Finder (Prototype)

Mobile-first campus club discovery app for Carleton University.

- Frontend: React 19 + Vite + TypeScript (feature folders under `src/features/`)
- Backend: Flask + **MongoDB Atlas** (domain blueprints under `server/blueprints/`)
- Auth: cookie sessions (Carleton email signup/login)
- Seed data: `server/seed.py`

## Prerequisites

- Node.js (frontend)
- Python 3 (backend)
- A [MongoDB Atlas](https://www.mongodb.com/atlas) cluster (or `MONGODB_USE_MOCK=1` for ephemeral in-memory storage)

## Configure MongoDB Atlas

1. Create a free cluster in Atlas and a database user.
2. Allow your IP (or `0.0.0.0/0` for local prototypes) under Network Access.
3. Copy the connection string into `server/.env` (see `server/.env.example`):

```bash
MONGODB_URI=mongodb+srv://USER:PASSWORD@CLUSTER.mongodb.net/?retryWrites=true&w=majority
MONGODB_DB_NAME=clubfinder
```

Without `MONGODB_URI`, the backend uses **mongomock** (in-memory) so the API can start — data will not persist across restarts.

## Run Backend (Flask)

```bash
cd server
python -m pip install -r requirements.txt
# set MONGODB_URI first (or use MONGODB_USE_MOCK=1)
python seed.py
python app.py
```

Backend defaults to `http://localhost:5000`. See [docs/EXTENDING.md](docs/EXTENDING.md) for env vars.

## Run Frontend (React)

```bash
cd ..
npm install
npm run dev
```

Frontend runs at `http://localhost:5173` (Vite proxies `/api` and `/uploads` to Flask).

### Campus map (Google Street View)

The home / building maps use **Google Maps** (interactive Carleton map + hover building names) and **Street View** (360° walk).

1. Open [Google Cloud Console](https://console.cloud.google.com/) and create (or pick) a project.
2. Enable **Maps JavaScript API**.
3. Create an **API key** under Credentials. For local dev, you can restrict it by HTTP referrer `http://localhost:5173/*` (optional but recommended).
4. Copy `.env.example` to `.env` in the project root and set:

```bash
VITE_GOOGLE_MAPS_API_KEY=your_maps_api_key_here
```

5. Restart `npm run dev`.

Without a key, the map shows a setup banner. With a key: hover buildings for names, click for events, use **Enter Street View** or the yellow pegman to walk campus in 360°.

## Extending the app

See **[docs/EXTENDING.md](docs/EXTENDING.md)** for feature folders, Atlas collections, and how to add domains.

## Tests

```bash
npm test
```

Backend tests use mongomock automatically (`MONGODB_USE_MOCK=1`).

## Notes

- Follow / favorite and “I’m Going” persist in MongoDB through the API.
- Explore schedule-conflict filtering can run client-side and/or via `schedule_conflicts` on `GET /api/events`.
- Schedule calendar **file upload** is still a UI mock.
