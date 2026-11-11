# BugTrack AI — AI-Powered Issue & Bug Tracking Platform

BugTrack AI is a production-grade, centralized issue and bug tracking platform that combines traditional issue management workflows (Kanban boards, project multi-tenancy, granular RBAC, chronological audit history, and secure attachment management) with AI-assisted bug classification and similar-issue duplicate detection.

---

## 1. Architecture Overview

BugTrack AI is architected as a **Modular Monolith**:
* **Frontend:** React 18/19 Single Page Application (SPA) with TypeScript, Vite, Tailwind CSS, React Router v6, Axios, and Recharts.
* **Backend:** Python 3.10 with Django 5.x and Django REST Framework (DRF), providing modular service layers and strict role-based access control (RBAC).
* **Database:** PostgreSQL 16 (configured via Docker Compose).
* **AI Subsystem:** Scikit-learn TF-IDF baseline for automated bug classification and similar-issue semantic search (with Sentence Transformers evaluation in later phases).
* **External Integration:** GitHub REST API v3 for repository connection and Pull Request-filtered issue importing.

For detailed architecture diagrams and schema specifications, see the [BugTrack AI Architecture Specification](file:///C:/Users/acer/.gemini/antigravity/brain/2c6e86b3-2c99-4435-9cb3-5b6651541416/bugtrack_ai_technical_design.md).

---

## 2. Directory Structure

```
BugTracker/
├── .gitignore               # Root git ignore rules
├── README.md                # Project overview and setup instructions
├── backend/                 # Django REST Framework backend
│   ├── config/              # Modular settings (base, dev, prod) and root URL router
│   ├── apps/                # Domain-driven Django applications
│   │   ├── common/          # Base models, custom exceptions, storage abstraction
│   │   ├── users/           # Custom User model, JWT authentication, user profiles
│   │   ├── projects/        # Multi-tenant projects, memberships, project RBAC
│   │   ├── issues/          # Issues, comments, attachments, activity history
│   │   ├── analytics/       # Aggregated dashboard metrics
│   │   ├── ai_assistant/    # Bug classifier and similar-issue search engine
│   │   └── github_sync/     # GitHub issue importer with PR filtering
│   ├── docker-compose.yml   # PostgreSQL 16 service definition
│   ├── requirements.txt     # Production dependencies
│   ├── requirements-dev.txt # Development & testing dependencies
│   └── manage.py            # Django CLI management entrypoint
└── frontend/                # React + TypeScript SPA (Vite)
    ├── src/                 # Source code (components, context, features, services)
    ├── public/              # Static assets
    ├── package.json         # Frontend dependencies and npm scripts
    ├── vite.config.ts       # Vite build configuration with API proxying
    └── tailwind.config.js   # Tailwind design tokens and styling config
```

---

## 3. Quick Start

### Prerequisites
* **Python:** 3.10+
* **Node.js:** v18+ (tested on v24)
* **Docker:** Docker Desktop for PostgreSQL 16 container (or local PostgreSQL server)

### Backend Setup
```bash
cd backend
python -m venv venv
# Windows:
.\venv\Scripts\activate
# Linux/macOS:
source venv/bin/activate

pip install -r requirements.txt
cp .env.example .env

# Start PostgreSQL via Docker Compose
docker compose up -d

# Run migrations and start development server
python manage.py migrate
python manage.py runserver
```

### Frontend Setup
```bash
cd frontend
npm install
npm run dev
```
Open [http://localhost:5173](http://localhost:5173) in your browser.
