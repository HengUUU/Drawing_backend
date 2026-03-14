from fastapi import FastAPI, Depends, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import Response, StreamingResponse
from typing import List
from app.database import engine, get_db
from sqlalchemy import text
from app import crud, schemas, models
from sqlalchemy.orm import Session
import random
import csv
import json
import io
from datetime import datetime

app = FastAPI(title="Stroke Dataset Collection API", version="1.0.0")

# Enable CORS for frontend
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # Allow all origins (for development)
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Create tables on startup
@app.on_event("startup")
async def startup_event():
    try:
        models.Base.metadata.create_all(bind=engine)
    except Exception as e:
        print(f"Warning: Could not create tables at startup: {e}")

@app.get("/")
def home():
    return {"message": "Stroke dataset API running"}


@app.get("/test-db")
def test_db():
    try:
        with engine.connect() as connection:
            connection.execute(text("select 1"))
            return {"status": "Database connected"}
    except Exception as e:
        return {"error":str(e)}
    
    
@app.post("/stroke-data", response_model=schemas.StrokeDataResponse)
def create_stroke(stroke: schemas.StrokeDataCreate, db: Session = Depends(get_db)):
    """Submit a completed drawing.
    
    Body parameters:
    - label: Number drawn (100-999)
    - status: Condition (0=clean, 1=slight_overlap, 2=strong_overlap)
    - coordinates: Array of points [[x1,y1], [x2,y2], ...]
    - draw_time: Time in seconds (optional)
    
    Returns 404 if task doesn't exist.
    Returns 409 if task already completed.
    Automatically marks task as completed on success.
    """
    try:
        # Verify task exists
        task = db.query(models.DrawingTask).filter(
            models.DrawingTask.label == stroke.label,
            models.DrawingTask.status == stroke.status
        ).first()
        
        if not task:
            raise HTTPException(status_code=404, detail=f"Task not found for label={stroke.label}, status={stroke.status}")
        
        if task.completed:
            raise HTTPException(status_code=409, detail=f"Task already completed for label={stroke.label}, status={stroke.status}")
        
        # Save stroke data
        db_stroke = crud.create_stroke_data(db=db, stroke=stroke)
        
        # Mark task as completed
        task.completed = True
        db.commit()
        
        return db_stroke
    
    except HTTPException:
        raise
    except Exception as e:
        db.rollback()
        raise HTTPException(status_code=500, detail=f"Error saving stroke: {str(e)}")


@app.get("/stroke-data", response_model=List[schemas.StrokeDataResponse])
def read_strokes(skip: int = 0, limit: int = 100, db: Session = Depends(get_db)):
    return crud.get_strokes(db, skip=skip, limit=limit)

@app.get("/drawing-task", response_model=dict)
def get_drawing_task(db: Session = Depends(get_db)):
    """Get the next incomplete drawing task.
    
    Returns:
    - label: The number to draw (100-999)
    - status: Writing condition (0=clean, 1=slight_overlap, 2=strong_overlap)
    - image_url: Reference image showing the condition
    
    Returns 404 when all 3000 tasks are completed.
    """
    task = db.query(models.DrawingTask).filter(models.DrawingTask.completed == False).first()
    if not task:
        raise HTTPException(status_code=404, detail="All 3000 tasks have been completed!")
    
    image_map = {
        0: "clean",
        1: "slight_overlap",
        2: "strong_overlap"
    }
    return {
        "label": task.label,
        "status": task.status,
        "image_url": f"/images/{image_map[task.status]}.png"
    }

@app.post("/init-tasks", response_model=dict)
def init_tasks(db: Session = Depends(get_db), force: bool = False):
    """Initialize all 3000 drawing tasks.
    
    Creates 1000 random numbers (10-1009: 2 and 3-digit) × 3 conditions:
    - 0: Clean (digits separated)
    - 1: Slight Overlap (digits touch slightly)
    - 2: Strong Overlap (digits overlap significantly)
    
    Parameters:
    - force: If True, reset all data and reinitialize (CAUTION: Deletes all drawings)
    
    Returns 409 error if tasks already exist (unless force=True).
    """
    try:
        existing_count = db.query(models.DrawingTask).count()
        
        # If force=True, clear everything
        if force:
            db.query(models.StrokeData).delete()
            db.query(models.DrawingTask).delete()
            db.commit()
            existing_count = 0
        
        if existing_count > 0:
            raise HTTPException(
                status_code=409, 
                detail=f"Tasks already initialized ({existing_count} exist). Use ?force=true to reset and reinitialize."
            )
        
        numbers = random.sample(range(10, 1010), 1000)
        for num in numbers:
            for status in [0, 1, 2]:
                task = models.DrawingTask(label=num, status=status, completed=False)
                db.add(task)
        db.commit()
        return {
            "message": "3000 tasks initialized successfully",
            "total_tasks": 3000,
            "success": True
        }
    
    except HTTPException:
        raise
    except Exception as e:
        print(f"ERROR in init_tasks: {type(e).__name__}: {str(e)}")
        import traceback
        traceback.print_exc()
        db.rollback()
        raise HTTPException(status_code=500, detail=f"Error initializing tasks: {str(e)}")


@app.post("/reset-database")
def reset_database(db: Session = Depends(get_db), confirm: bool = False):
    """
    Completely reset the database - deletes all drawings AND tasks.
    
    USE WITH CAUTION! This action cannot be undone.
    
    Parameters:
    - confirm: Must be True to actually execute the reset
    
    Returns info about what was deleted.
    """
    try:
        if not confirm:
            total_drawings = db.query(models.StrokeData).count()
            total_tasks = db.query(models.DrawingTask).count()
            return {
                "status": "not_confirmed",
                "message": "Use confirm=true to actually reset",
                "will_delete_drawings": total_drawings,
                "will_delete_tasks": total_tasks
            }
        
        # Delete all data
        drawings_deleted = db.query(models.StrokeData).delete()
        tasks_deleted = db.query(models.DrawingTask).delete()
        db.commit()
        
        return {
            "status": "success",
            "message": "Database reset complete",
            "drawings_deleted": drawings_deleted,
            "tasks_deleted": tasks_deleted
        }
    except Exception as e:
        db.rollback()
        raise HTTPException(status_code=500, detail=f"Error resetting database: {str(e)}")


@app.get("/stats", response_model=dict)
def get_stats(db: Session = Depends(get_db)):
    """Get dataset collection statistics.
    
    Returns:
    - total_tasks: Total number of tasks (3000 if initialized)
    - completed_tasks: Number of completed tasks
    - remaining_tasks: Number of incomplete tasks
    - collected_drawings: Number of drawings collected
    - is_initialized: Whether tasks have been initialized
    """
    try:
        total_tasks = db.query(models.DrawingTask).count()
        completed_tasks = db.query(models.DrawingTask).filter(models.DrawingTask.completed == True).count()
        remaining_tasks = total_tasks - completed_tasks
        collected_drawings = db.query(models.StrokeData).count()
        
        return {
            "total_tasks": total_tasks,
            "completed_tasks": completed_tasks,
            "remaining_tasks": remaining_tasks,
            "collected_drawings": collected_drawings,
            "is_initialized": total_tasks > 0,
            "progress_percentage": round((completed_tasks / total_tasks * 100) if total_tasks > 0 else 0, 2)
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error fetching stats: {str(e)}")


@app.get("/collected-data", response_model=dict)
def get_collected_data(skip: int = 0, limit: int = 50, db: Session = Depends(get_db)):
    """Get collected drawing data with pagination.
    
    Returns:
    - data: Array of collected drawings
    - total: Total number of drawings in database
    - skip: Number of records skipped
    - limit: Number of records returned
    """
    try:
        total = db.query(models.StrokeData).count()
        drawings = db.query(models.StrokeData).offset(skip).limit(limit).all()
        
        data = []
        for drawing in drawings:
            data.append({
                "id": drawing.id,
                "label": drawing.label,
                "status": drawing.status,
                "status_name": ["Clean", "Slight Overlap", "Strong Overlap"][drawing.status],
                "coordinates_count": len(drawing.coordinates) if drawing.coordinates else 0,
                "draw_time": drawing.draw_time,
                "stroke_count": drawing.stroke_count,
                "created_at": drawing.created_at.isoformat() if drawing.created_at else None
            })
        
        return {
            "data": data,
            "total": total,
            "skip": skip,
            "limit": limit
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error fetching data: {str(e)}")


@app.get("/collected-data/{drawing_id}", response_model=dict)
def get_drawing_detail(drawing_id: int, db: Session = Depends(get_db)):
    """Get detailed information about a specific drawing.
    
    Returns all data including full coordinate array.
    """
    try:
        drawing = db.query(models.StrokeData).filter(models.StrokeData.id == drawing_id).first()
        
        if not drawing:
            raise HTTPException(status_code=404, detail=f"Drawing with id {drawing_id} not found")
        
        return {
            "id": drawing.id,
            "label": drawing.label,
            "status": drawing.status,
            "status_name": ["Clean", "Slight Overlap", "Strong Overlap"][drawing.status],
            "coordinates": drawing.coordinates,
            "coordinates_count": len(drawing.coordinates) if drawing.coordinates else 0,
            "draw_time": drawing.draw_time,
            "stroke_count": drawing.stroke_count,
            "created_at": drawing.created_at.isoformat() if drawing.created_at else None
        }
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error fetching drawing: {str(e)}")


@app.delete("/delete-drawing/{drawing_id}")
def delete_drawing(drawing_id: int, db: Session = Depends(get_db)):
    """
    Delete a drawing by ID from the stroke_data table.
    """
    try:
        drawing = db.query(models.StrokeData).filter(models.StrokeData.id == drawing_id).first()
        
        if not drawing:
            raise HTTPException(status_code=404, detail=f"Drawing with id {drawing_id} not found")
        
        # Delete the drawing
        db.delete(drawing)
        db.commit()
        
        return {
            "success": True,
            "message": f"Drawing {drawing_id} deleted successfully",
            "deleted_id": drawing_id,
            "deleted_label": drawing.label
        }
    except HTTPException:
        raise
    except Exception as e:
        db.rollback()
        raise HTTPException(status_code=500, detail=f"Error deleting drawing: {str(e)}")


@app.get("/export-data")
def export_data(format: str = "csv", db: Session = Depends(get_db)):
    """
    Export all collected drawing data in CSV or JSON format.
    
    Parameters:
    - format: "csv" or "json" (default: csv)
    
    Returns:
    - CSV: File download with all drawings
    - JSON: JSON response with all drawings and metadata
    """
    try:
        drawings = db.query(models.StrokeData).all()
        
        if not drawings:
            raise HTTPException(status_code=404, detail="No data to export")
        
        if format.lower() == "json":
            # JSON export
            data = []
            for drawing in drawings:
                data.append({
                    "id": drawing.id,
                    "label": drawing.label,
                    "status": drawing.status,
                    "status_name": ["Clean", "Slight Overlap", "Strong Overlap"][drawing.status],
                    "coordinates": drawing.coordinates if drawing.coordinates else [],
                    "coordinates_count": len(drawing.coordinates) if drawing.coordinates else 0,
                    "draw_time": drawing.draw_time,
                    "stroke_count": drawing.stroke_count,
                    "created_at": drawing.created_at.isoformat() if drawing.created_at else None
                })
            
            # Return JSON with download headers
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            return Response(
                content=json.dumps({"total": len(data), "data": data}, indent=2),
                media_type="application/json",
                headers={
                    "Content-Disposition": f"attachment; filename=stroke_data_{timestamp}.json"
                }
            )
        
        else:  # CSV format
            # Preparing CSV content
            output = io.StringIO()
            writer = csv.writer(output)
            
            # Write header
            writer.writerow([
                "ID", "Label", "Condition", "Condition_Name", 
                "Points_Count", "Draw_Time_Sec", "Stroke_Count", 
                "Coordinates_JSON", "Created_At"
            ])
            
            # Write data rows
            for drawing in drawings:
                coords_json = json.dumps(drawing.coordinates) if drawing.coordinates else "[]"
                writer.writerow([
                    drawing.id,
                    drawing.label,
                    drawing.status,
                    ["Clean", "Slight Overlap", "Strong Overlap"][drawing.status],
                    len(drawing.coordinates) if drawing.coordinates else 0,
                    round(drawing.draw_time, 2) if drawing.draw_time else 0,
                    drawing.stroke_count,
                    coords_json,
                    drawing.created_at.isoformat() if drawing.created_at else ""
                ])
            
            # Return CSV with download headers
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            return Response(
                content=output.getvalue(),
                media_type="text/csv",
                headers={
                    "Content-Disposition": f"attachment; filename=stroke_data_{timestamp}.csv"
                }
            )
    
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error exporting data: {str(e)}")