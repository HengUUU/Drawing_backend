# Stroke Dataset Collection Backend

This project collects a handwriting dataset of numbers for machine learning experiments. It consists of a FastAPI backend and a PostgreSQL database, all running locally via Docker.

## Dataset Overview

- 1000 unique 3-digit numbers
- Each number drawn under 3 conditions: Clean, Slight Overlap, Strong Overlap
- Total: 3000 drawings
- Data collected: label, status, coordinates, stroke count, drawing time, timestamp

## Setup Instructions

1. **Prerequisites**:
   - Docker and Docker Compose installed
   - Git (for cloning, if needed)

2. **Clone or navigate to the project directory**:
   ```
   cd /path/to/Stroke_Backend
   ```

3. **Build and start the services**:
   ```
   docker-compose up --build
   ```
   This will start:
   - PostgreSQL database on port 5432
   - FastAPI backend on port 8000

4. **Initialize the drawing tasks**:
   Once the services are running, call the initialization endpoint:
   ```
   curl -X POST http://localhost:8000/init-tasks
   ```
   This creates 3000 drawing tasks in the database.

5. **Test the API**:
   - Check database connection: `GET http://localhost:8000/test-db`
   - Get next drawing task: `GET http://localhost:8000/drawing-task`
   - Submit stroke data: `POST http://localhost:8000/stroke-data` with JSON payload
   - View submitted data: `GET http://localhost:8000/stroke-data`

## API Endpoints

- `GET /`: Health check
- `GET /test-db`: Test database connection
- `POST /init-tasks`: Initialize 3000 drawing tasks
- `GET /drawing-task`: Get next incomplete drawing task
- `POST /stroke-data`: Submit drawing data (marks task as completed)
- `GET /stroke-data`: Retrieve submitted stroke data

## Database Schema

- **drawing_tasks**: id, label (int), status (int: 0=clean, 1=slight, 2=strong), completed (bool)
- **stroke_data**: id, label (int), coordinates (JSONB), status (int), created_at, draw_time, stroke_count

## Workflow

1. Frontend requests `/drawing-task` for next task
2. User draws the number with specified condition
3. Frontend submits data to `/stroke-data`
4. Backend saves data and marks task as completed
5. Repeat until all 3000 tasks are done

## Stopping the Services

```
docker-compose down
```

Data is persisted in Docker volume `postgres_data`.