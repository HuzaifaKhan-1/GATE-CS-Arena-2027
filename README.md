# GATE CS ARENA 2027

Production-quality personal learning, PYQ practice, and full-length mock testing platform for **GATE 2027 Computer Science & Information Technology**.

## Architecture

- **Frontend (`frontend/`)**: Next.js (App Router), TypeScript, Tailwind CSS, Lucide Icons, Recharts, KaTeX, YouTube IFrame Player API, optional Supabase Auth.
- **Backend (`backend/`)**: Python FastAPI, SQLAlchemy 2.0, Pydantic v2, PyMuPDF + pdfplumber (PYQ PDF & Answer Key Extraction + diagram preservation), PostgreSQL / Supabase (with local SQLite fallback for instant zero-config local execution).
- **Database Schema (`supabase/migrations/001_initial_schema.sql`)**: Full PostgreSQL/Supabase DDL covering all 18 core tables.

## Local Quick Start

1. **Copy environment template** (optional for Supabase; local SQLite + dev mode works out of the box):
   ```powershell
   copy .env.example backend\.env
   copy .env.example frontend\.env.local
   ```

2. **Start FastAPI Backend** (`http://127.0.0.1:8000`):
   ```powershell
   cd backend
   .\.venv\Scripts\uvicorn.exe app.main:app --reload --port 8000
   ```
   On first startup, the backend initializes the database, seeds the official GATE CS 2027 syllabus, maps the 9 verified KnowledgeGATE One-Shot YouTube lectures + 5 custom URL slots, and imports the downloaded official GATE 2026 CS1 & CS2 question papers + final IIT Guwahati answer keys (130 authentic PYQs).

3. **Start Next.js Frontend** (`http://localhost:3000`):
   ```powershell
   cd frontend
   npm run dev
   ```

## Running Tests

```powershell
cd backend
.\.venv\Scripts\python.exe -m pytest -v tests/
```

```powershell
cd frontend
npm run build
```
