# Docker Deployment Guide

## Overview

Both the backend API and frontend React app are now containerized and can be deployed together using Docker Compose.

## Architecture

```
Docker Compose (docker-compose.yml)
├── Database (PostgreSQL 15)
│   ├── Port: 5432
│   └── Volume: postgres_data
├── Backend (FastAPI + Python)
│   ├── Port: 8000
│   ├── Depends on: Database
│   └── Container name: stroke_backend
└── Frontend (React + Vite + Nginx)
    ├── Port: 3000
    ├── Depends on: Backend
    └── Container name: stroke_frontend
```

## Prerequisites

- Docker ([Download](https://www.docker.com/products/docker-desktop))
- Docker Compose (included with Docker Desktop)
- No need for Node.js or Python installed locally (Docker handles it)

## Quick Start

### 1. Start All Services

From the `Stroke_Backend` directory:

```bash
cd Stroke_Backend
docker-compose up --build
```

This will:
- Build the PostgreSQL database
- Build the backend API
- Build the frontend React app
- Start all three services

### 2. Access the Application

- **Frontend**: http://localhost:3000
- **API Docs**: http://localhost:8000/docs
- **Database**: localhost:5432 (connection string in .env)

### 3. Stop Services

```bash
docker-compose down
```

### 4. Remove All Data (Complete Reset)

```bash
docker-compose down -v
```

The `-v` flag removes all volumes including the database data.

---

## Service Details

### Frontend Service

**Dockerfile**: `Stroke_frontend/Dockerfile`

**Build Process**:
1. Node.js 18 installs dependencies (`npm install`)
2. Vite builds the React app (`npm run build`)
3. Nginx serves the production build on port 3000

**Nginx Configuration**: `Stroke_frontend/nginx.conf`
- Serves static files with caching
- Proxies API calls from `/api/*` to backend service
- Handles SPA routing (all URLs redirect to index.html)

**Key Features**:
- Multi-stage build (small production image)
- Gzip compression enabled
- 1-year cache for static assets

### Backend Service

**Dockerfile**: `Stroke_Backend/Dockerfile`

**Environment**:
- Framework: FastAPI (Python 3.10+)
- Database: PostgreSQL 15
- Port: 8000
- Hot reload: Disabled (production mode)

### Database Service

**Image**: PostgreSQL 15
**Features**:
- Health check: `pg_isready` every 10 seconds
- Persistent storage: `postgres_data` volume
- Credentials: See `.env` file

---

## Development vs Production

### Development (Local)

```bash
# Terminal 1: Backend
cd Stroke_Backend
docker-compose up db backend  # Just database and backend

# Terminal 2: Frontend
cd Stroke_frontend
npm install
npm run dev  # Vite dev server with hot reload
```

Benefits:
- Hot reload for both backend and frontend
- Better debugging experience
- Faster iteration

### Production (Docker)

```bash
cd Stroke_Backend
docker-compose up --build
```

Benefits:
- All services isolated in containers
- No dependency on local installations
- Consistent across machines
- Easy to deploy to cloud

---

## Configuration

### Environment Variables

Backend configuration is in `Stroke_Backend/.env`:

```
DATABASE_URL=postgresql://stroke_user:stroke_password@db:5432/stroke_db
```

Key points:
- Service name `db` resolves to database container (Docker networking)
- Credentials must match `docker-compose.yml`

### API Endpoints

From frontend, API calls use relative paths:
- `/api/stats` → Backend: `/stats`
- `/api/init-tasks` → Backend: `/init-tasks`
- All requests proxied through Nginx

---

## Common Commands

```bash
# View logs
docker-compose logs -f           # All services
docker-compose logs -f backend   # Just backend
docker-compose logs -f frontend  # Just frontend

# Rebuild images
docker-compose build --no-cache

# List running containers
docker-compose ps

# Execute commands in containers
docker-compose exec backend python -m pip list
docker-compose exec frontend npm list

# View database
docker-compose exec db psql -U stroke_user -d stroke_db
  # Then: SELECT COUNT(*) FROM drawing_tasks;

# Inspect network
docker network ls
docker network inspect stroke_backend_default
```

---

## Troubleshooting

### Port Already in Use

```bash
# Find process using port 3000
netstat -ano | findstr :3000

# Kill process (Windows)
taskkill /PID <PID> /F

# Or use different ports in docker-compose.yml
# Change "3000:3000" to "3001:3000"
```

### Database Connection Failed

Check database is healthy:
```bash
docker-compose logs db
docker-compose exec db pg_isready -U stroke_user -d stroke_db
```

### Frontend Can't Reach Backend

Verify services are linked:
```bash
docker-compose exec frontend ping backend
```

Should respond with IP address (e.g., 172.19.0.3)

### Rebuild Everything from Scratch

```bash
docker-compose down -v --remove-orphans
docker system prune -f
docker-compose up --build
```

---

## File Structure

```
Stroke_Backend/
├── Dockerfile              # Backend image definition
├── .dockerignore           # Exclude files from Docker build
├── docker-compose.yml      # Orchestration config (main file)
├── .env                    # Environment variables
├── requirements.txt        # Python dependencies
└── app/
    ├── main.py
    ├── models.py
    ├── database.py
    └── schemas.py

Stroke_frontend/
├── Dockerfile              # Frontend image definition
├── .dockerignore           # Exclude files from Docker build
├── nginx.conf              # Nginx server config
├── vite.config.js          # Build config (proxy for dev)
├── package.json            # Node dependencies
└── src/
    ├── App.jsx
    └── components/
        ├── Dashboard.jsx
        ├── DrawingCanvas.jsx
        ├── DataViewer.jsx
        └── TaskDisplay.jsx
```

---

## API Access

### Inside Docker Network

- Backend to Database: `postgresql://db:5432`
- Frontend to Backend: `http://backend:8000` or `/api/*` (proxied)

### From Host Machine

- Frontend: `http://localhost:3000`
- Backend: `http://localhost:8000`
- Database: `localhost:5432`

---

## Performance Tips

### Reduce Image Size

Frontend build is ~40MB. To optimize:
- Remove unused dependencies from package.json
- Use production build (Vite already does this)

### Faster Builds

Skip rebuilding unchanged services:
```bash
docker-compose up  # Reuses existing images if unchanged
docker-compose up --build  # Force rebuild
```

### Database Optimization

Already includes:
- Connection pooling
- Health checks
- Persistent storage on separate volume

---

## Deployment to Cloud

To deploy to AWS, Azure, GCP, etc:

1. Push image to container registry (Docker Hub, ECR, ACR, GCR)
2. Update docker-compose or Kubernetes YAML
3. Deploy orchestrated services

Example (AWS ECR):
```bash
aws ecr get-login-password | docker login --username AWS --password-stdin <repo>
docker tag stroke_backend <repo>/stroke_backend:latest
docker tag stroke_frontend <repo>/stroke_frontend:latest
docker push <repo>/stroke_backend:latest
docker push <repo>/stroke_frontend:latest
```

---

## System Requirements

### Minimum
- 2 CPU cores
- 2 GB RAM
- 5 GB storage (with database)

### Recommended
- 4 CPU cores
- 4 GB RAM
- 10 GB storage
- SSD for database performance

Docker Desktop allocates by default:
- 2 CPUs
- 2 GB RAM
Configure in Docker Desktop settings if needed.

---

## Next Steps

1. **Data Collection**: Open http://localhost:3000 and start drawing
2. **Monitor Progress**: Dashboard shows real-time statistics
3. **Export Data**: Use the "📥 Export Data" buttons for ML training
4. **Backup Database**: `docker-compose exec db pg_dump -U stroke_user stroke_db > backup.sql`

---

## Support

For issues:
- Check logs: `docker-compose logs -f`
- Rebuild: `docker-compose down -v && docker-compose up --build`
- Inspect service health: `docker-compose ps`
