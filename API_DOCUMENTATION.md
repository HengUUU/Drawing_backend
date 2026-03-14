# Stroke Dataset API - Complete Documentation

## Overview
This API manages the collection of a handwriting dataset. The system collects 3000 drawings (1000 numbers × 3 writing conditions) and stores them in a PostgreSQL database.

---

## Workflow

```
1. Initialize Tasks      → POST /init-tasks
2. Get Next Task         → GET /drawing-task  
3. User Draws Number     → [Frontend draws on canvas]
4. Submit Drawing        → POST /stroke-data
5. Repeat until 3000 complete
```

---

## API Endpoints

### 1. **GET /** - Health Check
**Purpose**: Verify the API is running.

**Request**:
```
GET http://localhost:8000/
```

**Response** (200 OK):
```json
{
  "message": "Stroke dataset API running"
}
```

**When to use**: Test if the server is up.

---

### 2. **GET /test-db** - Database Connection Test
**Purpose**: Verify the database is accessible and responsive.

**Request**:
```
GET http://localhost:8000/test-db
```

**Success Response** (200 OK):
```json
{
  "status": "Database connected"
}
```

**Error Response** (500):
```json
{
  "error": "psycopg2.OperationalError: could not connect to server: Connection refused"
}
```

**When to use**: Debug database connectivity issues.

---

### 3. **POST /init-tasks** - Initialize Drawing Tasks
**Purpose**: Create all 3000 drawing tasks (1000 random numbers × 3 conditions).

**⚠️ IMPORTANT**: Call this ONCE before collecting any data.

**Request**:
```
POST http://localhost:8000/init-tasks
Content-Type: application/json

```

**Query Parameters**:
- `force` (bool, optional, default=false): If true, deletes all existing data and reinitializes fresh

**Success Response** (200 OK) - Tasks not yet created:
```json
{
  "message": "3000 tasks initialized successfully",
  "total_tasks": 3000,
  "success": true
}
```

**Error Response** (409 Conflict) - Tasks already exist:
```json
{
  "detail": "Tasks already initialized (6000 exist). Use ?force=true to reset and reinitialize."
}
```

**Error Response** (500) - Database error:
```json
{
  "detail": "Error initializing tasks: <error details>"
}
```

**When to use**: 
- First time before data collection. 
- Skip if already called.
- Use `?force=true` if you need to reset everything and start fresh.

**How force=true works**:
- Deletes ALL stroke data (drawings)
- Deletes ALL tasks
- Creates fresh 3000 tasks
- ⚠️ CAUTION: Irreversible - all data will be lost!

---

### 4. **GET /drawing-task** - Get Next Drawing Task
**Purpose**: Fetch the next incomplete drawing task to display to the user.

**Request**:
```
GET http://localhost:8000/drawing-task
```

**Success Response** (200 OK) - Task available:
```json
{
  "label": 527,
  "status": 1,
  "image_url": "/images/slight_overlap.png"
}
```

**Field Descriptions**:
- `label` (int): The 3-digit number to draw (100-999)
- `status` (int): Writing condition
  - `0` = "clean" (digits separated clearly)
  - `1` = "slight_overlap" (digits touch slightly)
  - `2` = "strong_overlap" (digits overlap significantly)
- `image_url` (string): Path to reference image showing the condition

**Error Response** (404 Not Found) - All tasks completed:
```json
{
  "detail": "All 3000 tasks have been completed!"
}
```

**When to use**: Call this to get the next task to display on the frontend.

**How it works**:
- Queries the database for the first task with `completed = False`
- If found, returns its details
- If no incomplete tasks exist, returns 404

---

### 5. **POST /stroke-data** - Submit Drawing Data
**Purpose**: Save a completed drawing to the database and mark its task as completed.

**Request**:
```
POST http://localhost:8000/stroke-data
Content-Type: application/json

{
  "label": 527,
  "status": 1,
  "coordinates": [
    [100, 50],
    [120, 60],
    [140, 70],
    [160, 80]
  ],
  "draw_time": 3.5
}
```

**Request Body Fields**:
- `label` (int, required): The number that was drawn (100-999)
- `status` (int, required): The condition (0, 1, or 2)
- `coordinates` (array, required): Drawing points as `[x, y]` pairs
- `draw_time` (float, optional): Time taken to draw in seconds

**Success Response** (200 OK):
```json
{
  "id": 1,
  "label": 527,
  "status": 1,
  "coordinates": [[100, 50], [120, 60], [140, 70], [160, 80]],
  "draw_time": 3.5,
  "stroke_count": 4,
  "created_at": "2026-03-10T15:30:45.123456"
}
```

**Response Fields**:
- `id`: Unique record ID in the database
- `stroke_count`: Auto-calculated as length of coordinates
- `created_at`: Timestamp when record was created

**Error Response** (404 Not Found) - Task doesn't exist:
```json
{
  "detail": "Task not found for label=527, status=1"
}
```

**Error Response** (409 Conflict) - Task already completed:
```json
{
  "detail": "Task already completed for label=527, status=1"
}
```

**Error Response** (500) - Data validation error:
```json
{
  "detail": "Error saving stroke: <error details>"
}
```

**When to use**: After user finishes drawing. Automatically marks task as completed.

**How it works**:
1. Validates that the task (label + status) exists in database
2. Checks that the task isn't already completed
3. Saves the stroke data to `stroke_data` table
4. Automatically calculates `stroke_count` from coordinates array
5. Marks the task as completed in `drawing_tasks` table
6. Returns the saved record

---

### 7. **POST /reset-database** - Reset Database (DELETE ALL DATA)
**Purpose**: Completely clear the database - deletes all drawings and tasks.

**⚠️ CAUTION**: This action cannot be undone!

**Request**:
```
POST http://localhost:8000/reset-database?confirm=true
Content-Type: application/json
```

**Query Parameters**:
- `confirm` (bool, required): Must be True to actually execute the reset

**Response without confirm** (200 OK):
```json
{
  "status": "not_confirmed",
  "message": "Use confirm=true to actually reset",
  "will_delete_drawings": 125,
  "will_delete_tasks": 6000
}
```

**Response with confirm=true** (200 OK):
```json
{
  "status": "success",
  "message": "Database reset complete",
  "drawings_deleted": 125,
  "tasks_deleted": 6000
}
```

**When to use**: 
- To start fresh with a clean database
- When tasks are misaligned or corrupted
- To fix duplicate task initialization (e.g., 6000 tasks instead of 3000)

**After reset**:
- All data is permanently deleted
- You must call `POST /init-tasks` again to create new tasks
- Start fresh data collection

---

### 8. **GET /export-data** - Export All Drawings
**Purpose**: Download all collected drawings in CSV or JSON format for analysis.

**Request**:
```
GET http://localhost:8000/export-data?format=csv
```

**Query Parameters**:
- `format` (string, required): "csv" or "json"

**CSV Response** (200 OK):
- Downloads file: `stroke_data_YYYYMMDD_HHMMSS.csv`
- Contains columns: ID, Label, Condition, Condition_Name, Points_Count, Draw_Time_Sec, Stroke_Count, Coordinates_JSON, Created_At

**JSON Response** (200 OK):
- Downloads file: `stroke_data_YYYYMMDD_HHMMSS.json`
- Structure:
```json
{
  "total": 125,
  "data": [
    {
      "id": 1,
      "label": 527,
      "status": 1,
      "status_name": "Slight Overlap",
      "coordinates": [[100,50], [102,52], ...],
      "coordinates_count": 145,
      "draw_time": 3.2,
      "stroke_count": 145,
      "created_at": "2026-03-10T15:30:45.123456"
    },
    ...
  ]
}
```

**When to use**: 
- Export data for machine learning training
- Backup your collected data
- Share with team members
- Analyze drawing patterns

**When to use CSV**: Excel analysis, quick viewing
**When to use JSON**: ML pipelines, full data structure preservation
**Purpose**: View all saved drawings with pagination.

**Request**:
```
GET http://localhost:8000/stroke-data?skip=0&limit=100
```

**Query Parameters**:
- `skip` (int, optional, default=0): Number of records to skip
- `limit` (int, optional, default=100): Number of records to return

**Response** (200 OK):
```json
[
  {
    "id": 1,
    "label": 527,
    "status": 1,
    "coordinates": [[100, 50], [120, 60], [140, 70], [160, 80]],
    "draw_time": 3.5,
    "stroke_count": 4,
    "created_at": "2026-03-10T15:30:45.123456"
  },
  {
    "id": 2,
    "label": 814,
    "status": 0,
    "coordinates": [[200, 100], [210, 110]],
    "draw_time": 2.1,
    "stroke_count": 2,
    "created_at": "2026-03-10T15:31:20.654321"
  }
]
```

**When to use**: 
- Check progress (count records to see how many drawings collected)
- Export data for analysis
- Verify submissions

---

## Data Storage

### `drawing_tasks` Table
Tracks which tasks have been completed.

| Column | Type | Description |
|--------|------|-------------|
| id | int | Primary key |
| label | int | 3-digit number (100-999) |
| status | int | Condition (0, 1, or 2) |
| completed | bool | True if drawing submitted |

### `stroke_data` Table
Stores the actual drawing submissions.

| Column | Type | Description |
|--------|------|-------------|
| id | bigint | Primary key |
| label | int | Number drawn |
| status | int | Condition used |
| coordinates | JSONB | Array of [x, y] points |
| draw_time | float | Time to draw (seconds) |
| stroke_count | int | Number of coordinate points |
| created_at | datetime | Submission timestamp |

---

## Example Usage Sequence

### Step 1: Initialize (Run once)
```bash
curl -X POST http://localhost:8000/init-tasks
# Response: {"message": "3000 tasks initialized successfully", "total_tasks": 3000}
```

### Step 2: Get first task
```bash
curl http://localhost:8000/drawing-task
# Response: {"label": 527, "status": 0, "image_url": "/images/clean.png"}
```

### Step 3: User draws the number 527 clearly (clean condition)
### (This happens on the frontend)

### Step 4: Submit the drawing
```bash
curl -X POST http://localhost:8000/stroke-data \
  -H "Content-Type: application/json" \
  -d '{
    "label": 527,
    "status": 0,
    "coordinates": [[100,50], [120,60], [140,70], [160,80], [180,90]],
    "draw_time": 3.2
  }'
# Response: {"id": 1, "label": 527, "status": 0, "coordinates": [...], ...}
```

### Step 5: Repeat - Get next task
```bash
curl http://localhost:8000/drawing-task
# Response: {"label": 814, "status": 1, "image_url": "/images/slight_overlap.png"}
```

### Step 6: Check progress
```bash
curl "http://localhost:8000/stroke-data?skip=0&limit=10"
# Returns array of all 10 submissions
```

---

## Status Codes Summary

| Code | Meaning | Common Causes |
|------|---------|---------------|
| 200 | Success | Request completed successfully |
| 404 | Not Found | Task/endpoint doesn't exist, all tasks completed |
| 409 | Conflict | Task already completed, tasks already initialized |
| 500 | Server Error | Database error, validation error |

---

## Common Errors & Fixes

### ❌ "All 3000 tasks have been completed!"
**Cause**: All drawing tasks are finished.  
**Fix**: Either celebrate (dataset collection complete!) or delete data and reinitialize.

### ❌ "Task already completed for label=527, status=0"
**Cause**: Trying to submit the same task twice.  
**Fix**: Get a new task with `/drawing-task` instead.

### ❌ "Database connected" returns error
**Cause**: PostgreSQL service not running.  
**Fix**: Ensure Docker containers are running with `docker-compose up`.

### ❌ "Tasks already initialized (3000 exist)"
**Cause**: Trying to initialize tasks when they already exist.  
**Fix**: Either skip this step or delete the database and reinitialize.

---

## Testing All Endpoints

```bash
# 1. Health check
curl http://localhost:8000/

# 2. Test database
curl http://localhost:8000/test-db

# 3. Initialize tasks (one time only!)
curl -X POST http://localhost:8000/init-tasks

# 4. Get next task
curl http://localhost:8000/drawing-task

# 5. Submit a drawing
curl -X POST http://localhost:8000/stroke-data \
  -H "Content-Type: application/json" \
  -d '{"label":527,"status":0,"coordinates":[[100,50],[120,60]],"draw_time":2.5}'

# 6. View all submissions
curl "http://localhost:8000/stroke-data?skip=0&limit=5"
```
