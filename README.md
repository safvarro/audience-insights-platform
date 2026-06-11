# Audience Intelligence Platform

A full-stack application for audience analytics, persona generation, lead scoring, and AI-assisted exploration of customer segments.

## What This Project Does

- Uploads and processes audience/buyer data
- Builds ICP/persona insights from enriched records
- Scores leads against audience segments
- Provides dashboard views for audiences, leads, and integrations
- Exposes AI chat workflows for querying audience intelligence

## Tech Stack

- **Frontend:** Next.js, React, TypeScript
- **Backend:** FastAPI, SQLAlchemy, PostgreSQL
- **Integrations:** External enrichment APIs, auth provider, optional CRM integrations

## Project Structure

- `frontend/` - Next.js web app
- `backend/` - FastAPI API and data processing services

## Prerequisites

- Node.js 20+
- pnpm (recommended) or npm
- Python 3.11+
- PostgreSQL

## Environment Setup

Create environment files for both apps before running:

- `backend/.env` (API, DB, auth, and integration variables)
- `frontend/.env.local` (frontend runtime variables)

Use placeholder values or your own credentials. Do not commit secrets.

## Run Locally

### 1) Start Backend

From `backend/`:

```bash
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
uvicorn main:app --reload --port 8000
```

Backend runs at `http://localhost:8000`.

### 2) Start Frontend

From `frontend/`:

```bash
corepack pnpm install
corepack pnpm dev
```

If you use npm:

```bash
npm install
npm run dev
```

Frontend runs at `http://localhost:3000`.

## Build for Production

### Frontend

```bash
cd frontend
corepack pnpm build
corepack pnpm start
```

### Backend

Use your preferred ASGI process manager (for example, `uvicorn` with workers or `gunicorn` + uvicorn workers).

## Suggested Generic Folder Name

Use:

`audience-intelligence-platform`

