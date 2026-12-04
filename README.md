# HackJudge AI — Frontend (FastAPI + PostgreSQL Integration)

React + Vite + Tailwind CSS + Axios + React Router frontend integrated with the HackJudge AI FastAPI + PostgreSQL backend.

## Quick Start

```bash
npm install
cp .env.example .env
npm run dev
```

Open `http://localhost:5173`. Ensure your FastAPI server is running on `http://localhost:8000` with CORS enabled for `http://localhost:5173`.

## Environment Variables

- `VITE_API_BASE_URL` — FastAPI backend base URL (default: `http://localhost:8000`)
- `VITE_DEMO_MODE` — Set `false` for live PostgreSQL backend mode (default), or `true` for explicitly labeled Demo Mode

## Integrated Backend Endpoints (`src/services/submissionService.js`)

- `GET /health` — Backend & database connection status
- `POST /submissions` — Single file upload (`multipart/form-data`, field name `file`, max 50 MB, `.zip`, `.ppt`, `.pptx`, `.pdf`)
- `GET /submissions` — List all database submissions
- `GET /submissions/{submission_id}` — Fetch single submission details
- `GET /submissions/{submission_id}/status` — Fetch live submission status

## Backend Limitations Handled Honestly

- **GitHub Repository Submission:** Not yet supported by the connected backend; UI notifies the user to upload a ZIP file instead.
- **Sandbox Execution Results:** No `/results` endpoint exists yet; Execution Results uses `GET /submissions/{submission_id}/status` and displays an honest unavailable state.
- **Participant Metadata:** Current backend stores file metadata only (`submission_id`, `filename`, `file_type`, `file_size`, `status`, `created_at`).
