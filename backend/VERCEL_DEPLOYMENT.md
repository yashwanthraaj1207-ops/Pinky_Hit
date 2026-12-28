# Pinky Hit — Vercel backend deployment

## Vercel project settings

- Repository: `yashwanthraaj1207-ops/Pinky_Hit`
- Branch: `main`
- Root Directory: `backend`
- Framework Preset: `Python`
- Build Command: leave empty / default
- Output Directory: leave empty / default
- Install Command: `pip install -r requirements.txt`

The FastAPI application entrypoint is `app.py`. Vercel should detect FastAPI
from `requirements.txt`; do not set a separate output directory.

## Required environment variables

Set these in Vercel → Project → Settings → Environment Variables:

- `ENVIRONMENT` = `production`
- `CAMERA_MODE` = `remote`
- `FRONTEND_URL` = your exact deployed frontend origin, e.g.
  `https://your-frontend-project.vercel.app`

Alternatively, set `ALLOWED_ORIGINS` to a comma-separated list of exact
frontend origins. Do not use `*`.

The backend exposes:
- HTTP health: `/health` (also `/` and `/healthz`)
- WebSocket: `/` (also `/ws`)

The existing frontend config uses the WebSocket URL as the backend base URL
and derives `/health` for health checks. Therefore set the frontend's
`BACKEND_WS_URL` to the backend Vercel deployment URL, using `wss://`, e.g.
`wss://your-backend-project.vercel.app`.

## Important runtime notes

- This adapter keeps the existing game protocol and remote/browser-camera mode.
- Vercel WebSockets require Fluid Compute. Connections close when the function
  reaches its configured maximum duration; clients must reconnect.
- Game/session state currently lives in the function instance's memory. A
  reconnect or instance change does not restore an in-progress match.
- Check the Vercel build logs for native dependency and function bundle-size
  limits. OpenCV and MediaPipe are large native dependencies; this patch has
  not been deployed or tested in your Vercel account.
- Do not configure `CAMERA_MODE=local` on Vercel. The serverless function
  cannot access the user's local webcam; the browser sends frames instead.
